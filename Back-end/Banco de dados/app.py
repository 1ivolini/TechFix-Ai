"""
Módulo principal da API do TECHFIX AI.

Este módulo implementa as rotas e regras de negócio
responsáveis pela comunicação entre o frontend Vue.js
e o banco de dados MySQL.

Principais responsabilidades:
    - Configurar a aplicação Flask.
    - Configurar o acesso à API por meio do CORS.
    - Gerenciar a autenticação utilizando JWT.
    - Cadastrar e autenticar usuários.
    - Consultar os estudos de caso.
    - Gerenciar as tentativas dos usuários.
    - Registrar investigações e dicas.
    - Avaliar os diagnósticos e calcular a pontuação.
    - Recuperar o histórico das tentativas.
"""
import os
from pathlib import Path
from datetime import timedelta
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from mysql.connector import Error, IntegrityError
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
)

from database import get_connection


# -----------------------------------------------------------------------------
# Configurações da aplicação
# -----------------------------------------------------------------------------

# Carregar as configurações do arquivo .env localizado ao lado deste arquivo.
ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_FILE)

app = Flask(__name__)

# Configurar as origens permitidas para acessar a API.
origens_configuradas = os.getenv(
    "FRONTEND_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)

origens_frontend = [
    origem.strip()
    for origem in origens_configuradas.split(",")
    if origem.strip()
]

CORS(
    app,
    resources={
        r".*": {
            "origins": origens_frontend,
        }
    },
)

# Configurar a autenticação JWT com uma chave persistente.
jwt_secret_key = os.getenv("JWT_SECRET_KEY")

if not jwt_secret_key:
    raise RuntimeError(
        "A variável JWT_SECRET_KEY não foi configurada no arquivo .env."
    )

app.config["JWT_SECRET_KEY"] = jwt_secret_key
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=2)

jwt = JWTManager(app)
# -----------------------------------------------------------------------------
# Controle de acesso para professores
# -----------------------------------------------------------------------------

def professor_required(func):
    """
    Restringe o acesso à rota para usuários com perfil de professor.

    Primeiro verifica se existe um token JWT válido.
    Depois verifica o tipo de usuário armazenado no token.
    """

    @wraps(func)
    @jwt_required()
    def verificar_permissao(*args, **kwargs):

        dados_token = get_jwt()

        if dados_token.get("tipo") != "professor":
            return jsonify({
                "erro": "Acesso permitido apenas para professores."
            }), 403

        return func(*args, **kwargs)

    return verificar_permissao
# Versões dos documentos utilizados no cadastro.
# Valores provisórios para testes durante o desenvolvimento.
VERSAO_TERMOS = os.getenv("TERMOS_VERSAO", "rascunho-1")
VERSAO_AVISO_PRIVACIDADE = os.getenv(
    "AVISO_PRIVACIDADE_VERSAO",
    "rascunho-1",
)

def gerar_headers(usuario_id=1):
    """
    Gera um cabeçalho HTTP contendo um token JWT.

    Esta função auxilia na realização de requisições
    autenticadas durante os testes locais da API.

    Args:
        usuario_id (int): Identificador do usuário utilizado
            para gerar o token. O valor padrão é 1.

    Returns:
        dict: Dicionário contendo o cabeçalho Authorization
            com o token no formato Bearer.
    """

    with app.app_context():
        token = create_access_token(identity=str(usuario_id))

    return {"Authorization": f"Bearer {token}"}

# -----------------------------------------------------------------------------
# Rota inicial
# -----------------------------------------------------------------------------


@app.route("/", methods=["GET"])
def inicio():
    """
    Disponibiliza uma rota inicial para verificar
    se a API do TECHFIX AI está em funcionamento.

    Método HTTP:
        GET

    Endpoint:
        /

    Returns:
        Response: Mensagem em formato JSON informando
            que a API está funcionando.

    Status:
        200: Requisição realizada com sucesso.
    """

    return jsonify({
        "mensagem": "API do TECHFIX AI funcionando!",
    }), 200


# -----------------------------------------------------------------------------
# Cadastro de usuários
# -----------------------------------------------------------------------------

