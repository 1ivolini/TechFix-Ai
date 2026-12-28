from unittest.mock import MagicMock, patch
import app as app_module
from flask_jwt_extended import create_access_token, decode_token
from mysql.connector import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

def gerar_headers(usuario_id=1, tipo=None):
    with app_module.app.app_context():

        opcoes_token = {}

        if tipo is not None:
            opcoes_token["additional_claims"] = {
                "tipo": tipo
            }

        token = create_access_token(
            identity=str(usuario_id),
            **opcoes_token
        )

    return {
        "Authorization": f"Bearer {token}"
    }

def _professor_no_banco():
    """
    Linha que o banco devolve para a conferência do
    professor_required (existência + tipo atual).

    Nas rotas de professor, essa é a PRIMEIRA consulta executada,
    então ela consome o primeiro fetchone do mock; as consultas da
    própria rota vêm depois, na sequência do side_effect.
    """
    return {"id": 2, "tipo": "professor"}

# -----------------------------------------------------------------------------
# Helpers de mock sensíveis ao SQL executado
#
# As regras novas (ativação de cenário, mínimo de investigações e
# penalidades de dica/erro) adicionam consultas cuja ordem e formato
# exatos podem variar. Em vez de uma lista fixa de side_effects (que
# quebra se uma query nova entrar no meio), estes helpers olham o SQL
# da última consulta executada e devolvem a linha que o banco
# devolveria para aquela consulta. As linhas incluem todas as chaves
# plausíveis (total, total_acoes etc.) para funcionar tanto com
# consultas agregadas únicas quanto com contagens separadas por tabela.
# -----------------------------------------------------------------------------

def _ultima_consulta(cursor):
    """Retorna (sql_normalizado, parametros) da última consulta executada."""
    if not cursor.execute.call_args:
        return "", ()

    argumentos = cursor.execute.call_args.args
    sql = " ".join(str(argumentos[0]).lower().split()) if argumentos else ""
    parametros = argumentos[1] if len(argumentos) > 1 else ()

    return sql, parametros


def _consultas_executadas(cursor):
    """Retorna a lista de (sql_normalizado, parametros) de todas as consultas."""
    consultas = []

    for chamada in cursor.execute.call_args_list:
        argumentos = chamada.args
        sql = " ".join(str(argumentos[0]).lower().split()) if argumentos else ""
        parametros = argumentos[1] if len(argumentos) > 1 else ()
        consultas.append((sql, parametros))

    return consultas


def _configurar_mock_finalizar(
    cursor,
    diagnostico,
    total_investigacoes=3,
    pontos_acoes=15,
    penalidades_erros=0,
    penalidades_dicas=0,
    ja_respondido=None,
):
    """
    Configura cursor.fetchone para a rota de finalizar tentativa,
    respondendo conforme a consulta executada (tentativa, diagnóstico,
    resposta anterior, contagem/soma das investigações e soma das
    penalidades de erros e de dicas, juntas ou separadas).
    """
    tentativa = {
        "id": 2,
        "usuario_id": 1,
        "cenario_id": 1,
        "concluida": 0,
    }

    def fetchone():
        sql, _ = _ultima_consulta(cursor)

        # Penalidades de erros e de dicas somadas numa consulta só.
        if (
            "sum" in sql
            and "dica_tentativa" in sql
            and "resposta_diagnostico" in sql
        ):
            return {"total": penalidades_erros + penalidades_dicas}

        # Penalidades das dicas utilizadas.
        if "sum" in sql and "dica_tentativa" in sql:
            return {
                "total": penalidades_dicas,
                "total_penalidades_dicas": penalidades_dicas,
            }

        # Penalidades dos diagnósticos incorretos.
        if "sum" in sql and "resposta_diagnostico" in sql:
            return {
                "total": penalidades_erros,
                "total_penalidades": penalidades_erros,
            }

        # Investigações realizadas: contagem (mínimo exigido) e/ou
        # soma dos pontos, em consultas separadas ou numa só.
        if "acao_tentativa" in sql and ("count" in sql or "sum" in sql):
            if "count" in sql:
                total = total_investigacoes
            else:
                total = pontos_acoes

            return {
                "total": total,
                "total_investigacoes": total_investigacoes,
                "quantidade": total_investigacoes,
                "total_pontos": pontos_acoes,
                "pontos": pontos_acoes,
                "pontos_acoes": pontos_acoes,
            }

        if "from diagnostico" in sql:
            return diagnostico

        if "resposta_diagnostico" in sql:
            return ja_respondido

        if "from tentativa" in sql:
            return tentativa

        return None

    cursor.fetchone.side_effect = fetchone
    cursor.fetchall.side_effect = lambda: []


def _configurar_mock_ativacao(
    cursor,
    criado_por=2,
    total_acoes=3,
    total_dicas=2,
    total_diagnosticos=3,
    diagnosticos_corretos=1,
    existe=True,
    ativo=0,
):
    """
    Configura cursor.fetchone para PATCH /cenarios/<id>/ativar,
    respondendo conforme a consulta executada (cenário e contagens de
    ações, dicas e diagnósticos, juntas ou separadas).
    """
    cenario = {
        "id": 5,
        "titulo": "Computador apresenta tela azul",
        "descricao": "O computador apresenta uma tela azul durante a utilização.",
        "categoria": "Hardware",
        "dificuldade": "medio",
        "ativo": ativo,
        "criado_por": criado_por,
        "total_acoes": total_acoes,
        "total_dicas": total_dicas,
        "total_diagnosticos": total_diagnosticos,
        "diagnosticos_corretos": diagnosticos_corretos,
        "total_corretos": diagnosticos_corretos,
    }

    def fetchone():
        sql, _ = _ultima_consulta(cursor)

        # Conferência do professor_required: o professor existe e
        # o tipo atual dele no banco é professor.
        if "from usuario" in sql:
            return _professor_no_banco()

        if not existe:
            return None

        if "count" in sql:
            # Consulta agregada única, com subconsultas de todas as
            # tabelas: devolve a linha completa do cenário.
            if "acao" in sql and "dica" in sql and "diagnostico" in sql:
                return dict(cenario, total=total_acoes)

            if "correto" in sql:
                return dict(cenario, total=diagnosticos_corretos)

            if "acao" in sql:
                return dict(cenario, total=total_acoes)

            if "dica" in sql:
                return dict(cenario, total=total_dicas)

            if "diagnostico" in sql:
                return dict(cenario, total=total_diagnosticos)

            return dict(cenario, total=total_acoes)

        return dict(cenario)

    cursor.fetchone.side_effect = fetchone
    cursor.fetchall.side_effect = lambda: []
    cursor.rowcount = 1


def _configurar_mock_consultar_cenario(cursor, cenario):
    """
    Configura os mocks de GET /cenarios/<id> simulando o filtro do
    banco: um cenário inativo só é devolvido se a consulta permitir o
    professor dono (criado_por no WHERE com o id dele) ou se a rota
    buscar a linha e decidir no Python (WHERE só pelo id).
    """
    def fetchone():
        sql, parametros = _ultima_consulta(cursor)

        if "from cenario" in sql:
            where = sql.split("where", 1)[1] if "where" in sql else ""

            if not cenario["ativo"] and "ativo" in where:
                # WHERE ... ativo ... sem abertura para o dono:
                # o banco não devolve o cenário inativo.
                if "criado_por" not in where:
                    return None

                # WHERE ... (ativo OR criado_por = %s): só devolve
                # se o parâmetro for o professor dono.
                if cenario["criado_por"] not in parametros:
                    return None

            return dict(cenario)

        return None

    cursor.fetchone.side_effect = fetchone
    cursor.fetchall.side_effect = lambda: []


def _ativo_e_status(dados):
    """
    Extrai (ativo, status) da resposta, aceitando os campos dentro de
    "cenario" (formato atual do POST /cenarios) ou na raiz do JSON.
    """
    cenario = dados.get("cenario") or {}

    ativo = dados.get("ativo", cenario.get("ativo"))
    status = dados.get("status", cenario.get("status"))

    return ativo, status



