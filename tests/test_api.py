from unittest.mock import MagicMock, patch
import app as app_module
from flask_jwt_extended import create_access_token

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

    cursor.fetchone.side_effect = [
    {
        "id": 2,
        "usuario_id": 1,
        "cenario_id": 1,
        "concluida": 0,
    },
    {
        "id": 8,
        "descricao": "Falha na memória RAM",
        "correto": 1,
        "explicacao": "A memória RAM apresenta uma falha.",
    },
    None,           # Diagnóstico ainda não foi respondido.
    {"total": 5},   # Pontos obtidos nas investigações.
    {"total": 0},   # Penalidades acumuladas.
]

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
    assert cursor.execute.call_count == 3

    for consulta in cursor.execute.call_args_list:
        assert consulta.args[1] == (1,)

    cursor.close.assert_called_once()
    connection.close.assert_called_once()

def test_cadastrar_cenario_com_sucesso(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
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
    assert resultado["cenario"]["ativo"] is True
    assert resultado["cenario"]["criado_por"] == 2

    parametros = cursor.execute.call_args.args[1]

    assert parametros == (
        dados["titulo"],
        dados["descricao"],
        dados["categoria"],
        "medio",
        2
    )

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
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
        response = client.post(
            "/cenarios",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 400

    assert response.get_json() == {
        "erro": "Informe uma dificuldade válida: facil, medio ou dificil."
    }

    conexao.assert_not_called()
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
    cursor.fetchone.return_value = {"id": 5}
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
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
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
    cursor.fetchone.return_value = None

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

    assert response.status_code == 404

    assert response.get_json() == {
        "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
    }

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_cadastrar_acao_com_dados_invalidos(client):
    dados = {
        "descricao": "Verificar ventoinhas",
        "resultado": "Funcionando normalmente.",
        "relevante": True,
        "pontos": "cinco"
    }

    with patch("app.get_connection") as conexao:
        response = client.post(
            "/cenarios/5/acoes",
            json=dados,
            headers=gerar_headers(2, tipo="professor")
        )

    assert response.status_code == 400

    assert response.get_json() == {
        "erro": "Informe corretamente todos os campos da investigação."
    }

    conexao.assert_not_called()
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
    cursor.fetchone.return_value = {
        "id": 5,
        "proximo_nivel": 1
    }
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

    parametros = cursor.execute.call_args_list[1].args[1]

    assert parametros == (
        5,
        1,
        dados["texto"]
    )

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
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
    cursor.fetchone.return_value = None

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

    assert response.status_code == 404

    assert response.get_json() == {
        "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
    }

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_cadastrar_dica_fora_da_sequencia(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
    cursor.fetchone.return_value = {
        "id": 5,
        "proximo_nivel": 2
    }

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
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_cadastrar_dica_com_dados_invalidos(client):

    with patch("app.get_connection") as conexao:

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

        conexao.assert_not_called()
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
    cursor.fetchone.return_value = {
        "id": 5,
        "diagnosticos_corretos": 0
    }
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

    parametros = cursor.execute.call_args_list[1].args[1]

    assert parametros == (
        5,
        dados["descricao"],
        True,
        dados["explicacao"]
    )

    connection.commit.assert_called_once()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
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
    cursor.fetchone.return_value = None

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

    assert response.status_code == 404

    assert response.get_json() == {
        "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
    }

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_nao_permitir_dois_diagnosticos_corretos_no_cenario(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor

    cursor.fetchone.return_value = {
        "id": 5,
        "diagnosticos_corretos": 1
    }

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

    # Apenas a consulta do cenário deve ter sido executada.
    assert cursor.execute.call_count == 1

    connection.commit.assert_not_called()
    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_cadastrar_diagnostico_com_dados_invalidos(client):

    with patch("app.get_connection") as conexao:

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

        conexao.assert_not_called()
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

    cursor.close.assert_called_once()
    connection.close.assert_called_once()
def test_listar_cenarios_professor_sem_cenarios(client):
    connection = MagicMock()
    cursor = MagicMock()

    connection.cursor.return_value = cursor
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

    cursor.close.assert_called_once()
    connection.close.assert_called_once()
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