@app.route("/usuarios", methods=["POST"])
def cadastrar_usuario():
    """
    Realiza o cadastro de um novo usuário no TECHFIX AI.

    Recebe os dados do usuário por meio de uma requisição
    HTTP POST em formato JSON.

    Dados esperados:
        nome (str): Nome completo do usuário.
        nome_usuario (str): Nome de usuário para identificação.
        email (str): Endereço de e-mail do usuário.
        senha (str): Senha utilizada para autenticação.
        aceitou_termos (bool): Confirmação de aceite dos Termos de Uso.
        confirmou_aviso_privacidade (bool): Confirmação de leitura
            do Aviso de Privacidade.

    Processamento:
        - Valida os campos obrigatórios.
        - Verifica o aceite dos documentos.
        - Remove espaços desnecessários e normaliza o e-mail.
        - Verifica os limites de caracteres.
        - Verifica se o nome de usuário já está cadastrado.
        - Gera o hash da senha.
        - Registra o usuário com o perfil inicial de aluno.
        - Registra os aceites dos documentos.
        - Confirma a transação no banco de dados.

    Returns:
        Response: Resposta JSON com os dados do usuário cadastrado
            ou uma mensagem de erro.

    Códigos HTTP:
        201: Usuário cadastrado com sucesso.
        400: Dados inválidos ou campos obrigatórios ausentes.
        409: Nome de usuário já cadastrado.
        500: Erro de conexão ou processamento no banco de dados.
    """

    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON.",
        }), 400

    nome = dados.get("nome")
    nome_usuario = dados.get("nome_usuario")
    email = dados.get("email")
    senha = dados.get("senha")

    if not all(
        isinstance(valor, str)
        for valor in [nome, nome_usuario, email, senha]
    ):
        return jsonify({
            "erro": "Todos os campos são obrigatórios.",
        }), 400

    # Verificar os registros de aceite.
    aceitou_termos = dados.get("aceitou_termos")
    confirmou_aviso_privacidade = dados.get(
        "confirmou_aviso_privacidade"
    )

    if (
        aceitou_termos is not True
        or confirmou_aviso_privacidade is not True
    ):
        return jsonify({
            "erro": (
                "É necessário aceitar os Termos de Uso e confirmar a leitura "
                "do Aviso de Privacidade."
            ),
        }), 400

    # Remover espaços desnecessários.
    nome = nome.strip()
    nome_usuario = nome_usuario.strip()
    email = email.strip().lower()

    if not nome or not nome_usuario or not email or not senha:
        return jsonify({
            "erro": "Preencha todos os campos.",
        }), 400

    if len(nome) > 100 or len(nome_usuario) > 50 or len(email) > 150:
        return jsonify({
            "erro": "Um ou mais campos ultrapassam o tamanho permitido.",
        }), 400

    if len(nome_usuario) < 3:
        return jsonify({
            "erro": "O nome de usuário deve possuir pelo menos 3 caracteres.",
        }), 400

    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        return jsonify({
            "erro": "Informe um endereço de e-mail válido.",
        }), 400

    if len(senha) < 8:
        return jsonify({
            "erro": "A senha deve possuir pelo menos 8 caracteres.",
        }), 400

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se o nome de usuário já existe.
        cursor.execute(
            "SELECT id FROM usuario WHERE nome_usuario = %s",
            (nome_usuario,),
        )

        if cursor.fetchone() is not None:
            return jsonify({
                "erro": "Este nome de usuário já está cadastrado.",
            }), 409

        senha_hash = generate_password_hash(senha)

        # Cadastrar o usuário como aluno.
        cursor.execute(
            """
            INSERT INTO usuario (
                nome,
                nome_usuario,
                email,
                senha_hash
            )
            VALUES (%s, %s, %s, %s)
            """,
            (nome, nome_usuario, email, senha_hash),
        )

        usuario_id = cursor.lastrowid

        # Registrar a aceitação dos Termos de Uso.
        cursor.execute(
            """
            INSERT INTO registro_aceite_documento (
                usuario_id,
                tipo_documento,
                versao_documento
            )
            VALUES (%s, %s, %s)
            """,
            (usuario_id, "termos_uso", VERSAO_TERMOS),
        )

        # Registrar a confirmação de leitura do Aviso de Privacidade.
        cursor.execute(
            """
            INSERT INTO registro_aceite_documento (
                usuario_id,
                tipo_documento,
                versao_documento
            )
            VALUES (%s, %s, %s)
            """,
            (
                usuario_id,
                "aviso_privacidade",
                VERSAO_AVISO_PRIVACIDADE,
            ),
        )

        # Confirmar tudo somente após os três INSERTs.
        connection.commit()

        return jsonify({
            "mensagem": "Usuário cadastrado com sucesso!",
            "usuario": {
                "id": usuario_id,
                "nome": nome,
                "nome_usuario": nome_usuario,
                "email": email,
                "tipo": "aluno",
            },
        }), 201

    except Error as erro:
        connection.rollback()

        if erro.errno == 1062:
            return jsonify({
                "erro": "Este nome de usuário já está cadastrado.",
            }), 409

        app.logger.exception("Erro ao cadastrar usuário")

        return jsonify({
            "erro": "Não foi possível cadastrar o usuário.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Login
# -----------------------------------------------------------------------------

@app.route("/login", methods=["POST"])

def login():
    """
    Realiza a autenticação de um usuário no TECHFIX AI.

    Recebe o nome de usuário e a senha por meio de uma
    requisição HTTP POST em formato JSON.

    Dados esperados:
        nome_usuario (str): Nome de usuário cadastrado.
        senha (str): Senha utilizada durante o cadastro.

    Processamento:
        - Valida o formato dos dados recebidos.
        - Verifica se os campos obrigatórios foram preenchidos.
        - Consulta o usuário no banco de dados.
        - Verifica a senha informada utilizando o hash armazenado.
        - Gera um token JWT após a autenticação.
        - Inclui o identificador e o tipo de usuário no token.
        - Retorna os dados básicos do usuário autenticado.
        - Encerra o cursor e a conexão com o banco de dados.

    Returns:
        Response: Resposta JSON contendo o token de autenticação
            e os dados do usuário ou uma mensagem de erro.

    Códigos HTTP:
        200: Login realizado com sucesso.
        400: Dados inválidos ou campos obrigatórios ausentes.
        401: Nome de usuário ou senha incorretos.
        500: Erro de conexão ou processamento no banco de dados.
    """
    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON.",
        }), 400

    nome_usuario = dados.get("nome_usuario")
    senha = dados.get("senha")

    if not isinstance(nome_usuario, str) or not isinstance(senha, str):
        return jsonify({
            "erro": "Informe o nome de usuário e a senha.",
        }), 400

    nome_usuario = nome_usuario.strip()

    if not nome_usuario or not senha:
        return jsonify({
            "erro": "Preencha todos os campos.",
        }), 400

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, nome, nome_usuario, email, senha_hash, Tipo
            FROM usuario
            WHERE nome_usuario = %s
            """,
            (nome_usuario,),
        )

        usuario = cursor.fetchone()

        if (
            usuario is None
            or not check_password_hash(usuario["senha_hash"], senha)
        ):
            return jsonify({
                "erro": "Nome de usuário ou senha incorretos.",
            }), 401

        token = create_access_token(
            identity=str(usuario["id"]),
            additional_claims={
                "tipo": usuario["Tipo"],
            },
        )

        return jsonify({
            "mensagem": "Login realizado com sucesso!",
            "token": token,
            "usuario": {
                "id": usuario["id"],
                "nome": usuario["nome"],
                "nome_usuario": usuario["nome_usuario"],
                "email": usuario["email"],
                "tipo": usuario["Tipo"],
            },
        }), 200

    except Error:
        app.logger.exception("Erro ao realizar login")

        return jsonify({
            "erro": "Não foi possível realizar o login.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Consulta de cenários
# -----------------------------------------------------------------------------

@app.route("/cenarios", methods=["GET"])
def listar_cenarios():
    """
    Lista os estudos de caso ativos disponíveis no TECHFIX AI.

    Realiza uma consulta ao banco de dados para recuperar
    os cenários que estão habilitados para utilização.

    Método HTTP:
        GET

    Endpoint:
        /cenarios

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Consulta os cenários cujo campo ativo está habilitado.
        - Organiza os resultados pelo identificador do cenário.
        - Retorna os dados encontrados em formato JSON.
        - Encerra o cursor e a conexão com o banco de dados.

    Returns:
        Response: Lista de cenários contendo identificador,
            título, descrição, categoria, dificuldade e situação.

    Códigos HTTP:
        200: Consulta realizada com sucesso.
        500: Erro de conexão ou consulta ao banco de dados.
    """
    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                id,
                titulo,
                descricao,
                categoria,
                dificuldade,
                ativo
            FROM cenario
            WHERE ativo = TRUE
            ORDER BY id
            """
        )

        cenarios = cursor.fetchall()
        return jsonify(cenarios), 200

    except Exception:
        app.logger.exception("Erro ao consultar cenários")

        return jsonify({
            "erro": "Não foi possível consultar os cenários.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Cadastrar cenário
# -----------------------------------------------------------------------------

@app.route("/cenarios", methods=["POST"])
@professor_required
def cadastrar_cenario():
    """
    Cadastra um novo cenário criado pelo professor autenticado.

    O identificador do professor é obtido pelo token JWT
    e armazenado no campo criado_por.
    """

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON."
        }), 400

    titulo = dados.get("titulo")
    descricao = dados.get("descricao")
    categoria = dados.get("categoria")
    dificuldade = dados.get("dificuldade")

    # Validar os campos obrigatórios.
    if not all(
        isinstance(valor, str)
        for valor in [titulo, descricao, categoria, dificuldade]
    ):
        return jsonify({
            "erro": "Todos os campos são obrigatórios."
        }), 400

    # Remover espaços desnecessários.
    titulo = titulo.strip()
    descricao = descricao.strip()
    categoria = categoria.strip()
    dificuldade = dificuldade.strip().lower()

    if not titulo or not descricao or not categoria or not dificuldade:
        return jsonify({
            "erro": "Preencha todos os campos."
        }), 400

    # Validar os limites de caracteres.
    if len(titulo) > 150 or len(categoria) > 100:
        return jsonify({
            "erro": "O título ou a categoria ultrapassa o tamanho permitido."
        }), 400

    # Validar o nível de dificuldade.
    dificuldades_validas = ["facil", "medio", "dificil"]

    if dificuldade not in dificuldades_validas:
        return jsonify({
            "erro": "Informe uma dificuldade válida: facil, medio ou dificil."
        }), 400

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados."
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            INSERT INTO cenario (
                titulo,
                descricao,
                categoria,
                dificuldade,
                criado_por
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                titulo,
                descricao,
                categoria,
                dificuldade,
                usuario_id
            )
        )

        cenario_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "mensagem": "Cenário cadastrado com sucesso!",
            "cenario": {
                "id": cenario_id,
                "titulo": titulo,
                "descricao": descricao,
                "categoria": categoria,
                "dificuldade": dificuldade,
                "ativo": True,
                "criado_por": usuario_id
            }
        }), 201

    except Error:
        connection.rollback()

        app.logger.exception("Erro ao cadastrar cenário")

        return jsonify({
            "erro": "Não foi possível cadastrar o cenário."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Cadastrar ação de investigação
# -----------------------------------------------------------------------------

@app.route(
    "/cenarios/<int:cenario_id>/acoes",
    methods=["POST"]
)
@professor_required
def cadastrar_acao(cenario_id):
    """
    Cadastra uma investigação em um cenário pertencente
    ao professor autenticado.
    """

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON."
        }), 400

    descricao = dados.get("descricao")
    resultado = dados.get("resultado")
    relevante = dados.get("relevante")
    pontos = dados.get("pontos")

    # Validar os tipos dos campos.
    if (
        not isinstance(descricao, str)
        or not isinstance(resultado, str)
        or type(relevante) is not bool
        or type(pontos) is not int
    ):
        return jsonify({
            "erro": "Informe corretamente todos os campos da investigação."
        }), 400

    descricao = descricao.strip()
    resultado = resultado.strip()

    if not descricao or not resultado:
        return jsonify({
            "erro": "Preencha a descrição e o resultado da investigação."
        }), 400

    if len(descricao) > 255:
        return jsonify({
            "erro": "A descrição ultrapassa o tamanho permitido."
        }), 400

    if pontos < 0:
        return jsonify({
            "erro": "A pontuação não pode ser negativa."
        }), 400

    # Investigações irrelevantes não concedem pontos.
    if not relevante and pontos != 0:
        return jsonify({
            "erro": "Investigações irrelevantes devem possuir zero pontos."
        }), 400

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados."
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se o cenário pertence ao professor.
        cursor.execute(
            """
            SELECT id
            FROM cenario
            WHERE id = %s
              AND criado_por = %s
              AND ativo = TRUE
            """,
            (cenario_id, usuario_id)
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
            }), 404

        # Cadastrar a investigação.
        cursor.execute(
            """
            INSERT INTO acao (
                cenario_id,
                descricao,
                resultado,
                relevante,
                pontos
            )
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                cenario_id,
                descricao,
                resultado,
                relevante,
                pontos
            )
        )

        acao_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "mensagem": "Investigação cadastrada com sucesso!",
            "acao": {
                "id": acao_id,
                "cenario_id": cenario_id,
                "descricao": descricao,
                "resultado": resultado,
                "relevante": relevante,
                "pontos": pontos
            }
        }), 201

    except Error:
        connection.rollback()

        app.logger.exception("Erro ao cadastrar investigação")

        return jsonify({
            "erro": "Não foi possível cadastrar a investigação."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Cadastrar dica progressiva
# -----------------------------------------------------------------------------

@app.route(
    "/cenarios/<int:cenario_id>/dicas",
    methods=["POST"]
)
@professor_required
def cadastrar_dica(cenario_id):
    """
    Cadastra uma dica progressiva em um cenário pertencente
    ao professor autenticado.

    As dicas devem ser cadastradas em ordem crescente,
    começando pelo nível 1.
    """

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON."
        }), 400

    nivel = dados.get("nivel")
    texto = dados.get("texto")

    # Validar os tipos dos campos.
    if type(nivel) is not int or not isinstance(texto, str):
        return jsonify({
            "erro": "Informe corretamente o nível e o texto da dica."
        }), 400

    texto = texto.strip()

    if not texto:
        return jsonify({
            "erro": "Preencha o texto da dica."
        }), 400

    # O nível precisa estar dentro do limite do campo TINYINT UNSIGNED.
    if nivel < 1 or nivel > 255:
        return jsonify({
            "erro": "Informe um nível entre 1 e 255."
        }), 400

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados."
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se o cenário pertence ao professor
        # e identificar o próximo nível disponível.
        cursor.execute(
            """
            SELECT
                c.id,
                COALESCE(MAX(d.nivel), 0) + 1 AS proximo_nivel
            FROM cenario AS c
            LEFT JOIN dica AS d
                ON d.cenario_id = c.id
            WHERE c.id = %s
              AND c.criado_por = %s
              AND c.ativo = TRUE
            GROUP BY c.id
            """,
            (cenario_id, usuario_id)
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
            }), 404

        # Garantir que as dicas sejam cadastradas em sequência.
        proximo_nivel = int(cenario["proximo_nivel"])

        if nivel != proximo_nivel:
            return jsonify({
                "erro": f"A próxima dica deve possuir o nível {proximo_nivel}."
            }), 409

        # Cadastrar a dica.
        cursor.execute(
            """
            INSERT INTO dica (
                cenario_id,
                nivel,
                texto
            )
            VALUES (%s, %s, %s)
            """,
            (cenario_id, nivel, texto)
        )

        dica_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "mensagem": "Dica cadastrada com sucesso!",
            "dica": {
                "id": dica_id,
                "cenario_id": cenario_id,
                "nivel": nivel,
                "texto": texto
            }
        }), 201

    except IntegrityError:
        connection.rollback()

        return jsonify({
            "erro": "Já existe uma dica cadastrada com este nível."
        }), 409

    except Error:
        connection.rollback()

        app.logger.exception("Erro ao cadastrar dica")

        return jsonify({
            "erro": "Não foi possível cadastrar a dica."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()

# -----------------------------------------------------------------------------
# Cadastrar diagnóstico
# -----------------------------------------------------------------------------

@app.route(
    "/cenarios/<int:cenario_id>/diagnosticos",
    methods=["POST"]
)
@professor_required
def cadastrar_diagnostico(cenario_id):
    """
    Cadastra uma alternativa de diagnóstico em um cenário
    pertencente ao professor autenticado.

    Cada cenário pode possuir somente um diagnóstico correto.
    """

    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON."
        }), 400

    descricao = dados.get("descricao")
    correto = dados.get("correto")
    explicacao = dados.get("explicacao")

    # Validar os tipos dos campos.
    if (
        not isinstance(descricao, str)
        or type(correto) is not bool
        or not isinstance(explicacao, str)
    ):
        return jsonify({
            "erro": "Informe corretamente a descrição, o status e a explicação do diagnóstico."
        }), 400

    descricao = descricao.strip()
    explicacao = explicacao.strip()

    if not descricao or not explicacao:
        return jsonify({
            "erro": "Preencha a descrição e a explicação do diagnóstico."
        }), 400

    if len(descricao) > 255:
        return jsonify({
            "erro": "A descrição ultrapassa o tamanho permitido."
        }), 400

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados."
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se o cenário pertence ao professor
        # e consultar a quantidade de diagnósticos corretos.
        cursor.execute(
            """
            SELECT
                c.id,
                COUNT(
                    CASE WHEN d.correto = TRUE THEN 1 END
                ) AS diagnosticos_corretos
            FROM cenario AS c
            LEFT JOIN diagnostico AS d
                ON d.cenario_id = c.id
            WHERE c.id = %s
              AND c.criado_por = %s
              AND c.ativo = TRUE
            GROUP BY c.id
            """,
            (cenario_id, usuario_id)
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado ou você não tem permissão para modificá-lo."
            }), 404

        # Impedir mais de um diagnóstico correto.
        if correto and cenario["diagnosticos_corretos"] > 0:
            return jsonify({
                "erro": "Este cenário já possui um diagnóstico correto."
            }), 409

        # Cadastrar o diagnóstico.
        cursor.execute(
            """
            INSERT INTO diagnostico (
                cenario_id,
                descricao,
                correto,
                explicacao
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                cenario_id,
                descricao,
                correto,
                explicacao
            )
        )

        diagnostico_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "mensagem": "Diagnóstico cadastrado com sucesso!",
            "diagnostico": {
                "id": diagnostico_id,
                "cenario_id": cenario_id,
                "descricao": descricao,
                "correto": correto,
                "explicacao": explicacao
            }
        }), 201

    except Error:
        connection.rollback()

        app.logger.exception("Erro ao cadastrar diagnóstico")

        return jsonify({
            "erro": "Não foi possível cadastrar o diagnóstico."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Listar cenários do professor
# -----------------------------------------------------------------------------

@app.route("/professor/cenarios", methods=["GET"])
@professor_required
def listar_cenarios_professor():
    """
    Lista os cenários cadastrados pelo professor autenticado.

    Retorna também a quantidade de ações, dicas e diagnósticos
    cadastrados em cada cenário.
    """

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados."
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                c.id,
                c.titulo,
                c.descricao,
                c.categoria,
                c.dificuldade,
                c.ativo,
                c.criado_em,

                (
                    SELECT COUNT(*)
                    FROM acao AS a
                    WHERE a.cenario_id = c.id
                ) AS total_acoes,

                (
                    SELECT COUNT(*)
                    FROM dica AS d
                    WHERE d.cenario_id = c.id
                ) AS total_dicas,

                (
                    SELECT COUNT(*)
                    FROM diagnostico AS dg
                    WHERE dg.cenario_id = c.id
                ) AS total_diagnosticos

            FROM cenario AS c

            WHERE c.criado_por = %s

            ORDER BY c.criado_em DESC, c.id DESC
            """,
            (usuario_id,)
        )

        cenarios = cursor.fetchall()

        # Preparar os valores para o JSON.
        for cenario in cenarios:
            cenario["ativo"] = bool(cenario["ativo"])
            cenario["total_acoes"] = int(cenario["total_acoes"])
            cenario["total_dicas"] = int(cenario["total_dicas"])
            cenario["total_diagnosticos"] = int(
                cenario["total_diagnosticos"]
            )

        return jsonify({
            "cenarios": cenarios
        }), 200

    except Exception:
        app.logger.exception(
            "Erro ao consultar cenários do professor"
        )

        return jsonify({
            "erro": "Não foi possível consultar os cenários."
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
@app.route("/cenarios/<int:cenario_id>", methods=["GET"])
def consultar_cenario(cenario_id):
    """
    Consulta os detalhes de um estudo de caso específico.

    Recupera as informações do cenário, as opções de investigação,
    os níveis de dicas disponíveis e as alternativas de diagnóstico.

    Parâmetros da rota:
        cenario_id (int): Identificador do estudo de caso.

    Método HTTP:
        GET

    Endpoint:
        /cenarios/<cenario_id>

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Verifica se o cenário existe e está ativo.
        - Consulta os dados básicos do cenário.
        - Recupera as opções de investigação disponíveis.
        - Consulta os níveis das dicas cadastradas.
        - Recupera as alternativas de diagnóstico.
        - Retorna as informações em formato JSON.
        - Encerra o cursor e a conexão com o banco de dados.

    Observação:
        Os resultados das investigações, os textos das dicas,
        a indicação do diagnóstico correto e suas explicações
        não são disponibilizados nesta consulta.
        Essas informações são liberadas pelas rotas responsáveis
        pelas respectivas operações.

    Returns:
        Response: Objeto JSON contendo o cenário, as ações,
            as dicas disponíveis e os diagnósticos.

    Códigos HTTP:
        200: Consulta realizada com sucesso.
        404: Cenário não encontrado ou inativo.
        500: Erro de conexão ou consulta ao banco de dados.
    """
    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Consultar os dados básicos do cenário.
        cursor.execute(
            """
            SELECT id, titulo, descricao, categoria, dificuldade
            FROM cenario
            WHERE id = %s AND ativo = TRUE
            """,
            (cenario_id,),
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado.",
            }), 404

        # Enviar somente as opções de investigação.
        # Resultado, relevância e pontuação são liberados após a ação.
        cursor.execute(
            """
            SELECT id, descricao
            FROM acao
            WHERE cenario_id = %s
            ORDER BY id
            """,
            (cenario_id,),
        )

        acoes = cursor.fetchall()

        # Enviar somente os níveis das dicas disponíveis.
        # O texto é liberado progressivamente pelo endpoint protegido.
        cursor.execute(
            """
            SELECT id, nivel
            FROM dica
            WHERE cenario_id = %s
            ORDER BY nivel
            """,
            (cenario_id,),
        )

        dicas = cursor.fetchall()

        # Enviar somente as alternativas de diagnóstico.
        # Não revelar correto nem explicacao antes da resposta.
        cursor.execute(
            """
            SELECT id, descricao
            FROM diagnostico
            WHERE cenario_id = %s
            ORDER BY id
            """,
            (cenario_id,),
        )

        diagnosticos = cursor.fetchall()

        return jsonify({
            "cenario": cenario,
            "acoes": acoes,
            "dicas": dicas,
            "diagnosticos": diagnosticos,
        }), 200

    except Exception:
        app.logger.exception("Erro ao consultar cenário")

        return jsonify({
            "erro": "Não foi possível consultar o cenário.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Iniciar tentativa
# -----------------------------------------------------------------------------

@app.route("/tentativas", methods=["POST"])
@jwt_required()
def iniciar_tentativa():
    """
    Inicia uma nova tentativa de estudo de caso para o usuário autenticado.

    Recebe o identificador do cenário por meio de uma requisição
    HTTP POST em formato JSON.

    Dados esperados:
        cenario_id (int): Identificador do cenário que será realizado.

    Processamento:
        - Verifica se os dados recebidos estão em formato JSON.
        - Obtém o identificador do usuário pelo token JWT.
        - Valida o identificador do cenário.
        - Verifica a existência do usuário no banco de dados.
        - Verifica se o cenário existe e está ativo.
        - Cria um novo registro na tabela tentativa.
        - Confirma a transação no banco de dados.
        - Retorna os dados da tentativa criada.

    Autenticação:
        Requer um token JWT válido.

    Método HTTP:
        POST

    Endpoint:
        /tentativas

    Returns:
        Response: Resposta JSON contendo o identificador da tentativa,
            o usuário, o cenário e o estado inicial da atividade.

    Códigos HTTP:
        201: Tentativa iniciada com sucesso.
        400: Dados inválidos ou identificador do cenário incorreto.
        401: Token JWT ausente ou inválido.
        404: Usuário não encontrado ou cenário inexistente/inativo.
        500: Erro de conexão ou processamento no banco de dados.
    """
    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON.",
        }), 400

    usuario_id = int(get_jwt_identity())
    cenario_id = dados.get("cenario_id")

    if type(cenario_id) is not int or cenario_id <= 0:
        return jsonify({
            "erro": "Informe um cenario_id válido.",
        }), 400

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id FROM usuario WHERE id = %s",
            (usuario_id,),
        )

        if cursor.fetchone() is None:
            return jsonify({
                "erro": "Usuário não encontrado.",
            }), 404

        cursor.execute(
            """
            SELECT id, titulo
            FROM cenario
            WHERE id = %s AND ativo = TRUE
            """,
            (cenario_id,),
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado ou inativo.",
            }), 404

        cursor.execute(
            """
            INSERT INTO tentativa (usuario_id, cenario_id)
            VALUES (%s, %s)
            """,
            (usuario_id, cenario_id),
        )

        tentativa_id = cursor.lastrowid
        connection.commit()

        return jsonify({
            "mensagem": "Tentativa iniciada com sucesso.",
            "tentativa_id": tentativa_id,
            "usuario_id": usuario_id,
            "cenario": cenario["titulo"],
            "concluida": False,
        }), 201

    except Error:
        connection.rollback()
        app.logger.exception("Erro ao iniciar tentativa")

        return jsonify({
            "erro": "Não foi possível iniciar a tentativa.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()

# -----------------------------------------------------------------------------
# Consultar última tentativa de um cenário
# -----------------------------------------------------------------------------
@app.route(
    "/cenarios/<int:cenario_id>/tentativa",
    methods=["GET"],
)
@jwt_required()
def consultar_ultima_tentativa_cenario(cenario_id):
    """
    Consulta a tentativa mais recente do usuário em determinado cenário.

    Verifica se o usuário autenticado já iniciou uma atividade
    relacionada ao cenário informado.

    Prioriza tentativas que ainda estão em andamento.
    Caso não existam tentativas em andamento, recupera
    a tentativa concluída mais recente.

    Parâmetros:
        cenario_id (int): Identificador do cenário.

    Returns:
        Response: Identificador e estado da tentativa encontrada.
        Caso não exista tentativa, retorna null.

    Códigos HTTP:
        200: Consulta realizada com sucesso.
        401: Token JWT ausente ou inválido.
        404: Cenário não encontrado ou inativo.
        500: Erro de conexão ou consulta ao banco.
    """

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se o cenário existe e está ativo.
        cursor.execute(
            """
            SELECT id
            FROM cenario
            WHERE id = %s AND ativo = TRUE
            """,
            (cenario_id,),
        )

        if cursor.fetchone() is None:
            return jsonify({
                "erro": "Cenário não encontrado ou inativo.",
            }), 404

        # Consultar a tentativa mais recente do usuário,
        # priorizando aquelas que ainda estão em andamento.
        cursor.execute(
    """
    SELECT
        t.id,
        t.cenario_id,
        t.concluida
    FROM tentativa AS t
    WHERE t.usuario_id = %s
      AND t.cenario_id = %s
    ORDER BY t.id DESC
    LIMIT 1
    """,
    (int(get_jwt_identity()), cenario_id),
)

        tentativa = cursor.fetchone()

        if tentativa is not None:
            tentativa["concluida"] = bool(
                tentativa["concluida"]
            )

        return jsonify({
            "tentativa": tentativa,
        }), 200

    except Exception:
        app.logger.exception(
            "Erro ao consultar tentativa do cenário"
        )

        return jsonify({
            "erro": "Não foi possível consultar a tentativa.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Registrar ação de investigação
# -----------------------------------------------------------------------------

@app.route(
    "/tentativas/<int:tentativa_id>/acoes",
    methods=["POST"],
)
@jwt_required()
def registrar_acao(tentativa_id):
    """
    Registra uma ação de investigação realizada pelo usuário.

    Recebe o identificador da ação por meio de uma requisição
    HTTP POST em formato JSON e registra sua execução na tentativa.

    Parâmetros da rota:
        tentativa_id (int): Identificador da tentativa em andamento.

    Dados esperados:
        acao_id (int): Identificador da ação de investigação escolhida.

    Processamento:
        - Valida os dados recebidos.
        - Verifica se a conexão com o banco de dados foi estabelecida.
        - Consulta a tentativa informada.
        - Verifica se a tentativa pertence ao usuário autenticado.
        - Impede novas investigações em tentativas concluídas.
        - Verifica se a ação pertence ao cenário da tentativa.
        - Impede que a mesma ação seja registrada duas vezes.
        - Registra a ação realizada na tabela acao_tentativa.
        - Armazena a pontuação correspondente à ação.
        - Confirma a transação no banco de dados.
        - Retorna o resultado da investigação realizada.

    Autenticação:
        Requer um token JWT válido.

    Método HTTP:
        POST

    Endpoint:
        /tentativas/<tentativa_id>/acoes

    Returns:
        Response: Resposta JSON contendo os dados da ação,
            seu resultado, relevância e pontos obtidos.

    Códigos HTTP:
        201: Ação registrada com sucesso.
        400: Dados inválidos ou ação incompatível com o cenário.
        401: Token JWT ausente ou inválido.
        403: Tentativa pertence a outro usuário.
        404: Tentativa ou ação não encontrada.
        409: Ação já realizada ou tentativa concluída.
        500: Erro de conexão ou processamento no banco de dados.
    """
    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON.",
        }), 400

    acao_id = dados.get("acao_id")

    if type(acao_id) is not int or acao_id <= 0:
        return jsonify({
            "erro": "Informe um acao_id válido.",
        }), 400

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Verificar se a tentativa existe.
        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            """,
            (tentativa_id,),
        )

        tentativa = cursor.fetchone()

        if tentativa is None:
            return jsonify({
                "erro": "Tentativa não encontrada.",
            }), 404

        usuario_autenticado = int(get_jwt_identity())

        if tentativa["usuario_id"] != usuario_autenticado:
            return jsonify({
                "erro": "Você não tem permissão para acessar esta tentativa.",
            }), 403

        if tentativa["concluida"]:
            return jsonify({
                "erro": "Esta tentativa já foi concluída.",
            }), 409

        # Verificar se a ação pertence ao cenário da tentativa.
        cursor.execute(
            """
            SELECT id, cenario_id, descricao, resultado, relevante, pontos
            FROM acao
            WHERE id = %s
            """,
            (acao_id,),
        )

        acao = cursor.fetchone()

        if acao is None:
            return jsonify({
                "erro": "Ação não encontrada.",
            }), 404

        if acao["cenario_id"] != tentativa["cenario_id"]:
            return jsonify({
                "erro": "Esta ação não pertence ao cenário da tentativa.",
            }), 400

        # Impedir que a mesma ação seja pontuada novamente.
        cursor.execute(
            """
            SELECT id
            FROM acao_tentativa
            WHERE tentativa_id = %s
              AND acao_id = %s
            """,
            (tentativa_id, acao_id),
        )

        if cursor.fetchone() is not None:
            return jsonify({
                "erro": "Você já realizou esta investigação nesta tentativa.",
            }), 409

        cursor.execute(
            """
            INSERT INTO acao_tentativa (
                tentativa_id,
                acao_id,
                pontos_obtidos
            )
            VALUES (%s, %s, %s)
            """,
            (tentativa_id, acao_id, acao["pontos"]),
        )

        registro_id = cursor.lastrowid
        connection.commit()

        return jsonify({
            "mensagem": "Ação registrada com sucesso.",
            "registro_id": registro_id,
            "tentativa_id": tentativa_id,
            "acao_id": acao["id"],
            "acao": acao["descricao"],
            "resultado": acao["resultado"],
            "relevante": bool(acao["relevante"]),
            "pontos_obtidos": acao["pontos"],
        }), 201

    except IntegrityError:
        connection.rollback()
        return jsonify({
            "erro": "Você já realizou esta investigação nesta tentativa.",
        }), 409

    except Exception:
        connection.rollback()
        app.logger.exception("Erro ao registrar ação")

        return jsonify({
            "erro": "Não foi possível registrar a ação.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Solicitar dica progressiva
# -----------------------------------------------------------------------------

@app.route(
    "/tentativas/<int:tentativa_id>/dicas",
    methods=["POST"],
)
@jwt_required()
def solicitar_dica(tentativa_id):
    """
    Disponibiliza a próxima dica disponível para o usuário
    durante um estudo de caso.

    A função identifica o próximo nível de dica ainda não
    utilizado pelo aluno e registra sua solicitação no banco
    de dados.

    Parâmetros da rota:
        tentativa_id (int): Identificador da tentativa em andamento.

    Método HTTP:
        POST

    Endpoint:
        /tentativas/<tentativa_id>/dicas

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Consulta a tentativa informada.
        - Verifica se a tentativa pertence ao usuário autenticado.
        - Impede solicitações em tentativas já concluídas.
        - Identifica o próximo nível de dica disponível.
        - Recupera o texto da dica correspondente ao cenário.
        - Registra a dica utilizada na tabela dica_tentativa.
        - Atualiza a quantidade de dicas utilizadas na tentativa.
        - Confirma a transação no banco de dados.
        - Retorna o conteúdo da dica disponibilizada.

    Autenticação:
        Requer um token JWT válido.

    Returns:
        Response: Resposta JSON contendo o identificador da tentativa,
            o nível e o texto da dica disponibilizada.

    Códigos HTTP:
        200: Dica disponibilizada com sucesso.
        401: Token JWT ausente ou inválido.
        403: Tentativa pertence a outro usuário.
        404: Tentativa não encontrada ou não existem mais dicas.
        409: Tentativa já concluída.
        500: Erro de conexão ou processamento no banco de dados.
    """
    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            """,
            (tentativa_id,),
        )

        tentativa = cursor.fetchone()

        if tentativa is None:
            return jsonify({
                "erro": "Tentativa não encontrada.",
            }), 404

        usuario_autenticado = int(get_jwt_identity())

        if tentativa["usuario_id"] != usuario_autenticado:
            return jsonify({
                "erro": "Você não tem permissão para acessar esta tentativa.",
            }), 403

        if tentativa["concluida"]:
            return jsonify({
                "erro": "Esta tentativa já foi concluída.",
            }), 409

        # Descobrir o próximo nível ainda não utilizado.
        cursor.execute(
            """
            SELECT COALESCE(MAX(d.nivel), 0) + 1 AS proximo_nivel
            FROM dica_tentativa AS dt
            INNER JOIN dica AS d
                ON d.id = dt.dica_id
            WHERE dt.tentativa_id = %s
            """,
            (tentativa_id,),
        )

        proximo_nivel = cursor.fetchone()["proximo_nivel"]

        cursor.execute(
            """
            SELECT id, nivel, texto
            FROM dica
            WHERE cenario_id = %s
              AND nivel = %s
            """,
            (tentativa["cenario_id"], proximo_nivel),
        )

        dica = cursor.fetchone()

        if dica is None:
            return jsonify({
                "erro": "Não há mais dicas disponíveis para este cenário.",
            }), 404

        cursor.execute(
            """
            INSERT INTO dica_tentativa (tentativa_id, dica_id)
            VALUES (%s, %s)
            """,
            (tentativa_id, dica["id"]),
        )

        # Atualizar a quantidade de dicas utilizadas.
        cursor.execute(
            """
            UPDATE tentativa
            SET dicas_usadas = (
                SELECT COUNT(*)
                FROM dica_tentativa
                WHERE tentativa_id = %s
            )
            WHERE id = %s
            """,
            (tentativa_id, tentativa_id),
        )

        connection.commit()

        return jsonify({
            "mensagem": "Dica disponibilizada com sucesso.",
            "tentativa_id": tentativa_id,
            "nivel": dica["nivel"],
            "texto": dica["texto"],
        }), 200

    except Exception:
        connection.rollback()
        app.logger.exception("Erro ao solicitar dica")

        return jsonify({
            "erro": "Não foi possível solicitar a dica.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Avaliar diagnóstico
# -----------------------------------------------------------------------------

@app.route(
    "/tentativas/<int:tentativa_id>/finalizar",
    methods=["POST"],
)
@jwt_required()
def finalizar_tentativa(tentativa_id):
    """
    Avalia o diagnóstico escolhido pelo usuário e atualiza
    o resultado da tentativa no banco de dados.

    Recebe o identificador do diagnóstico por meio de uma
    requisição HTTP POST em formato JSON.

    Parâmetros da rota:
        tentativa_id (int): Identificador da tentativa em andamento.

    Dados esperados:
        diagnostico_id (int): Identificador do diagnóstico escolhido.

    Processamento:
        - Valida os dados recebidos.
        - Obtém o identificador do usuário autenticado pelo JWT.
        - Consulta a tentativa informada.
        - Verifica se a tentativa pertence ao usuário autenticado.
        - Impede avaliações em tentativas já concluídas.
        - Verifica se o diagnóstico pertence ao cenário da tentativa.
        - Impede que uma alternativa seja respondida mais de uma vez.
        - Registra a resposta na tabela resposta_diagnostico.
        - Aplica uma penalidade de 2 pontos para diagnósticos incorretos.
        - Calcula a pontuação considerando as investigações e penalidades.
        - Impede que a pontuação final seja inferior a zero.
        - Conclui a tentativa somente quando o diagnóstico está correto.
        - Mantém a tentativa aberta quando o diagnóstico está incorreto.
        - Confirma as alterações no banco de dados.

    Autenticação:
        Requer um token JWT válido.

    Método HTTP:
        POST

    Endpoint:
        /tentativas/<tentativa_id>/finalizar

    Returns:
        Response: Resposta JSON contendo o resultado da avaliação,
            o diagnóstico escolhido, sua explicação, a penalidade
            aplicada, a pontuação atualizada e o estado da tentativa.

    Códigos HTTP:
        200: Diagnóstico avaliado com sucesso, correto ou incorreto.
        400: Dados inválidos ou diagnóstico incompatível com o cenário.
        401: Token JWT ausente ou inválido.
        403: Tentativa pertence a outro usuário.
        404: Tentativa não encontrada.
        409: Tentativa já concluída ou alternativa já respondida.
        500: Erro de conexão ou processamento no banco de dados.
    """
    dados = request.get_json(silent=True)

    if not isinstance(dados, dict):
        return jsonify({
            "erro": "Envie os dados em formato JSON.",
        }), 400

    diagnostico_id = dados.get("diagnostico_id")

    if type(diagnostico_id) is not int or diagnostico_id <= 0:
        return jsonify({
            "erro": "Informe um diagnostico_id válido.",
        }), 400

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Buscar a tentativa.
        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            """,
            (tentativa_id,),
        )

        tentativa = cursor.fetchone()

        if tentativa is None:
            return jsonify({
                "erro": "Tentativa não encontrada.",
            }), 404

        usuario_autenticado = int(get_jwt_identity())

        if tentativa["usuario_id"] != usuario_autenticado:
            return jsonify({
                "erro": "Você não tem permissão para acessar esta tentativa.",
            }), 403

        if tentativa["concluida"]:
            return jsonify({
                "erro": "Esta tentativa já foi concluída.",
            }), 409

        # Verificar se o diagnóstico pertence ao cenário.
        cursor.execute(
            """
            SELECT id, descricao, correto, explicacao
            FROM diagnostico
            WHERE id = %s
              AND cenario_id = %s
            """,
            (diagnostico_id, tentativa["cenario_id"]),
        )

        diagnostico = cursor.fetchone()

        if diagnostico is None:
            return jsonify({
                "erro": "Diagnóstico inválido para este cenário.",
            }), 400

        # Impedir que a mesma alternativa seja respondida novamente.
        cursor.execute(
            """
            SELECT id
            FROM resposta_diagnostico
            WHERE tentativa_id = %s
              AND diagnostico_id = %s
            """,
            (tentativa_id, diagnostico_id),
        )

        if cursor.fetchone() is not None:
            return jsonify({
                "erro": "Você já respondeu esta alternativa. Escolha outra.",
            }), 409

        acertou = bool(diagnostico["correto"])
        penalidade = 0.00 if acertou else 2.00

        # Registrar a resposta.
        cursor.execute(
            """
            INSERT INTO resposta_diagnostico (
                tentativa_id,
                diagnostico_id,
                correto,
                penalidade
            )
            VALUES (%s, %s, %s, %s)
            """,
            (tentativa_id, diagnostico_id, acertou, penalidade),
        )

        # Somar os pontos das investigações.
        cursor.execute(
            """
            SELECT COALESCE(SUM(pontos_obtidos), 0) AS total
            FROM acao_tentativa
            WHERE tentativa_id = %s
            """,
            (tentativa_id,),
        )

        pontos_acoes = cursor.fetchone()["total"] or 0

        # Somar as penalidades acumuladas.
        cursor.execute(
            """
            SELECT COALESCE(SUM(penalidade), 0) AS total
            FROM resposta_diagnostico
            WHERE tentativa_id = %s
            """,
            (tentativa_id,),
        )

        total_penalidades = cursor.fetchone()["total"] or 0

        pontuacao = max(
            round(float(pontos_acoes) - float(total_penalidades), 2),
            0.0,
        )

        if acertou:
            # Encerrar a tentativa somente com a resposta correta.
            cursor.execute(
                """
                UPDATE tentativa
                SET diagnostico_id = %s,
                    fim = CURRENT_TIMESTAMP,
                    pontuacao = %s,
                    concluida = TRUE
                WHERE id = %s
                """,
                (diagnostico_id, pontuacao, tentativa_id),
            )

            mensagem = "Parabéns! Você identificou corretamente o problema."

        else:
            # Manter a tentativa aberta para uma nova resposta.
            cursor.execute(
                """
                UPDATE tentativa
                SET pontuacao = %s
                WHERE id = %s
                """,
                (pontuacao, tentativa_id),
            )

            mensagem = (
                "Essa alternativa não corresponde às evidências. "
                "Tente novamente!"
            )

        connection.commit()

        return jsonify({
            "mensagem": mensagem,
            "tentativa_id": tentativa_id,
            "diagnostico_id": diagnostico_id,
            "diagnostico": diagnostico["descricao"],
            "diagnostico_correto": acertou,
            "explicacao": diagnostico["explicacao"],
            "penalidade": float(penalidade),
            "pontuacao": pontuacao,
            "tentativa_concluida": acertou,
        }), 200

    except IntegrityError:
        connection.rollback()

        return jsonify({
            "erro": "Esta alternativa já foi respondida nesta tentativa.",
        }), 409

    except Exception:
        connection.rollback()
        app.logger.exception("Erro ao avaliar diagnóstico")

        return jsonify({
            "erro": "Não foi possível avaliar o diagnóstico.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Consultar e restaurar tentativa
# -----------------------------------------------------------------------------

@app.route("/tentativas/<int:tentativa_id>", methods=["GET"])
@jwt_required()
def consultar_tentativa(tentativa_id):
    """
    Consulta e recupera os dados de uma tentativa realizada
    pelo usuário autenticado.

    A função permite restaurar o estado de uma atividade,
    recuperando as informações do cenário, as investigações,
    as dicas utilizadas e o histórico de respostas.

    Parâmetros da rota:
        tentativa_id (int): Identificador da tentativa consultada.

    Método HTTP:
        GET

    Endpoint:
        /tentativas/<tentativa_id>

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Obtém o identificador do usuário pelo token JWT.
        - Consulta os dados principais da tentativa.
        - Verifica se a tentativa pertence ao usuário autenticado.
        - Recupera as ações de investigação realizadas.
        - Recupera as dicas utilizadas durante a atividade.
        - Recupera o histórico das respostas de diagnóstico.
        - Organiza os dados para retorno em formato JSON.
        - Converte valores numéricos e booleanos quando necessário.
        - Encerra o cursor e a conexão com o banco de dados.

    Autenticação:
        Requer um token JWT válido.

    Returns:
        Response: Objeto JSON contendo:
            tentativa: Dados gerais da atividade e pontuação.
            acoes_realizadas: Histórico das investigações.
            dicas_utilizadas: Dicas solicitadas pelo usuário.
            respostas_diagnostico: Histórico das respostas,
                explicações e penalidades.

    Códigos HTTP:
        200: Dados da tentativa recuperados com sucesso.
        401: Token JWT ausente ou inválido.
        404: Tentativa não encontrada ou não pertence ao usuário.
        500: Erro de conexão ou processamento no banco de dados.
    """
    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Buscar os dados principais da tentativa.
        cursor.execute(
            """
            SELECT
                t.id,
                t.cenario_id,
                u.nome_usuario,
                c.titulo AS cenario,
                d.descricao AS diagnostico,
                d.correto AS diagnostico_correto,
                d.explicacao AS explicacao_diagnostico,
                t.inicio,
                t.fim,
                t.pontuacao,
                t.dicas_usadas,
                t.concluida
            FROM tentativa AS t
            INNER JOIN usuario AS u
                ON u.id = t.usuario_id
            INNER JOIN cenario AS c
                ON c.id = t.cenario_id
            LEFT JOIN diagnostico AS d
                ON d.id = t.diagnostico_id
            WHERE t.id = %s
              AND t.usuario_id = %s
            """,
            (tentativa_id, int(get_jwt_identity())),
        )

        tentativa = cursor.fetchone()

        if tentativa is None:
            return jsonify({
                "erro": "Tentativa não encontrada.",
            }), 404

        # Buscar as ações realizadas.
        cursor.execute(
            """
            SELECT
                a.id AS acao_id,
                a.descricao,
                a.relevante,
                at.pontos_obtidos,
                at.realizada_em
            FROM acao_tentativa AS at
            INNER JOIN acao AS a
                ON a.id = at.acao_id
            WHERE at.tentativa_id = %s
            ORDER BY at.realizada_em, at.id
            """,
            (tentativa_id,),
        )

        acoes = cursor.fetchall()

        # Buscar as dicas utilizadas.
        cursor.execute(
            """
            SELECT
                d.nivel,
                d.texto,
                dt.solicitada_em
            FROM dica_tentativa AS dt
            INNER JOIN dica AS d
                ON d.id = dt.dica_id
            WHERE dt.tentativa_id = %s
            ORDER BY d.nivel
            """,
            (tentativa_id,),
        )

        dicas = cursor.fetchall()

        # Buscar o histórico das respostas de diagnóstico.
        cursor.execute(
            """
            SELECT
                rd.diagnostico_id,
                d.descricao AS diagnostico,
                d.explicacao,
                rd.correto,
                rd.penalidade,
                rd.respondida_em
            FROM resposta_diagnostico AS rd
            INNER JOIN diagnostico AS d
                ON d.id = rd.diagnostico_id
            WHERE rd.tentativa_id = %s
            ORDER BY rd.respondida_em, rd.id
            """,
            (tentativa_id,),
        )

        respostas_diagnostico = cursor.fetchall()

        # Preparar os valores para o JSON.
        tentativa["pontuacao"] = float(tentativa["pontuacao"])
        tentativa["concluida"] = bool(tentativa["concluida"])

        if tentativa["diagnostico_correto"] is not None:
            tentativa["diagnostico_correto"] = bool(
                tentativa["diagnostico_correto"]
            )

        for acao in acoes:
            acao["relevante"] = bool(acao["relevante"])

        for resposta in respostas_diagnostico:
            resposta["correto"] = bool(resposta["correto"])
            resposta["penalidade"] = float(resposta["penalidade"])

        return jsonify({
            "tentativa": tentativa,
            "acoes_realizadas": acoes,
            "dicas_utilizadas": dicas,
            "respostas_diagnostico": respostas_diagnostico,
        }), 200

    except Exception:
        connection.rollback()
        app.logger.exception("Erro ao consultar tentativa")

        return jsonify({
            "erro": "Não foi possível consultar a tentativa.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


# -----------------------------------------------------------------------------
# Consultar desempenho geral do usuário
# -----------------------------------------------------------------------------

@app.route("/desempenho", methods=["GET"])
@jwt_required()
def consultar_desempenho_usuario():
    """
    Consulta o desempenho geral do usuário autenticado.

    Recupera a pontuação geral, o progresso dos cenários
    e o histórico detalhado das tentativas realizadas.

    A pontuação geral considera a melhor pontuação
    obtida em cada cenário concluído.

    Autenticação:
        Requer um token JWT válido.

    Returns:
        Response: Dados do desempenho geral, resultados por
            cenário e histórico das tentativas.

    Códigos HTTP:
        200: Consulta realizada com sucesso.
        401: Token JWT ausente ou inválido.
        500: Erro de conexão ou consulta ao banco.
    """

    usuario_id = int(get_jwt_identity())

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # -------------------------------------------------------------
        # Consultar a pontuação e o progresso de cada cenário.
        # -------------------------------------------------------------

        cursor.execute(
            """
            SELECT
                c.id AS cenario_id,
                c.titulo AS cenario,

                COUNT(t.id) AS total_tentativas,

                COALESCE(
                    SUM(
                        CASE
                            WHEN t.concluida = TRUE THEN 1
                            ELSE 0
                        END
                    ),
                    0
                ) AS tentativas_concluidas,

                MAX(
                    CASE
                        WHEN t.concluida = TRUE
                        THEN t.pontuacao
                        ELSE NULL
                    END
                ) AS melhor_pontuacao

            FROM cenario AS c

            LEFT JOIN tentativa AS t
                ON t.cenario_id = c.id
                AND t.usuario_id = %s

            WHERE c.ativo = TRUE

            GROUP BY c.id, c.titulo

            ORDER BY c.id
            """,
            (usuario_id,),
        )

        resultados = cursor.fetchall()

        cenarios = []

        for resultado in resultados:
            melhor_pontuacao = resultado["melhor_pontuacao"]

            concluido = melhor_pontuacao is not None

            cenarios.append({
                "cenario_id": resultado["cenario_id"],
                "cenario": resultado["cenario"],
                "total_tentativas": int(
                    resultado["total_tentativas"]
                ),
                "tentativas_concluidas": int(
                    resultado["tentativas_concluidas"]
                ),
                "concluido": concluido,
                "melhor_pontuacao": (
                    float(melhor_pontuacao)
                    if concluido
                    else 0.0
                ),
            })

        # -------------------------------------------------------------
        # Calcular a pontuação e o progresso geral.
        # -------------------------------------------------------------

        pontuacao_geral = sum(
            cenario["melhor_pontuacao"]
            for cenario in cenarios
        )

        total_cenarios = len(cenarios)

        cenarios_concluidos = sum(
            1 for cenario in cenarios
            if cenario["concluido"]
        )

        total_tentativas = sum(
            cenario["total_tentativas"]
            for cenario in cenarios
        )

        total_tentativas_concluidas = sum(
            cenario["tentativas_concluidas"]
            for cenario in cenarios
        )

        # -------------------------------------------------------------
        # Consultar o histórico detalhado das tentativas.
        # -------------------------------------------------------------

        cursor.execute(
            """
            SELECT
                t.id AS tentativa_id,
                t.cenario_id,
                c.titulo AS cenario,
                t.inicio,
                t.fim,
                t.pontuacao,
                t.dicas_usadas,
                t.concluida,
                d.descricao AS diagnostico_final,

                (
                    SELECT COUNT(*)
                    FROM acao_tentativa AS at
                    WHERE at.tentativa_id = t.id
                ) AS total_investigacoes,

                (
                    SELECT COALESCE(SUM(rd.penalidade), 0)
                    FROM resposta_diagnostico AS rd
                    WHERE rd.tentativa_id = t.id
                ) AS total_penalidades

            FROM tentativa AS t

            INNER JOIN cenario AS c
                ON c.id = t.cenario_id

            LEFT JOIN diagnostico AS d
                ON d.id = t.diagnostico_id

            WHERE t.usuario_id = %s

            ORDER BY t.inicio DESC, t.id DESC
            """,
            (usuario_id,),
        )

        historico_tentativas = cursor.fetchall()

        # -------------------------------------------------------------
        # Consultar todas as respostas de diagnóstico do usuário.
        # -------------------------------------------------------------

        cursor.execute(
            """
            SELECT
                rd.tentativa_id,
                rd.diagnostico_id,
                d.descricao AS diagnostico,
                rd.correto,
                rd.penalidade,
                rd.respondida_em

            FROM resposta_diagnostico AS rd

            INNER JOIN tentativa AS t
                ON t.id = rd.tentativa_id

            INNER JOIN diagnostico AS d
                ON d.id = rd.diagnostico_id

            WHERE t.usuario_id = %s

            ORDER BY rd.respondida_em, rd.id
            """,
            (usuario_id,),
        )

        respostas = cursor.fetchall()

        # Organizar as respostas por tentativa.
        respostas_por_tentativa = {}

        for resposta in respostas:
            tentativa_id = int(resposta.pop("tentativa_id"))

            resposta["correto"] = bool(resposta["correto"])
            resposta["penalidade"] = float(
                resposta["penalidade"]
            )

            respostas_por_tentativa.setdefault(
                tentativa_id,
                []
            ).append(resposta)

        # -------------------------------------------------------------
        # Preparar os dados do histórico para o JSON.
        # -------------------------------------------------------------

        for tentativa in historico_tentativas:
            tentativa_id = int(tentativa["tentativa_id"])

            respostas_tentativa = (
                respostas_por_tentativa.get(tentativa_id, [])
            )

            tentativa["tentativa_id"] = tentativa_id
            tentativa["concluida"] = bool(
                tentativa["concluida"]
            )

            tentativa["pontuacao"] = float(
                tentativa["pontuacao"] or 0
            )

            tentativa["dicas_usadas"] = int(
                tentativa["dicas_usadas"] or 0
            )

            tentativa["total_investigacoes"] = int(
                tentativa["total_investigacoes"]
            )

            tentativa["total_penalidades"] = float(
                tentativa["total_penalidades"]
            )

            tentativa["respostas_diagnostico"] = (
                respostas_tentativa
            )

            tentativa["total_diagnosticos_respondidos"] = (
                len(respostas_tentativa)
            )

            tentativa["total_diagnosticos_incorretos"] = sum(
                1 for resposta in respostas_tentativa
                if not resposta["correto"]
            )

        # -------------------------------------------------------------
        # Retornar o desempenho geral e o histórico.
        # -------------------------------------------------------------

        return jsonify({
            "pontuacao_geral": round(pontuacao_geral, 2),
            "total_cenarios": total_cenarios,
            "cenarios_concluidos": cenarios_concluidos,
            "cenarios_pendentes": (
                total_cenarios - cenarios_concluidos
            ),
            "total_tentativas": total_tentativas,
            "total_tentativas_concluidas": (
                total_tentativas_concluidas
            ),
            "cenarios": cenarios,
            "historico_tentativas": historico_tentativas,
        }), 200

    except Exception:
        app.logger.exception(
            "Erro ao consultar desempenho do usuário"
        )

        return jsonify({
            "erro": "Não foi possível consultar o desempenho.",
        }), 500

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
# -----------------------------------------------------------------------------
# Inicialização local
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    modo_debug = os.getenv("FLASK_DEBUG", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5000")),
        debug=modo_debug,
    )