def test_inicio_retorna_mensagem(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.get_json() == {
        "mensagem": "API do TECHFIX AI funcionando!"
    }


def test_listar_cenarios_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchall.return_value = [
        {
            "id": 1,
            "titulo": "Computador sem vídeo",
            "descricao": "O computador liga, mas não apresenta imagem.",
            "categoria": "Hardware",
            "dificuldade": "facil",
            "ativo": 1,
        }
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get("/cenarios")

    assert response.status_code == 200

    dados = response.get_json()

    assert len(dados) == 1
    assert dados[0]["id"] == 1
    assert dados[0]["titulo"] == "Computador sem vídeo"

    # Cenários inativos (rascunhos) não aparecem na listagem pública.
    sql = cursor.execute.call_args.args[0].lower()
    assert "ativo" in sql

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_listar_cenarios_sem_conexao(client):
    with patch("app.get_connection", return_value=None):
        response = client.get("/cenarios")

    assert response.status_code == 500
    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }


def test_consultar_cenario_inexistente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.get("/cenarios/9999")

    assert response.status_code == 404
    assert response.get_json() == {
        "erro": "Cenário não encontrado."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_iniciar_tentativa_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Simula o usuário e o cenário encontrados no banco.
    cursor.fetchone.side_effect = [
        {
            "id": 1,
        },
        {
            "id": 1,
            "titulo": "Computador sem vídeo",
            "ativo": 1,
            "criado_por": None,
        },
    ]

    # Simula o ID gerado pelo banco.
    cursor.lastrowid = 25

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas",
            json={
                "cenario_id": 1,
            },
            headers=gerar_headers(1)
        )

    assert response.status_code == 201

    dados = response.get_json()

    assert dados["mensagem"] == "Tentativa iniciada com sucesso."
    assert dados["tentativa_id"] == 25
    assert dados["usuario_id"] == 1
    assert dados["cenario"] == "Computador sem vídeo"
    assert dados["concluida"] is False

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_iniciar_tentativa_com_dados_invalidos(client):
    response = client.post(
        "/tentativas",
        json={
            "cenario_id": "abc",
        },
        headers=gerar_headers(1)
    )

    assert response.status_code == 400

    assert response.get_json() == {
    "erro": "Informe um cenario_id válido."
    }
def test_registrar_acao_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 2,
            "usuario_id": 1,
            "cenario_id": 1,
            "concluida": 0,
        },
        {
            "id": 9,
            "cenario_id": 1,
            "descricao": "Verificar o cabo de vídeo",
            "resultado": "O cabo está conectado corretamente.",
            "relevante": 1,
            "pontos": 5,
        },
        None,  # Ação ainda não registrada.
    ]

    cursor.lastrowid = 40

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/acoes",
            json={"acao_id": 9},
            headers=gerar_headers(1)
        )

    assert response.status_code == 201

    dados = response.get_json()

    assert dados["mensagem"] == "Ação registrada com sucesso."
    assert dados["tentativa_id"] == 2
    assert dados["acao_id"] == 9
    assert dados["acao"] == "Verificar o cabo de vídeo"
    assert dados["relevante"] is True
    assert dados["pontos_obtidos"] == 5

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_registrar_acao_de_outro_cenario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # A tentativa pertence ao cenário 1,
    # mas a ação pertence ao cenário 2.
    cursor.fetchone.side_effect = [
        {
            "id": 2,
            "usuario_id": 1,
            "cenario_id": 1,
            "concluida": 0,
        },
        {
            "id": 13,
            "cenario_id": 2,
            "descricao": "Verificar a tomada",
            "resultado": "A tomada está funcionando.",
            "relevante": 1,
            "pontos": 5,
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/acoes",
            json={"acao_id": 13},
            headers=gerar_headers(1)
        )

    assert response.status_code == 400

    connection.rollback.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_solicitar_dica_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
    "id": 2,
    "usuario_id": 1,
    "cenario_id": 1,
    "concluida": 0,
},
        {
            "proximo_nivel": 1,
        },
        {
            "id": 1,
            "nivel": 1,
            "texto": "Comece verificando os elementos relacionados à imagem.",
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/dicas",
            headers=gerar_headers(1)
    )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["mensagem"] == "Dica disponibilizada com sucesso."
    assert dados["tentativa_id"] == 2
    assert dados["nivel"] == 1
    assert dados["texto"] == (
        "Comece verificando os elementos relacionados à imagem."
    )
    # Cada dica custa 2 pontos.
    assert dados["penalidade"] == 2

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_nao_permitir_dica_em_tentativa_concluida(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.return_value = {
    "id": 2,
    "usuario_id": 1,
    "cenario_id": 1,
    "concluida": 1,
}
    with patch("app.get_connection", return_value=connection):
        response = client.post(
        "/tentativas/2/dicas",
        headers=gerar_headers(1)
    )
    assert response.status_code == 409

    assert response.get_json() == {
        "erro": "Esta tentativa já foi concluída."
    }

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_finalizar_tentativa_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # 2 investigações (mínimo exigido) somando 5 pontos, sem
    # penalidades de erros nem de dicas.
    _configurar_mock_finalizar(
        cursor,
        {
            "id": 8,
            "descricao": "Falha na memória RAM",
            "correto": 1,
            "explicacao": "A memória RAM apresenta uma falha.",
        },
        total_investigacoes=2,
        pontos_acoes=5,
        penalidades_erros=0,
        penalidades_dicas=0,
    )

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/finalizar",
            json={"diagnostico_id": 8},
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["mensagem"] == (
        "Parabéns! Você identificou corretamente o problema."
    )
    assert dados["tentativa_id"] == 2
    assert dados["diagnostico"] == "Falha na memória RAM"
    assert dados["diagnostico_correto"] is True
    assert dados["penalidade"] == 0.0
    assert dados["pontuacao"] == 5.0
    assert dados["tentativa_concluida"] is True

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_consultar_tentativa_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.return_value = {
        "id": 2,
        "nome_usuario": "aluno_teste",
        "cenario": "Computador sem vídeo",
        "diagnostico": "Falha na memória RAM",
        "diagnostico_correto": 1,
        "explicacao_diagnostico": "A memória RAM apresenta uma falha.",
        "inicio": "2026-10-19 10:00:00",
        "fim": "2026-10-19 10:05:00",
        "pontuacao": 5.0,
        "dicas_usadas": 1,
        "concluida": 1,
    }

    cursor.fetchall.side_effect = [
        [
            {
                "acao_id": 9,
                "descricao": "Verificar o cabo de vídeo",
                "relevante": 1,
                "pontos_obtidos": 5,
                "realizada_em": "2026-10-19 10:02:00",
            }
        ],
        [
            {
                "nivel": 1,
                "texto": "Verifique os elementos relacionados à imagem.",
                "penalidade": 2.0,
                "solicitada_em": "2026-10-19 10:03:00",
            }
        ],
        []  # Histórico de respostas adicionais vazio.
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/tentativas/2",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["tentativa"]["id"] == 2
    assert dados["tentativa"]["diagnostico"] == "Falha na memória RAM"
    assert dados["tentativa"]["diagnostico_correto"] is True
    assert dados["tentativa"]["pontuacao"] == 5.0
    assert dados["tentativa"]["concluida"] is True

    assert len(dados["acoes_realizadas"]) == 1
    assert dados["acoes_realizadas"][0]["acao_id"] == 9
    assert dados["acoes_realizadas"][0]["pontos_obtidos"] == 5

    assert len(dados["dicas_utilizadas"]) == 1
    assert dados["dicas_utilizadas"][0]["nivel"] == 1

    assert dados["respostas_diagnostico"] == []

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

# -----------------------------------------------------------------------------
# Consultar última tentativa de um cenário
# -----------------------------------------------------------------------------

def test_consultar_ultima_tentativa_cenario_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 2,
        },
        {
            "id": 25,
            "cenario_id": 2,
            "concluida": 0,
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/2/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["tentativa"]["id"] == 25
    assert dados["tentativa"]["cenario_id"] == 2
    assert dados["tentativa"]["concluida"] is False

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_consultar_ultima_tentativa_cenario_sem_tentativa(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 2,
        },
        None,
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/2/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    assert response.get_json() == {
        "tentativa": None,
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_consultar_ultima_tentativa_cenario_inexistente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/9999/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 404

    assert response.get_json() == {
        "erro": "Cenário não encontrado ou inativo.",
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_consultar_ultima_tentativa_cenario_sem_conexao(client):

    with patch("app.get_connection", return_value=None):
        response = client.get(
            "/cenarios/2/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco.",
    }


def test_consultar_ultima_tentativa_cenario_sem_token(client):

    response = client.get("/cenarios/2/tentativa")

    assert response.status_code == 401
# -----------------------------------------------------------------------------
# Validação da prioridade das tentativas
# -----------------------------------------------------------------------------
def test_consultar_ultima_tentativa_seleciona_mais_recente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 2,
        },
        {
            "id": 105,
            "cenario_id": 2,
            "concluida": 0,
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/2/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["tentativa"]["id"] == 105
    assert dados["tentativa"]["cenario_id"] == 2
    assert dados["tentativa"]["concluida"] is False

    # Verificar se a consulta seleciona a tentativa mais recente.
    consultas = cursor.execute.call_args_list

    sql_consulta = " ".join(consultas[1].args[0].split())
    parametros = consultas[1].args[1]

    assert "ORDER BY t.id DESC LIMIT 1" in sql_consulta
    assert parametros == (1, 2)

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_consultar_ultima_tentativa_retorna_concluida(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 2,
        },
        {
            "id": 94,
            "cenario_id": 2,
            "concluida": 1,
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/2/tentativa",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["tentativa"]["id"] == 94
    assert dados["tentativa"]["cenario_id"] == 2
    assert dados["tentativa"]["concluida"] is True

    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_registrar_acao_sem_token(client):
    resposta = client.post(
        "/tentativas/4/acoes",
        json={"acao_id": 1}
    )

    assert resposta.status_code == 401

def test_nao_permitir_consultar_tentativa_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Simula uma tentativa que não pertence ao usuário autenticado.
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/tentativas/2",
            headers=gerar_headers(1)
        )

    assert response.status_code == 404

    assert response.get_json() == {
        "erro": "Tentativa não encontrada."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_nao_permitir_registrar_acao_em_tentativa_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Simula uma tentativa pertencente a outro usuário.
    cursor.fetchone.return_value = {
        "id": 2,
        "usuario_id": 2,
        "cenario_id": 1,
        "concluida": 0,
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/acoes",
            json={"acao_id": 9},
            headers=gerar_headers(1)
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Você não tem permissão para acessar esta tentativa."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_nao_permitir_finalizar_tentativa_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Simula uma tentativa pertencente a outro usuário.
    cursor.fetchone.return_value = {
        "id": 2,
        "usuario_id": 2,
        "cenario_id": 1,
        "concluida": 0,
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/finalizar",
            json={"diagnostico_id": 8},
            headers=gerar_headers(1)
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Você não tem permissão para acessar esta tentativa."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_consultar_desempenho_usuario_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # O usuário do token existe no banco.
    cursor.fetchone.return_value = {"id": 1}

    # Simular os resultados dos cenários.
    cursor.fetchall.side_effect = [
        [
            {
                "cenario_id": 1,
                "cenario": "Computador desliga sozinho",
                "total_tentativas": 2,
                "tentativas_concluidas": 2,
                "melhor_pontuacao": 25.0,
            },
            {
                "cenario_id": 2,
                "cenario": "Computador lento",
                "total_tentativas": 3,
                "tentativas_concluidas": 1,
                "melhor_pontuacao": 20.0,
            },
            {
                "cenario_id": 3,
                "cenario": "Superaquecimento do computador",
                "total_tentativas": 1,
                "tentativas_concluidas": 0,
                "melhor_pontuacao": None,
            },
            {
                "cenario_id": 4,
                "cenario": "Computador não liga",
                "total_tentativas": 0,
                "tentativas_concluidas": 0,
                "melhor_pontuacao": None,
            },
        ],

        # Simular o histórico das tentativas.
        [
            {
                "tentativa_id": 12,
                "cenario_id": 1,
                "cenario": "Computador desliga sozinho",
                "inicio": "2026-12-15 10:00:00",
                "fim": "2026-12-15 10:20:00",
                "pontuacao": 25.0,
                "dicas_usadas": 1,
                "concluida": 1,
                "diagnostico_final": "Falha no sistema de alimentação",
                "total_investigacoes": 3,
                "total_penalidades": 2.0,
            },
            {
                "tentativa_id": 13,
                "cenario_id": 2,
                "cenario": "Computador lento",
                "inicio": "2026-12-16 09:00:00",
                "fim": None,
                "pontuacao": 12.0,
                "dicas_usadas": 2,
                "concluida": 0,
                "diagnostico_final": None,
                "total_investigacoes": 2,
                "total_penalidades": 0.0,
            },
        ],

        # Simular as respostas dos diagnósticos.
        [
            {
                "tentativa_id": 12,
                "diagnostico_id": 8,
                "diagnostico": "Problema na fonte",
                "correto": 0,
                "penalidade": 2.0,
                "respondida_em": "2026-12-15 10:10:00",
            },
            {
                "tentativa_id": 12,
                "diagnostico_id": 9,
                "diagnostico": "Falha no sistema de alimentação",
                "correto": 1,
                "penalidade": 0.0,
                "respondida_em": "2026-12-15 10:20:00",
            },
        ],
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/desempenho",
            headers=gerar_headers(1)
        )

    assert response.status_code == 200

    dados = response.get_json()

    # Verificar o desempenho geral.
    assert dados["pontuacao_geral"] == 45.0
    assert dados["total_cenarios"] == 4
    assert dados["cenarios_concluidos"] == 2
    assert dados["cenarios_pendentes"] == 2
    assert dados["total_tentativas"] == 6
    assert dados["total_tentativas_concluidas"] == 3

    # Verificar os resultados por cenário.
    assert len(dados["cenarios"]) == 4
    assert dados["cenarios"][0]["melhor_pontuacao"] == 25.0
    assert dados["cenarios"][0]["concluido"] is True

    assert dados["cenarios"][2]["melhor_pontuacao"] == 0.0
    assert dados["cenarios"][2]["concluido"] is False

    # Verificar o histórico das tentativas.
    historico = dados["historico_tentativas"]

    assert len(historico) == 2

    primeira_tentativa = historico[0]

    assert primeira_tentativa["tentativa_id"] == 12
    assert primeira_tentativa["cenario"] == "Computador desliga sozinho"
    assert primeira_tentativa["pontuacao"] == 25.0
    assert primeira_tentativa["concluida"] is True
    assert primeira_tentativa["total_investigacoes"] == 3
    assert primeira_tentativa["dicas_usadas"] == 1
    assert primeira_tentativa["total_penalidades"] == 2.0

    # Verificar o histórico de diagnósticos.
    respostas = primeira_tentativa["respostas_diagnostico"]

    assert len(respostas) == 2

    assert respostas[0]["correto"] is False
    assert respostas[0]["penalidade"] == 2.0

    assert respostas[1]["correto"] is True
    assert respostas[1]["penalidade"] == 0.0

    assert primeira_tentativa["total_diagnosticos_respondidos"] == 2
    assert primeira_tentativa["total_diagnosticos_incorretos"] == 1

    # Verificar a segunda tentativa em andamento.
    segunda_tentativa = historico[1]

    assert segunda_tentativa["tentativa_id"] == 13
    assert segunda_tentativa["concluida"] is False
    assert segunda_tentativa["total_investigacoes"] == 2
    assert segunda_tentativa["dicas_usadas"] == 2
    assert segunda_tentativa["respostas_diagnostico"] == []

    # Verificar se as consultas utilizam o usuário autenticado.
    # São 4 consultas: existência do usuário + cenários + histórico
    # + respostas de diagnóstico.
    assert cursor.execute.call_count == 4

    for consulta in cursor.execute.call_args_list:
        assert consulta.args[1] == (1,)

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_cadastrar_cenario_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.side_effect = [_professor_no_banco()]
    cursor.lastrowid = 30

    dados = {
        "titulo": "Computador apresenta tela azul",
        "descricao": "O computador apresenta uma tela azul durante a utilização.",
        "categoria": "Hardware",
        "dificuldade": "medio"
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 201

    resultado = response.get_json()

    assert resultado["mensagem"] == "Cenário cadastrado com sucesso!"

    assert resultado["cenario"]["id"] == 30
    assert resultado["cenario"]["titulo"] == dados["titulo"]
    assert resultado["cenario"]["descricao"] == dados["descricao"]
    assert resultado["cenario"]["categoria"] == dados["categoria"]
    assert resultado["cenario"]["dificuldade"] == "medio"
    # Cenário novo nasce como rascunho, aguardando ativação.
    assert resultado["cenario"]["ativo"] is False
    assert resultado["cenario"]["status"] == "rascunho"
    assert resultado["cenario"]["criado_por"] == 2

    sql = cursor.execute.call_args.args[0].lower()
    parametros = cursor.execute.call_args.args[1]

    assert parametros[:4] == (
        dados["titulo"],
        dados["descricao"],
        dados["categoria"],
        "medio",
    )
    # Professor dono e ativo = 0 gravados (parâmetro ou valor no SQL).
    assert 2 in parametros
    assert "ativo" in sql
    assert 0 in parametros or ", 0" in sql or "(0" in sql

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_aluno_nao_pode_cadastrar_cenario(client):
    dados = {
        "titulo": "Novo cenário",
        "descricao": "Descrição do cenário.",
        "categoria": "Hardware",
        "dificuldade": "facil"
    }

    with patch("app.get_connection") as conexao:
        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(1, tipo="aluno")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Acesso permitido apenas para professores."
    }

    conexao.assert_not_called()
def test_cadastrar_cenario_sem_token(client):
    response = client.post(
        "/cenarios",
        json={
            "titulo": "Novo cenário",
            "descricao": "Descrição do cenário.",
            "categoria": "Hardware",
            "dificuldade": "facil"
        }
    )

    assert response.status_code == 401
def test_cadastrar_cenario_com_dificuldade_invalida(client):
    dados = {
        "titulo": "Novo cenário",
        "descricao": "Descrição do cenário.",
        "categoria": "Hardware",
        "dificuldade": "muito facil"
    }

    with patch("app.get_connection") as conexao:
        conexao.return_value.cursor.return_value.fetchone.return_value = (
            _professor_no_banco()
        )

        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 400

    assert response.get_json() == {
        "erro": "Informe uma dificuldade válida: facil, medio ou dificil."
    }

    # Só a conferência do professor_required abriu conexão; a
    # validação da rota barrou antes da conexão dela.
    conexao.assert_called_once()
def test_cadastrar_cenario_sem_conexao(client):
    dados = {
        "titulo": "Novo cenário",
        "descricao": "Descrição do cenário.",
        "categoria": "Hardware",
        "dificuldade": "facil"
    }

    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }
def test_cadastrar_acao_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + rascunho (ativo = 0) do professor dono
    # recebendo conteúdo.
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "ativo": 0, "criado_por": 2},
    ]
    cursor.lastrowid = 45

    dados = {
        "descricao": "Verificar o funcionamento das ventoinhas",
        "resultado": "As ventoinhas estão funcionando normalmente.",
        "relevante": True,
        "pontos": 5
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 201

    resultado = response.get_json()

    assert resultado["mensagem"] == "Investigação cadastrada com sucesso!"

    assert resultado["acao"]["id"] == 45
    assert resultado["acao"]["cenario_id"] == 5
    assert resultado["acao"]["descricao"] == dados["descricao"]
    assert resultado["acao"]["resultado"] == dados["resultado"]
    assert resultado["acao"]["relevante"] is True
    assert resultado["acao"]["pontos"] == 5

    parametros = cursor.execute.call_args.args[1]

    assert parametros == (
        5,
        dados["descricao"],
        dados["resultado"],
        True,
        5
    )

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_aluno_nao_pode_cadastrar_acao(client):
    dados = {
        "descricao": "Verificar ventoinhas",
        "resultado": "Funcionando normalmente.",
        "relevante": True,
        "pontos": 5
    }

    with patch("app.get_connection") as conexao:
        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(1, tipo="aluno")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Acesso permitido apenas para professores."
    }

    conexao.assert_not_called()
def test_cadastrar_acao_sem_token(client):
    response = client.post(
        "/cenarios/5/acoes",
        json={
            "descricao": "Verificar ventoinhas",
            "resultado": "Funcionando normalmente.",
            "relevante": True,
            "pontos": 5
        }
    )

    assert response.status_code == 401
def test_professor_nao_pode_cadastrar_acao_em_cenario_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário criado por OUTRO professor (99).
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": 99},
    ]

    dados = {
        "descricao": "Verificar ventoinhas",
        "resultado": "Funcionando normalmente.",
        "relevante": True,
        "pontos": 5
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Você não tem permissão para modificar este cenário."
    }

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_cadastrar_acao_com_dados_invalidos(client):
    dados = {
        "descricao": "Verificar ventoinhas",
        "resultado": "Funcionando normalmente.",
        "relevante": True,
        "pontos": "cinco"
    }

    with patch("app.get_connection") as conexao:
        conexao.return_value.cursor.return_value.fetchone.return_value = (
            _professor_no_banco()
        )

        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 400

    assert response.get_json() == {
        "erro": "Informe corretamente todos os campos da investigação."
    }

    # Só a conferência do professor_required abriu conexão.
    conexao.assert_called_once()
def test_cadastrar_acao_sem_conexao(client):
    dados = {
        "descricao": "Verificar ventoinhas",
        "resultado": "Funcionando normalmente.",
        "relevante": True,
        "pontos": 5
    }

    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }
def test_cadastrar_dica_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário do professor + próximo nível.
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "ativo": 0, "criado_por": 2},
        {"proximo_nivel": 1},
    ]
    cursor.lastrowid = 55

    dados = {
        "nivel": 1,
        "texto": "Comece verificando as conexões externas do computador."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/dicas",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 201

    resultado = response.get_json()

    assert resultado["mensagem"] == "Dica cadastrada com sucesso!"
    assert resultado["dica"]["id"] == 55
    assert resultado["dica"]["cenario_id"] == 5
    assert resultado["dica"]["nivel"] == 1
    assert resultado["dica"]["texto"] == dados["texto"]

    inserts = [
        parametros
        for sql, parametros in _consultas_executadas(cursor)
        if "insert into dica" in sql
    ]
    assert len(inserts) == 1
    assert inserts[0] == (
        5,
        1,
        dados["texto"]
    )

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_somente_professor_pode_cadastrar_dica(client):
    dados = {
        "nivel": 1,
        "texto": "Verifique as conexões externas."
    }

    with patch("app.get_connection") as conexao:

        # Tentativa de acesso por um aluno.
        response_aluno = client.post(
            "/cenarios/5/dicas",
            json=dados,
            headers=gerar_headers(1, tipo="aluno")
        )

        assert response_aluno.status_code == 403

        assert response_aluno.get_json() == {
            "erro": "Acesso permitido apenas para professores."
        }

        # Tentativa de acesso sem token.
        response_sem_token = client.post(
            "/cenarios/5/dicas",
            json=dados
        )

        assert response_sem_token.status_code == 401

        conexao.assert_not_called()
def test_professor_nao_pode_cadastrar_dica_em_cenario_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário criado por OUTRO professor (99).
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": 99},
    ]

    dados = {
        "nivel": 1,
        "texto": "Verifique as conexões externas."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/dicas",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Você não tem permissão para modificar este cenário."
    }

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_cadastrar_dica_fora_da_sequencia(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": 2},
        {"proximo_nivel": 2},
    ]

    dados = {
        "nivel": 3,
        "texto": "Verifique o funcionamento dos componentes."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/dicas",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 409

    assert response.get_json() == {
        "erro": "A próxima dica deve possuir o nível 2."
    }

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_cadastrar_dica_com_dados_invalidos(client):

    with patch("app.get_connection") as conexao:
        conexao.return_value.cursor.return_value.fetchone.return_value = (
            _professor_no_banco()
        )

        # Nível informado com tipo incorreto.
        response_nivel = client.post(
            "/cenarios/5/dicas",
            json={
                "nivel": "1",
                "texto": "Verifique as conexões externas."
            },
            headers=gerar_headers(2, tipo="professor")
        )

        assert response_nivel.status_code == 400

        assert response_nivel.get_json() == {
            "erro": "Informe corretamente o nível e o texto da dica."
        }

        # Texto da dica vazio.
        response_texto = client.post(
            "/cenarios/5/dicas",
            json={
                "nivel": 1,
                "texto": "   "
            },
            headers=gerar_headers(2, tipo="professor")
        )

        assert response_texto.status_code == 400

        assert response_texto.get_json() == {
            "erro": "Preencha o texto da dica."
        }

        # Uma conexão por requisição, só para o professor_required.
        assert conexao.call_count == 2
def test_cadastrar_dica_sem_conexao(client):
    dados = {
        "nivel": 1,
        "texto": "Verifique as conexões externas."
    }

    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/cenarios/5/dicas",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }
def test_cadastrar_diagnostico_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário do professor + nenhum correto ainda.
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "ativo": 0, "criado_por": 2},
        {"diagnosticos_corretos": 0},
    ]
    cursor.lastrowid = 60

    dados = {
        "descricao": "Falha na fonte de alimentação",
        "correto": True,
        "explicacao": "Os testes indicam que a fonte é a causa do problema."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/diagnosticos",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 201

    resultado = response.get_json()

    assert resultado["mensagem"] == "Diagnóstico cadastrado com sucesso!"
    assert resultado["diagnostico"]["id"] == 60
    assert resultado["diagnostico"]["cenario_id"] == 5
    assert resultado["diagnostico"]["descricao"] == dados["descricao"]
    assert resultado["diagnostico"]["correto"] is True
    assert resultado["diagnostico"]["explicacao"] == dados["explicacao"]

    inserts = [
        parametros
        for sql, parametros in _consultas_executadas(cursor)
        if "insert into diagnostico" in sql
    ]
    assert len(inserts) == 1
    assert inserts[0] == (
        5,
        dados["descricao"],
        True,
        dados["explicacao"]
    )

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_somente_professor_pode_cadastrar_diagnostico(client):
    dados = {
        "descricao": "Falha na fonte de alimentação",
        "correto": True,
        "explicacao": "A fonte apresenta defeito."
    }

    with patch("app.get_connection") as conexao:

        # Tentativa de acesso por um aluno.
        response_aluno = client.post(
            "/cenarios/5/diagnosticos",
            json=dados,
            headers=gerar_headers(1, tipo="aluno")
        )

        assert response_aluno.status_code == 403

        assert response_aluno.get_json() == {
            "erro": "Acesso permitido apenas para professores."
        }

        # Tentativa de acesso sem token.
        response_sem_token = client.post(
            "/cenarios/5/diagnosticos",
            json=dados
        )

        assert response_sem_token.status_code == 401

        conexao.assert_not_called()
def test_professor_nao_pode_cadastrar_diagnostico_em_cenario_de_outro_usuario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário criado por OUTRO professor (99).
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": 99},
    ]

    dados = {
        "descricao": "Falha na fonte de alimentação",
        "correto": True,
        "explicacao": "A fonte apresenta defeito."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/diagnosticos",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Você não tem permissão para modificar este cenário."
    }

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_nao_permitir_dois_diagnosticos_corretos_no_cenario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": 2},
        {"diagnosticos_corretos": 1},
    ]

    dados = {
        "descricao": "Falha na memória RAM",
        "correto": True,
        "explicacao": "A memória apresenta defeito."
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/diagnosticos",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 409

    assert response.get_json() == {
        "erro": "Este cenário já possui um diagnóstico correto."
    }

    # Só consultas de leitura: professor no banco, cenário travado
    # (FOR UPDATE) e contagem de diagnósticos corretos. Nenhum INSERT.
    assert cursor.execute.call_count == 3
    assert not any(
        "insert" in sql for sql, _ in _consultas_executadas(cursor)
    )

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_cadastrar_diagnostico_com_dados_invalidos(client):

    with patch("app.get_connection") as conexao:
        conexao.return_value.cursor.return_value.fetchone.return_value = (
            _professor_no_banco()
        )

        # Campo correto com tipo inválido.
        response_tipo = client.post(
            "/cenarios/5/diagnosticos",
            json={
                "descricao": "Falha na fonte",
                "correto": "sim",
                "explicacao": "A fonte apresenta defeito."
            },
            headers=gerar_headers(2, tipo="professor")
        )

        assert response_tipo.status_code == 400

        assert response_tipo.get_json() == {
            "erro": "Informe corretamente a descrição, o status e a explicação do diagnóstico."
        }

        # Descrição vazia.
        response_descricao = client.post(
            "/cenarios/5/diagnosticos",
            json={
                "descricao": "   ",
                "correto": False,
                "explicacao": "Explicação do diagnóstico."
            },
            headers=gerar_headers(2, tipo="professor")
        )

        assert response_descricao.status_code == 400

        assert response_descricao.get_json() == {
            "erro": "Preencha a descrição e a explicação do diagnóstico."
        }

        # Uma conexão por requisição, só para o professor_required.
        assert conexao.call_count == 2
def test_cadastrar_diagnostico_sem_conexao(client):
    dados = {
        "descricao": "Falha na fonte de alimentação",
        "correto": True,
        "explicacao": "A fonte apresenta defeito."
    }

    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/cenarios/5/diagnosticos",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }
def test_listar_cenarios_professor_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.side_effect = [_professor_no_banco()]

    cursor.fetchall.return_value = [
        {
            "id": 10,
            "titulo": "Computador apresenta tela azul",
            "descricao": "O computador apresenta uma tela azul.",
            "categoria": "Hardware",
            "dificuldade": "medio",
            "ativo": 1,
            "criado_em": "2026-12-25 10:00:00",
            "total_acoes": 4,
            "total_dicas": 4,
            "total_diagnosticos": 4
        }
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/professor/cenarios",
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 200

    dados = response.get_json()
    cenarios = dados["cenarios"]

    assert len(cenarios) == 1
    assert cenarios[0]["id"] == 10
    assert cenarios[0]["titulo"] == "Computador apresenta tela azul"
    assert cenarios[0]["ativo"] is True
    assert cenarios[0]["total_acoes"] == 4
    assert cenarios[0]["total_dicas"] == 4
    assert cenarios[0]["total_diagnosticos"] == 4

    parametros = cursor.execute.call_args.args[1]
    assert parametros == (2,)

    sql = cursor.execute.call_args.args[0]
    assert "c.criado_por = %s" in sql

    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_listar_cenarios_professor_sem_cenarios(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.side_effect = [_professor_no_banco()]
    cursor.fetchall.return_value = []

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/professor/cenarios",
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 200
    assert response.get_json() == {
        "cenarios": []
    }

    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2
def test_aluno_nao_pode_listar_cenarios_professor(client):
    with patch("app.get_connection") as conexao:
        response = client.get(
            "/professor/cenarios",
            headers=gerar_headers(1, tipo="aluno")
        )

    assert response.status_code == 403

    assert response.get_json() == {
        "erro": "Acesso permitido apenas para professores."
    }

    conexao.assert_not_called()
def test_listar_cenarios_professor_sem_token(client):
    response = client.get("/professor/cenarios")

    assert response.status_code == 401
def test_listar_cenarios_professor_sem_conexao(client):
    with patch("app.get_connection", return_value=None):
        response = client.get(
            "/professor/cenarios",
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 500

    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }

# -----------------------------------------------------------------------------
# Cadastro de usuário (POST /usuarios)
# -----------------------------------------------------------------------------

def _dados_cadastro_valido():
    return {
        "nome": "Aluno Teste",
        "nome_usuario": "aluno_teste",
        "email": "Aluno.Teste@Exemplo.com",
        "senha": "senha12345",
        "aceitou_termos": True,
        "confirmou_aviso_privacidade": True,
    }


def test_cadastrar_usuario_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Nome de usuário ainda não cadastrado.
    cursor.fetchone.return_value = None
    cursor.lastrowid = 7

    dados = _dados_cadastro_valido()

    with patch("app.get_connection", return_value=connection):
        response = client.post("/usuarios", json=dados)

    assert response.status_code == 201

    resultado = response.get_json()

    assert resultado["mensagem"] == "Usuário cadastrado com sucesso!"
    assert resultado["usuario"] == {
        "id": 7,
        "nome": "Aluno Teste",
        "nome_usuario": "aluno_teste",
        # E-mail normalizado para letras minúsculas.
        "email": "aluno.teste@exemplo.com",
        "tipo": "aluno",
    }

    consultas = _consultas_executadas(cursor)

    # SELECT do nome de usuário + INSERT do usuário + 2 aceites.
    assert len(consultas) == 4

    # A senha é gravada com hash, nunca em texto puro.
    insert_usuario = [
        parametros
        for sql, parametros in consultas
        if "insert into usuario" in sql
    ]
    assert len(insert_usuario) == 1

    nome, nome_usuario, email, senha_hash = insert_usuario[0]
    assert nome == "Aluno Teste"
    assert nome_usuario == "aluno_teste"
    assert email == "aluno.teste@exemplo.com"
    assert senha_hash != dados["senha"]
    assert check_password_hash(senha_hash, dados["senha"])

    # Os aceites dos dois documentos são registrados para o novo usuário.
    aceites = [
        parametros
        for sql, parametros in consultas
        if "insert into registro_aceite_documento" in sql
    ]
    assert len(aceites) == 2
    assert {parametros[1] for parametros in aceites} == {
        "termos_uso",
        "aviso_privacidade",
    }
    assert all(parametros[0] == 7 for parametros in aceites)

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_cadastrar_usuario_sem_aceite_dos_termos(client):
    dados = _dados_cadastro_valido()
    dados["aceitou_termos"] = False

    with patch("app.get_connection") as conexao:
        response = client.post("/usuarios", json=dados)

    assert response.status_code == 400
    assert response.get_json() == {
        "erro": (
            "É necessário aceitar os Termos de Uso e confirmar a leitura "
            "do Aviso de Privacidade."
        )
    }

    conexao.assert_not_called()


def test_cadastrar_usuario_com_dados_invalidos(client):
    casos = []

    # Campos obrigatórios ausentes.
    casos.append(({}, "Todos os campos são obrigatórios."))

    # Nome apenas com espaços.
    dados = _dados_cadastro_valido()
    dados["nome"] = "   "
    casos.append((dados, "Preencha todos os campos."))

    # Nome de usuário com menos de 3 caracteres.
    dados = _dados_cadastro_valido()
    dados["nome_usuario"] = "ab"
    casos.append((
        dados,
        "O nome de usuário deve possuir pelo menos 3 caracteres.",
    ))

    # E-mail inválido.
    dados = _dados_cadastro_valido()
    dados["email"] = "sem-arroba"
    casos.append((dados, "Informe um endereço de e-mail válido."))

    # Senha com menos de 8 caracteres.
    dados = _dados_cadastro_valido()
    dados["senha"] = "curta"
    casos.append((
        dados,
        "A senha deve possuir pelo menos 8 caracteres.",
    ))

    with patch("app.get_connection") as conexao:
        for dados, mensagem in casos:
            response = client.post("/usuarios", json=dados)

            assert response.status_code == 400
            assert response.get_json() == {"erro": mensagem}

        # Corpo que não é JSON.
        response = client.post(
            "/usuarios",
            data="nao-e-json",
            content_type="text/plain",
        )

        assert response.status_code == 400
        assert response.get_json() == {
            "erro": "Envie os dados em formato JSON."
        }

        conexao.assert_not_called()


def test_cadastrar_usuario_duplicado(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Nome de usuário já existente no banco (e-mail diferente).
    cursor.fetchone.return_value = {
        "id": 3,
        "nome_usuario": "aluno_teste",
        "email": "outro@exemplo.com",
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/usuarios",
            json=_dados_cadastro_valido(),
        )

    assert response.status_code == 409
    assert response.get_json() == {
        "erro": "Este nome de usuário já está cadastrado."
    }

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_cadastrar_usuario_duplicado_integridade_banco(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    # A consulta não encontra o usuário, mas o INSERT viola a
    # unicidade no banco (erro 1062 do MySQL).
    cursor.execute.side_effect = [
        None,
        IntegrityError(
            "Duplicate entry 'aluno_teste' for key 'nome_usuario'",
            errno=1062,
        ),
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/usuarios",
            json=_dados_cadastro_valido(),
        )

    assert response.status_code == 409
    assert response.get_json() == {
        "erro": "Este nome de usuário já está cadastrado."
    }

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_cadastrar_usuario_sem_conexao(client):
    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/usuarios",
            json=_dados_cadastro_valido(),
        )

    assert response.status_code == 500
    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }


# -----------------------------------------------------------------------------
# Login (POST /login)
# -----------------------------------------------------------------------------

def _usuario_cadastrado(senha="senha12345"):
    return {
        "id": 7,
        "nome": "Aluno Teste",
        "nome_usuario": "aluno_teste",
        "email": "aluno.teste@exemplo.com",
        "senha_hash": generate_password_hash(senha),
        "Tipo": "aluno",
    }


def test_login_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = _usuario_cadastrado()

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/login",
            json={
                "nome_usuario": "aluno_teste",
                "senha": "senha12345",
            },
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["mensagem"] == "Login realizado com sucesso!"
    assert dados["usuario"] == {
        "id": 7,
        "nome": "Aluno Teste",
        "nome_usuario": "aluno_teste",
        "email": "aluno.teste@exemplo.com",
        "tipo": "aluno",
    }
    assert dados["token"]

    # O token carrega o id do usuário e o tipo dele.
    with app_module.app.app_context():
        token_decodificado = decode_token(dados["token"])

    assert token_decodificado["sub"] == "7"
    assert token_decodificado["tipo"] == "aluno"

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_login_senha_errada(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = _usuario_cadastrado()

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/login",
            json={
                "nome_usuario": "aluno_teste",
                "senha": "senha-errada",
            },
        )

    assert response.status_code == 401
    assert response.get_json() == {
        "erro": "Nome de usuário ou senha incorretos."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_login_usuario_inexistente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/login",
            json={
                "nome_usuario": "ninguem",
                "senha": "senha12345",
            },
        )

    # Mesma resposta da senha errada, sem revelar se o usuário existe.
    assert response.status_code == 401
    assert response.get_json() == {
        "erro": "Nome de usuário ou senha incorretos."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_login_com_dados_invalidos(client):
    with patch("app.get_connection") as conexao:
        # Campos ausentes.
        response = client.post("/login", json={})

        assert response.status_code == 400
        assert response.get_json() == {
            "erro": "Informe o nome de usuário e a senha."
        }

        # Nome de usuário apenas com espaços.
        response = client.post(
            "/login",
            json={"nome_usuario": "   ", "senha": "senha12345"},
        )

        assert response.status_code == 400
        assert response.get_json() == {
            "erro": "Preencha todos os campos."
        }

        # Corpo que não é JSON.
        response = client.post(
            "/login",
            data="nao-e-json",
            content_type="text/plain",
        )

        assert response.status_code == 400
        assert response.get_json() == {
            "erro": "Envie os dados em formato JSON."
        }

        conexao.assert_not_called()


def test_login_sem_conexao(client):
    with patch("app.get_connection", return_value=None):
        response = client.post(
            "/login",
            json={
                "nome_usuario": "aluno_teste",
                "senha": "senha12345",
            },
        )

    assert response.status_code == 500
    assert response.get_json() == {
        "erro": "Não foi possível conectar ao banco de dados."
    }


# -----------------------------------------------------------------------------
# Cenário nasce como rascunho e ativação (PATCH /cenarios/<id>/ativar)
# -----------------------------------------------------------------------------

def test_cadastrar_cenario_nasce_como_rascunho(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.side_effect = [_professor_no_banco()]
    cursor.lastrowid = 30

    dados = {
        "titulo": "Computador apresenta tela azul",
        "descricao": "O computador apresenta uma tela azul durante a utilização.",
        "categoria": "Hardware",
        "dificuldade": "medio",
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 201

    ativo, status = _ativo_e_status(response.get_json())
    assert ativo is False
    assert status == "rascunho"

    # O INSERT grava o cenário inativo (ativo = 0), como parâmetro
    # ou como valor fixo no próprio SQL.
    consultas = _consultas_executadas(cursor)
    inserts = [
        (sql, parametros)
        for sql, parametros in consultas
        if "insert into cenario" in sql
    ]
    assert len(inserts) == 1

    sql, parametros = inserts[0]
    assert "ativo" in sql
    assert 0 in parametros or ", 0" in sql or "(0" in sql

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_ativar_cenario_completo_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Cenário do professor 2 com conteúdo mínimo completo:
    # 3 ações, 2 dicas, 3 diagnósticos e exatamente 1 correto.
    _configurar_mock_ativacao(
        cursor,
        criado_por=2,
        total_acoes=3,
        total_dicas=2,
        total_diagnosticos=3,
        diagnosticos_corretos=1,
    )

    with patch("app.get_connection", return_value=connection):
        response = client.patch(
            "/cenarios/5/ativar",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 200

    ativo, status = _ativo_e_status(response.get_json())
    assert ativo is True
    assert status == "ativo"

    # A ativação é gravada no banco.
    updates = [
        sql
        for sql, _ in _consultas_executadas(cursor)
        if sql.startswith("update cenario")
    ]
    assert len(updates) == 1
    assert "ativo" in updates[0]

    connection.commit.assert_called_once()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_ativar_cenario_incompleto_falha(client):
    # Cada caso viola uma exigência do conteúdo mínimo:
    # >= 2 ações, >= 1 dica, >= 2 diagnósticos, exatamente 1 correto.
    casos = [
        {"total_acoes": 1},
        {"total_acoes": 0, "total_dicas": 0, "total_diagnosticos": 0,
         "diagnosticos_corretos": 0},
        {"total_dicas": 0},
        {"total_diagnosticos": 1},
        {"diagnosticos_corretos": 0},
        {"diagnosticos_corretos": 2},
    ]

    for contagens in casos:
        connection = MagicMock()
        cursor = MagicMock()

        connection.cursor.return_value = cursor
        _configurar_mock_ativacao(cursor, criado_por=2, **contagens)

        with patch("app.get_connection", return_value=connection):
            response = client.patch(
                "/cenarios/5/ativar",
                headers=gerar_headers(2, tipo="professor"),
            )

        assert response.status_code == 400, contagens
        assert "erro" in response.get_json()

        # Nada é ativado nem confirmado no banco.
        updates = [
            sql
            for sql, _ in _consultas_executadas(cursor)
            if sql.startswith("update cenario")
        ]
        assert updates == []
        connection.commit.assert_not_called()

        # Duas conexões fechadas: a do professor_required e a da rota
        # (o mock devolve a mesma conexão para as duas).
        assert cursor.close.call_count == 2
        assert connection.close.call_count == 2


def test_ativar_cenario_de_outro_professor_falha(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Cenário completo, mas criado pelo professor 99.
    _configurar_mock_ativacao(cursor, criado_por=99)

    with patch("app.get_connection", return_value=connection):
        response = client.patch(
            "/cenarios/5/ativar",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 403
    assert "erro" in response.get_json()

    updates = [
        sql
        for sql, _ in _consultas_executadas(cursor)
        if sql.startswith("update cenario")
    ]
    assert updates == []
    connection.commit.assert_not_called()

    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_ativar_cenario_inexistente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    _configurar_mock_ativacao(cursor, existe=False)

    with patch("app.get_connection", return_value=connection):
        response = client.patch(
            "/cenarios/9999/ativar",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 404
    assert "erro" in response.get_json()

    connection.commit.assert_not_called()
    # Duas conexões fechadas: a do professor_required e a da rota
    # (o mock devolve a mesma conexão para as duas).
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_aluno_nao_pode_ativar_cenario(client):
    with patch("app.get_connection") as conexao:
        response = client.patch(
            "/cenarios/5/ativar",
            headers=gerar_headers(1, tipo="aluno"),
        )

    assert response.status_code == 403
    assert response.get_json() == {
        "erro": "Acesso permitido apenas para professores."
    }

    conexao.assert_not_called()


# -----------------------------------------------------------------------------
# Cenário inativo oculto para aluno/público
# -----------------------------------------------------------------------------

def test_listar_cenarios_oculta_inativos(client):
    # Sem token (público) e como aluno, a listagem filtra os ativos.
    for headers in (None, gerar_headers(1, tipo="aluno")):
        connection = MagicMock()
        cursor = MagicMock()

        connection.cursor.return_value = cursor
        cursor.fetchall.return_value = [
            {
                "id": 1,
                "titulo": "Computador sem vídeo",
                "descricao": "O computador liga, mas não apresenta imagem.",
                "categoria": "Hardware",
                "dificuldade": "facil",
                "ativo": 1,
            }
        ]

        with patch("app.get_connection", return_value=connection):
            response = client.get("/cenarios", headers=headers)

        assert response.status_code == 200

        dados = response.get_json()
        assert len(dados) == 1
        assert dados[0]["id"] == 1

        # A consulta filtra somente cenários ativos.
        consultas = _consultas_executadas(cursor)
        assert any("ativo" in sql for sql, _ in consultas)

        cursor.close.assert_called_once()
        connection.close.assert_called_once()


def test_consultar_cenario_inativo_como_aluno_retorna_404(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Rascunho do professor 2, consultado por um aluno.
    _configurar_mock_consultar_cenario(cursor, {
        "id": 5,
        "titulo": "Computador apresenta tela azul",
        "descricao": "O computador apresenta uma tela azul.",
        "categoria": "Hardware",
        "dificuldade": "medio",
        "ativo": 0,
        "criado_por": 2,
    })

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/5",
            headers=gerar_headers(1, tipo="aluno"),
        )

    assert response.status_code == 404
    assert "erro" in response.get_json()

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_consultar_cenario_inativo_como_professor_dono(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # O mesmo rascunho, consultado pelo professor dono (id 2).
    _configurar_mock_consultar_cenario(cursor, {
        "id": 5,
        "titulo": "Computador apresenta tela azul",
        "descricao": "O computador apresenta uma tela azul.",
        "categoria": "Hardware",
        "dificuldade": "medio",
        "ativo": 0,
        "criado_por": 2,
    })

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/cenarios/5",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 200

    dados = response.get_json()
    assert dados["cenario"]["id"] == 5
    assert not dados["cenario"]["ativo"]

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_iniciar_tentativa_em_cenario_inativo_falha(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    def fetchone():
        sql, _ = _ultima_consulta(cursor)

        if "from usuario" in sql:
            return {"id": 1}

        if "from cenario" in sql:
            where = sql.split("where", 1)[1] if "where" in sql else ""

            # Se a consulta filtra os ativos, o banco não devolve
            # o rascunho; senão, a rota recebe ativo = 0 e recusa.
            if "ativo" in where and "criado_por" not in where:
                return None

            return {
                "id": 5,
                "titulo": "Computador apresenta tela azul",
                "ativo": 0,
                "criado_por": 2,
            }

        return None

    cursor.fetchone.side_effect = fetchone

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas",
            json={"cenario_id": 5},
            headers=gerar_headers(1, tipo="aluno"),
        )

    assert response.status_code == 404
    assert "erro" in response.get_json()

    # Nenhuma tentativa é criada.
    inserts = [
        sql
        for sql, _ in _consultas_executadas(cursor)
        if "insert into tentativa" in sql
    ]
    assert inserts == []
    connection.commit.assert_not_called()

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


# -----------------------------------------------------------------------------
# Penalidades e mínimo de investigações
# -----------------------------------------------------------------------------

def test_solicitar_dica_cobra_penalidade(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 7,
            "usuario_id": 1,
            "cenario_id": 1,
            "concluida": 0,
        },
        {
            "proximo_nivel": 1,
        },
        {
            "id": 1,
            "nivel": 1,
            "texto": "Comece verificando os elementos relacionados à imagem.",
        },
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/7/dicas",
            headers=gerar_headers(1),
        )

    assert response.status_code == 200

    dados = response.get_json()
    assert dados["penalidade"] == 2

    # A penalidade de 2 pontos é gravada em dica_tentativa.
    inserts = [
        (sql, parametros)
        for sql, parametros in _consultas_executadas(cursor)
        if "insert into dica_tentativa" in sql
    ]
    assert len(inserts) == 1

    sql, parametros = inserts[0]
    assert "penalidade" in sql
    assert 2 in parametros or ", 2" in sql or "(2" in sql

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_finalizar_com_menos_de_duas_investigacoes_falha(client):
    diagnostico_correto = {
        "id": 8,
        "descricao": "Falha na memória RAM",
        "correto": 1,
        "explicacao": "A memória RAM apresenta uma falha.",
    }

    for total_investigacoes in (0, 1):
        connection = MagicMock()
        cursor = MagicMock()

        connection.cursor.return_value = cursor

        _configurar_mock_finalizar(
            cursor,
            diagnostico_correto,
            total_investigacoes=total_investigacoes,
            pontos_acoes=5 * total_investigacoes,
        )

        with patch("app.get_connection", return_value=connection):
            response = client.post(
                "/tentativas/2/finalizar",
                json={"diagnostico_id": 8},
                headers=gerar_headers(1),
            )

        assert response.status_code == 400, total_investigacoes
        assert "erro" in response.get_json()

        cursor.close.assert_called_once()
        connection.close.assert_called_once()


def test_penalidade_de_dica_entra_na_pontuacao_final(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # 15 pontos de investigações, 2 dicas utilizadas (2 pontos cada)
    # e nenhum diagnóstico incorreto: 15 - 4 = 11.
    _configurar_mock_finalizar(
        cursor,
        {
            "id": 8,
            "descricao": "Falha na memória RAM",
            "correto": 1,
            "explicacao": "A memória RAM apresenta uma falha.",
        },
        total_investigacoes=3,
        pontos_acoes=15,
        penalidades_erros=0,
        penalidades_dicas=4,
    )

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/finalizar",
            json={"diagnostico_id": 8},
            headers=gerar_headers(1),
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["diagnostico_correto"] is True
    assert dados["pontuacao"] == 11.0
    assert dados["tentativa_concluida"] is True

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_diagnostico_errado_custa_cinco_pontos(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # 15 pontos de investigações e um diagnóstico incorreto, cuja
    # penalidade gravada (5) já entra na soma devolvida pelo banco:
    # 15 - 5 = 10, e a tentativa continua aberta.
    _configurar_mock_finalizar(
        cursor,
        {
            "id": 9,
            "descricao": "Falha na fonte de alimentação",
            "correto": 0,
            "explicacao": "A fonte está funcionando normalmente.",
        },
        total_investigacoes=3,
        pontos_acoes=15,
        penalidades_erros=5,
        penalidades_dicas=0,
    )

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/2/finalizar",
            json={"diagnostico_id": 9},
            headers=gerar_headers(1),
        )

    assert response.status_code == 200

    dados = response.get_json()

    assert dados["diagnostico_correto"] is False
    assert dados["penalidade"] == 5.0
    assert dados["pontuacao"] == 10.0
    assert dados["tentativa_concluida"] is False

    # A penalidade gravada na resposta é 5 (não mais 2).
    inserts = [
        parametros
        for sql, parametros in _consultas_executadas(cursor)
        if "insert into resposta_diagnostico" in sql
    ]
    assert len(inserts) == 1
    assert 5 in inserts[0] or 5.0 in inserts[0]

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


# -----------------------------------------------------------------------------
# Cenários do seed editáveis e adoção pelo professor
# -----------------------------------------------------------------------------

def _updates_adocao(cursor):
    """UPDATEs de adoção (gravar criado_por) executados no mock."""
    return [
        (sql, parametros)
        for sql, parametros in _consultas_executadas(cursor)
        if sql.startswith("update cenario") and "criado_por" in sql
    ]


def test_professor_adiciona_acao_em_cenario_do_seed_e_adota(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário do seed (criado_por NULL).
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": None},
    ]
    cursor.lastrowid = 46

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/acoes",
            json={
                "descricao": "Verificar o cabo de vídeo",
                "resultado": "O cabo está bem conectado.",
                "relevante": True,
                "pontos": 5,
            },
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 201
    assert response.get_json()["acao"]["id"] == 46

    # Adoção: criado_por do cenário do seed vira o professor (2),
    # na mesma transação da edição, com a linha travada (FOR UPDATE).
    adocoes = _updates_adocao(cursor)
    assert len(adocoes) == 1
    assert adocoes[0][1] == (2, 5)
    assert "criado_por is null" in adocoes[0][0]
    assert any(
        "for update" in sql for sql, _ in _consultas_executadas(cursor)
    )

    connection.commit.assert_called_once()
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_professor_adiciona_dica_em_cenario_do_seed_e_adota(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário do seed + próximo nível (5, depois
    # das 4 dicas que os seeds já trazem).
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": None},
        {"proximo_nivel": 5},
    ]
    cursor.lastrowid = 56

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/dicas",
            json={
                "nivel": 5,
                "texto": "Releia o resultado das investigações.",
            },
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 201
    assert response.get_json()["dica"]["nivel"] == 5

    adocoes = _updates_adocao(cursor)
    assert len(adocoes) == 1
    assert adocoes[0][1] == (2, 5)

    connection.commit.assert_called_once()
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_professor_adiciona_diagnostico_em_cenario_do_seed_e_adota(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Professor no banco + cenário do seed, que já tem 1 diagnóstico
    # correto: a nova alternativa entra como incorreta.
    cursor.fetchone.side_effect = [
        _professor_no_banco(),
        {"id": 5, "criado_por": None},
        {"diagnosticos_corretos": 1},
    ]
    cursor.lastrowid = 61

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios/5/diagnosticos",
            json={
                "descricao": "Falha no monitor",
                "correto": False,
                "explicacao": "O monitor funciona em outro computador.",
            },
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 201
    assert response.get_json()["diagnostico"]["id"] == 61

    # A linha do cenário é travada (FOR UPDATE) para reforçar a
    # checagem de exatamente 1 diagnóstico correto.
    assert any(
        "from cenario" in sql and "for update" in sql
        for sql, _ in _consultas_executadas(cursor)
    )

    adocoes = _updates_adocao(cursor)
    assert len(adocoes) == 1
    assert adocoes[0][1] == (2, 5)

    connection.commit.assert_called_once()
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_ativar_cenario_do_seed_ja_ativo_e_idempotente(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Cenário do seed (criado_por NULL) já ativo, como os do SQL.
    _configurar_mock_ativacao(cursor, criado_por=None, ativo=1)

    with patch("app.get_connection", return_value=connection):
        response = client.patch(
            "/cenarios/5/ativar",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 200

    ativo, status = _ativo_e_status(response.get_json())
    assert ativo is True
    assert status == "ativo"

    # Idempotente: nenhum UPDATE (nem adoção) e nenhum commit.
    assert _updates_adocao(cursor) == []
    connection.commit.assert_not_called()

    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


def test_ativar_cenario_do_seed_inativo_adota(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Cenário do seed inativo, mas com o conteúdo mínimo completo.
    _configurar_mock_ativacao(cursor, criado_por=None, ativo=0)

    with patch("app.get_connection", return_value=connection):
        response = client.patch(
            "/cenarios/5/ativar",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 200

    ativo, status = _ativo_e_status(response.get_json())
    assert ativo is True
    assert status == "ativo"

    # A ativação grava ativo e adota o cenário (criado_por = 2).
    adocoes = _updates_adocao(cursor)
    assert len(adocoes) == 1
    assert adocoes[0][1] == (2, 5, 2)
    assert "ativo" in adocoes[0][0]

    connection.commit.assert_called_once()
    assert cursor.close.call_count == 2
    assert connection.close.call_count == 2


# -----------------------------------------------------------------------------
# Login: hash fictício e rate-limit
# -----------------------------------------------------------------------------

def test_login_usuario_inexistente_verifica_hash_ficticio(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection), patch(
        "app.check_password_hash", return_value=False
    ) as verificar_hash:
        response = client.post(
            "/login",
            json={"nome_usuario": "ninguem", "senha": "senha12345"},
        )

    assert response.status_code == 401

    # Mesmo sem usuário, um hash é verificado (o fictício), para o
    # tempo de resposta não revelar que o usuário não existe.
    verificar_hash.assert_called_once_with(
        app_module.HASH_FICTICIO_LOGIN, "senha12345"
    )


def test_login_rate_limit_apos_dez_falhas(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    dados = {"nome_usuario": "usuario_rate_limit", "senha": "errada123"}

    with patch("app.get_connection", return_value=connection):
        # As 10 primeiras falhas respondem 401 normalmente.
        for _ in range(10):
            response = client.post("/login", json=dados)
            assert response.status_code == 401

        # A 11ª tentativa na janela de 5 minutos é barrada com 429,
        # antes mesmo de consultar o banco.
        response = client.post("/login", json=dados)

    assert response.status_code == 429
    assert response.get_json() == {
        "erro": (
            "Muitas tentativas de login. Aguarde alguns minutos "
            "e tente novamente."
        )
    }
    assert cursor.execute.call_count == 10


def test_login_com_sucesso_limpa_rate_limit(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    usuario = _usuario_cadastrado()
    # Hash rápido só para o teste não gastar tempo com scrypt.
    usuario["senha_hash"] = generate_password_hash(
        "senha12345", method="pbkdf2:sha256:1000"
    )
    usuario["nome_usuario"] = "aluno_rate_limit"
    cursor.fetchone.return_value = usuario

    with patch("app.get_connection", return_value=connection):
        # 9 falhas: ainda abaixo do limite de 10.
        for _ in range(9):
            response = client.post(
                "/login",
                json={
                    "nome_usuario": "aluno_rate_limit",
                    "senha": "senha-errada",
                },
            )
            assert response.status_code == 401

        # Sucesso limpa o contador de falhas.
        response = client.post(
            "/login",
            json={
                "nome_usuario": "aluno_rate_limit",
                "senha": "senha12345",
            },
        )
        assert response.status_code == 200

        # Outras 9 falhas não bloqueiam, porque o contador zerou.
        for _ in range(9):
            response = client.post(
                "/login",
                json={
                    "nome_usuario": "aluno_rate_limit",
                    "senha": "senha-errada",
                },
            )
            assert response.status_code == 401

        response = client.post(
            "/login",
            json={
                "nome_usuario": "aluno_rate_limit",
                "senha": "senha12345",
            },
        )
        assert response.status_code == 200


# -----------------------------------------------------------------------------
# Cadastro com e-mail duplicado
# -----------------------------------------------------------------------------

def test_cadastrar_usuario_email_duplicado(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    # Outro nome de usuário, mas o mesmo e-mail já cadastrado. O
    # cadastro informa "Aluno.Teste@Exemplo.com" (com maiúsculas):
    # a comparação é case-insensitive.
    cursor.fetchone.return_value = {
        "id": 3,
        "nome_usuario": "outro_aluno",
        "email": "aluno.teste@exemplo.com",
    }

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/usuarios",
            json=_dados_cadastro_valido(),
        )

    assert response.status_code == 409
    assert response.get_json() == {
        "erro": "Este e-mail já está cadastrado."
    }

    # A consulta compara o e-mail em minúsculas dos dois lados.
    consultas = _consultas_executadas(cursor)
    assert any("lower(email)" in sql for sql, _ in consultas)
    assert not any("insert" in sql for sql, _ in consultas)

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


# -----------------------------------------------------------------------------
# Tipo conferido no banco (token congelado não basta)
# -----------------------------------------------------------------------------

def test_professor_rebaixado_no_banco_recebe_403(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Token diz professor, mas o tipo atual no banco é aluno.
    cursor.fetchone.return_value = {"id": 2, "tipo": "aluno"}

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/cenarios",
            json={
                "titulo": "Novo cenário",
                "descricao": "Descrição do cenário.",
                "categoria": "Hardware",
                "dificuldade": "facil",
            },
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 403
    assert response.get_json() == {
        "erro": "Acesso permitido apenas para professores."
    }

    # Só a conferência no banco foi executada; nada foi cadastrado.
    assert cursor.execute.call_count == 1
    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_professor_excluido_no_banco_recebe_401(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    # Token de professor válido, mas o usuário não existe mais.
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/professor/cenarios",
            headers=gerar_headers(2, tipo="professor"),
        )

    assert response.status_code == 401
    assert response.get_json() == {
        "erro": "Usuário não encontrado."
    }

    cursor.close.assert_called_once()
    connection.close.assert_called_once()


def test_desempenho_usuario_excluido_recebe_401(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = None

    with patch("app.get_connection", return_value=connection):
        response = client.get(
            "/desempenho",
            headers=gerar_headers(1, tipo="aluno"),
        )

    assert response.status_code == 401
    assert response.get_json() == {
        "erro": "Usuário não encontrado."
    }

    # Nenhuma consulta de desempenho é feita para usuário inexistente.
    cursor.fetchall.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


# -----------------------------------------------------------------------------
# Dica duplicada por concorrência vira 409 (não 500)
# -----------------------------------------------------------------------------

def test_solicitar_dica_duplicada_retorna_409(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.side_effect = [
        {
            "id": 7,
            "usuario_id": 1,
            "cenario_id": 1,
            "concluida": 0,
        },
        {"proximo_nivel": 1},
        {
            "id": 1,
            "nivel": 1,
            "texto": "Comece verificando os elementos relacionados à imagem.",
        },
    ]

    # O INSERT em dica_tentativa viola a UNIQUE (tentativa_id,
    # dica_id): outra solicitação simultânea registrou a mesma dica.
    cursor.execute.side_effect = [
        None,
        None,
        None,
        IntegrityError(
            "Duplicate entry '7-1' for key 'uq_dica_tentativa'",
            errno=1062,
        ),
    ]

    with patch("app.get_connection", return_value=connection):
        response = client.post(
            "/tentativas/7/dicas",
            headers=gerar_headers(1),
        )

    assert response.status_code == 409
    assert response.get_json() == {
        "erro": "Esta dica já foi solicitada nesta tentativa."
    }

    # A tentativa é travada com FOR UPDATE logo na primeira consulta.
    consultas = _consultas_executadas(cursor)
    assert "for update" in consultas[0][0]

    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()


# -----------------------------------------------------------------------------
# Validações de tamanho e faixa na API
# -----------------------------------------------------------------------------

def test_validacoes_de_tamanho_e_faixa_do_professor(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = _professor_no_banco()

    casos = [
        # Pontos da ação acima do teto de 100.
        (
            "/cenarios/5/acoes",
            {
                "descricao": "Verificar ventoinhas",
                "resultado": "Funcionando normalmente.",
                "relevante": True,
                "pontos": 101,
            },
            "Informe uma pontuação entre 0 e 100.",
        ),
        # Nível de dica acima do teto de 10.
        (
            "/cenarios/5/dicas",
            {"nivel": 11, "texto": "Verifique as conexões."},
            "Informe um nível entre 1 e 10.",
        ),
        # Texto da dica acima de 1000 caracteres.
        (
            "/cenarios/5/dicas",
            {"nivel": 1, "texto": "a" * 1001},
            "O texto da dica ultrapassa o tamanho permitido.",
        ),
        # Descrição do cenário acima de 2000 caracteres.
        (
            "/cenarios",
            {
                "titulo": "Novo cenário",
                "descricao": "a" * 2001,
                "categoria": "Hardware",
                "dificuldade": "facil",
            },
            (
                "O título, a descrição ou a categoria ultrapassa "
                "o tamanho permitido."
            ),
        ),
        # Explicação do diagnóstico acima de 2000 caracteres.
        (
            "/cenarios/5/diagnosticos",
            {
                "descricao": "Falha na fonte",
                "correto": False,
                "explicacao": "a" * 2001,
            },
            (
                "A descrição ou a explicação ultrapassa "
                "o tamanho permitido."
            ),
        ),
    ]

    with patch("app.get_connection", return_value=connection):
        for rota, dados, mensagem in casos:
            response = client.post(
                rota,
                json=dados,
                headers=gerar_headers(2, tipo="professor"),
            )

            assert response.status_code == 400, rota
            assert response.get_json() == {"erro": mensagem}, rota

    # Nenhum cadastro foi gravado: só as consultas de conferência
    # do professor no banco foram executadas.
    assert not any(
        "insert" in sql for sql, _ in _consultas_executadas(cursor)
    )
    connection.commit.assert_not_called()
