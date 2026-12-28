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
import threading
import time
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
    verify_jwt_in_request,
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
# Proteção do login contra enumeração e força bruta
# -----------------------------------------------------------------------------

# Hash fictício (pré-computado, mesmo algoritmo/custo dos hashes reais
# gerados pelo Werkzeug). Quando o nome de usuário não existe, o login
# verifica a senha contra este hash mesmo assim, para o tempo de
# resposta ser parecido com o de uma senha errada de usuário real e
# não entregar, pelo relógio, se o usuário existe.
HASH_FICTICIO_LOGIN = (
    "scrypt:32768:8:1$OdGSmC2Tl9HevCAd$"
    "10a1db6647622ce4c1ac64558f87d42035ccad77d484bdee713a4eb9b0f570c0049"
    "ebfa568d629a01299c85851767cfdf96907ce6f06a32161c665cfaae22ece"
)

# Rate-limit simples do login: no máximo 10 falhas em 5 minutos por
# combinação de IP + nome de usuário; depois disso, 429 até as falhas
# saírem da janela. Um login com sucesso limpa o contador.
#
# É um contador em memória, por processo: reinicia junto com o
# servidor e não é compartilhado entre processos/workers. Para o
# porte atual (um processo só) isso basta; se um dia houver vários
# workers, o contador precisa ir para um armazenamento compartilhado.
LIMITE_FALHAS_LOGIN = 10
JANELA_FALHAS_LOGIN_SEGUNDOS = 5 * 60

_falhas_login = {}
_falhas_login_lock = threading.Lock()


def _chave_falhas_login(nome_usuario):
    """Chave do rate-limit: IP de origem + nome de usuário."""
    ip = request.remote_addr or "sem-ip"
    return (ip, nome_usuario.strip().lower())


def _login_bloqueado(chave):
    """Diz se a chave já estourou o limite de falhas na janela."""
    agora = time.monotonic()

    with _falhas_login_lock:
        falhas = [
            instante
            for instante in _falhas_login.get(chave, [])
            if agora - instante < JANELA_FALHAS_LOGIN_SEGUNDOS
        ]

        if falhas:
            _falhas_login[chave] = falhas
        else:
            _falhas_login.pop(chave, None)

        return len(falhas) >= LIMITE_FALHAS_LOGIN


def _registrar_falha_login(chave):
    """Registra uma falha de login para a chave."""
    agora = time.monotonic()

    with _falhas_login_lock:
        falhas = [
            instante
            for instante in _falhas_login.get(chave, [])
            if agora - instante < JANELA_FALHAS_LOGIN_SEGUNDOS
        ]
        falhas.append(agora)
        _falhas_login[chave] = falhas


def _limpar_falhas_login(chave):
    """Limpa o contador de falhas após um login com sucesso."""
    with _falhas_login_lock:
        _falhas_login.pop(chave, None)


# -----------------------------------------------------------------------------
# Controle de acesso para professores
# -----------------------------------------------------------------------------

def professor_required(func):
    """
    Restringe o acesso à rota para usuários com perfil de professor.

    Primeiro verifica se existe um token JWT válido e se a claim
    "tipo" do token é "professor" (sem consultar o banco: aluno
    continua barrado de imediato). Depois confirma no banco se o
    usuário ainda existe e se o tipo ATUAL dele continua sendo
    professor — a claim do token fica congelada por até 2 horas,
    então um professor rebaixado ou excluído não pode continuar
    com acesso só porque o token antigo dizia "professor".

    Códigos HTTP:
        401: Usuário do token não existe mais no banco.
        403: Token de aluno ou usuário rebaixado para aluno.
        500: Erro de conexão ou consulta ao banco de dados.
    """

    @wraps(func)
    @jwt_required()
    def verificar_permissao(*args, **kwargs):

        dados_token = get_jwt()

        if dados_token.get("tipo") != "professor":
            return jsonify({
                "erro": "Acesso permitido apenas para professores."
            }), 403

        try:
            usuario_id = int(get_jwt_identity())
        except (TypeError, ValueError):
            return jsonify({
                "erro": "Acesso permitido apenas para professores."
            }), 403

        connection = get_connection()

        if connection is None:
            return jsonify({
                "erro": "Não foi possível conectar ao banco de dados."
            }), 500

        cursor = None

        try:
            cursor = connection.cursor(dictionary=True)

            # Conferir existência e tipo atual do usuário no banco.
            cursor.execute(
                "SELECT Tipo AS tipo FROM usuario WHERE id = %s",
                (usuario_id,),
            )

            usuario = cursor.fetchone()

        except Error:
            app.logger.exception(
                "Erro ao verificar permissão de professor"
            )

            return jsonify({
                "erro": "Não foi possível verificar a permissão."
            }), 500

        finally:
            if cursor is not None:
                cursor.close()

            connection.close()

        # Usuário excluído: o token não representa mais ninguém.
        if usuario is None:
            return jsonify({
                "erro": "Usuário não encontrado."
            }), 401

        # Usuário rebaixado: o tipo atual no banco manda.
        if usuario.get("tipo") != "professor":
            return jsonify({
                "erro": "Acesso permitido apenas para professores."
            }), 403

        return func(*args, **kwargs)

    return verificar_permissao


def professor_autenticado_id():
    """
    Retorna o id do professor autenticado, se houver token válido.

    Usado nas rotas públicas de cenários: sem token, com token de
    aluno ou com token inválido/expirado, retorna None e a rota
    segue como pública (sem quebrar quem consulta sem login).
    """

    try:
        verify_jwt_in_request(optional=True)
    except Exception:
        return None

    usuario_id = get_jwt_identity()

    if usuario_id is None or get_jwt().get("tipo") != "professor":
        return None

    return int(usuario_id)


def _erro_posse_cenario(cenario, usuario_id):
    """
    Confere se o professor pode editar o conteúdo do cenário.

    Retorna None quando pode editar, ou a resposta de erro pronta:
        - cenário inexistente: 404;
        - cenário de OUTRO professor: 403;
        - cenário do próprio professor ou cenário do seed
          (criado_por NULL, vindo do TechFixAI.sql): pode editar.

    Os cenários do seed nascem sem dono; sem esta abertura, nenhum
    professor conseguiria adicionar ação, dica ou diagnóstico neles.
    """

    if cenario is None:
        return jsonify({
            "erro": "Cenário não encontrado."
        }), 404

    criado_por = cenario.get("criado_por")

    if criado_por is not None and criado_por != usuario_id:
        return jsonify({
            "erro": "Você não tem permissão para modificar este cenário."
        }), 403

    return None


def _adotar_cenario_seed(cursor, cenario, usuario_id):
    """
    Adoção do cenário do seed na primeira edição.

    Se o cenário ainda não tem dono (criado_por NULL, cenário do
    seed), grava o professor que está editando como criado_por, na
    mesma transação da edição. A partir daí o cenário é dele: outro
    professor passa a receber 403 ao tentar editar. O WHERE com
    criado_por IS NULL e o SELECT ... FOR UPDATE feito antes pelas
    rotas evitam que dois professores adotem o mesmo cenário ao
    mesmo tempo.
    """

    if cenario.get("criado_por") is None:
        cursor.execute(
            """
            UPDATE cenario
            SET criado_por = %s
            WHERE id = %s
              AND criado_por IS NULL
            """,
            (usuario_id, cenario["id"]),
        )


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
        - Verifica se o nome de usuário ou o e-mail já estão cadastrados
          (o e-mail é comparado sem diferenciar maiúsculas/minúsculas).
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
        409: Nome de usuário ou e-mail já cadastrado.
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

        # Verificar se o nome de usuário ou o e-mail já existe.
        # O e-mail é comparado em minúsculas dos dois lados, então
        # "Aluno@Exemplo.com" e "aluno@exemplo.com" são o mesmo e-mail
        # (a coluna também tem UNIQUE com collation case-insensitive).
        cursor.execute(
            """
            SELECT id, nome_usuario, email
            FROM usuario
            WHERE nome_usuario = %s
               OR LOWER(email) = LOWER(%s)
            """,
            (nome_usuario, email),
        )

        usuario_existente = cursor.fetchone()

        if usuario_existente is not None:
            nome_existente = (
                usuario_existente.get("nome_usuario") or ""
            ).lower()

            if nome_existente == nome_usuario.lower():
                return jsonify({
                    "erro": "Este nome de usuário já está cadastrado.",
                }), 409

            return jsonify({
                "erro": "Este e-mail já está cadastrado.",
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
            # Corrida entre a consulta e o INSERT: a UNIQUE que
            # estourou pode ser a do nome de usuário ou a do e-mail.
            if "email" in str(erro).lower():
                return jsonify({
                    "erro": "Este e-mail já está cadastrado.",
                }), 409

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
        429: Muitas falhas recentes para este IP + nome de usuário
            (10 falhas em 5 minutos; ver rate-limit em memória).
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

    # Rate-limit por IP + nome de usuário: quem já falhou 10 vezes
    # nos últimos 5 minutos espera a janela passar, mesmo que agora
    # acerte a senha.
    chave_login = _chave_falhas_login(nome_usuario)

    if _login_bloqueado(chave_login):
        return jsonify({
            "erro": (
                "Muitas tentativas de login. Aguarde alguns minutos "
                "e tente novamente."
            ),
        }), 429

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

        if usuario is None:
            # Verificar um hash fictício para gastar o mesmo tempo
            # de uma senha errada e não revelar, pelo tempo de
            # resposta, que o usuário não existe.
            check_password_hash(HASH_FICTICIO_LOGIN, senha)
            senha_correta = False
        else:
            senha_correta = check_password_hash(
                usuario["senha_hash"], senha
            )

        if not senha_correta:
            _registrar_falha_login(chave_login)

            return jsonify({
                "erro": "Nome de usuário ou senha incorretos.",
            }), 401

        # Login com sucesso limpa o contador de falhas.
        _limpar_falhas_login(chave_login)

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

    A rota continua pública: visitante e aluno veem somente
    cenários ativos. Se quem consulta é um professor autenticado,
    ele vê também os próprios rascunhos (cenários inativos criados
    por ele); rascunhos de outros professores continuam ocultos.

    Método HTTP:
        GET

    Endpoint:
        /cenarios

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Consulta os cenários cujo campo ativo está habilitado
          (e, para professor autenticado, os próprios rascunhos).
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
    # Identificar professor autenticado, se houver token válido.
    # Sem token (ou com token de aluno), a consulta é a pública.
    professor_id = professor_autenticado_id()

    connection = get_connection()

    if connection is None:
        return jsonify({
            "erro": "Não foi possível conectar ao banco de dados.",
        }), 500

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        if professor_id is not None:
            # Professor vê os ativos e também os próprios rascunhos.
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
                   OR criado_por = %s
                ORDER BY id
                """,
                (professor_id,),
            )
        else:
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

    O cenário nasce como rascunho (ativo = FALSE): ele só fica
    visível para os alunos depois de ativado pela rota
    PATCH /cenarios/<cenario_id>/ativar, quando já tiver o
    conteúdo mínimo (ações, dica e diagnósticos).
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

    # Validar os limites de caracteres. Título e categoria seguem o
    # VARCHAR do schema (150/100); a descrição é TEXT no banco, então
    # o teto de 2000 caracteres é só da API, para não aceitar texto
    # gigante colado no formulário.
    if len(titulo) > 150 or len(descricao) > 2000 or len(categoria) > 100:
        return jsonify({
            "erro": (
                "O título, a descrição ou a categoria ultrapassa "
                "o tamanho permitido."
            )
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
                ativo,
                criado_por
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                titulo,
                descricao,
                categoria,
                dificuldade,
                # Cenário novo nasce como rascunho (inativo).
                0,
                usuario_id
            )
        )

        cenario_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "mensagem": "Cenário cadastrado com sucesso!",
            "ativo": False,
            "status": "rascunho",
            "cenario": {
                "id": cenario_id,
                "titulo": titulo,
                "descricao": descricao,
                "categoria": categoria,
                "dificuldade": dificuldade,
                "ativo": False,
                "status": "rascunho",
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
    Cadastra uma investigação em um cenário do professor autenticado
    ou em um cenário do seed (criado_por NULL, adotado na edição).
    Cenário de outro professor retorna 403.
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

    # Descrição segue o VARCHAR(255) do schema; o resultado é TEXT
    # no banco, então o teto de 2000 caracteres é só da API.
    if len(descricao) > 255 or len(resultado) > 2000:
        return jsonify({
            "erro": (
                "A descrição ou o resultado ultrapassa "
                "o tamanho permitido."
            )
        }), 400

    if pontos < 0 or pontos > 100:
        return jsonify({
            "erro": "Informe uma pontuação entre 0 e 100."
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

        # Verificar a posse do cenário, travando a linha dele
        # (FOR UPDATE) até o fim da transação: isso serializa a
        # adoção de um cenário do seed por dois professores.
        # Não exige ativo: o rascunho precisa receber conteúdo
        # antes de poder ser ativado.
        cursor.execute(
            """
            SELECT id, criado_por
            FROM cenario
            WHERE id = %s
            FOR UPDATE
            """,
            (cenario_id,)
        )

        cenario = cursor.fetchone()

        erro_posse = _erro_posse_cenario(cenario, usuario_id)

        if erro_posse is not None:
            return erro_posse

        # Cenário do seed: o professor adota o cenário nesta edição.
        _adotar_cenario_seed(cursor, cenario, usuario_id)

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
    Cadastra uma dica progressiva em um cenário do professor
    autenticado ou em um cenário do seed (criado_por NULL, adotado
    na edição). Cenário de outro professor retorna 403.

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

    # O jogo trabalha com poucos níveis de dica (os seeds usam 1 a 4);
    # o teto da API é 10, bem abaixo do TINYINT UNSIGNED do banco.
    if nivel < 1 or nivel > 10:
        return jsonify({
            "erro": "Informe um nível entre 1 e 10."
        }), 400

    # O texto é TEXT no banco; o teto de 1000 caracteres é só da API.
    if len(texto) > 1000:
        return jsonify({
            "erro": "O texto da dica ultrapassa o tamanho permitido."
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

        # Verificar a posse do cenário, travando a linha dele
        # (FOR UPDATE) até o fim da transação: além de serializar a
        # adoção de um cenário do seed, a trava impede duas dicas
        # simultâneas de calcularem o mesmo próximo nível.
        cursor.execute(
            """
            SELECT id, criado_por
            FROM cenario
            WHERE id = %s
            FOR UPDATE
            """,
            (cenario_id,)
        )

        cenario = cursor.fetchone()

        erro_posse = _erro_posse_cenario(cenario, usuario_id)

        if erro_posse is not None:
            return erro_posse

        # Identificar o próximo nível disponível.
        cursor.execute(
            """
            SELECT COALESCE(MAX(nivel), 0) + 1 AS proximo_nivel
            FROM dica
            WHERE cenario_id = %s
            """,
            (cenario_id,)
        )

        proximo_nivel = int(cursor.fetchone()["proximo_nivel"])

        # Garantir que as dicas sejam cadastradas em sequência.
        if nivel != proximo_nivel:
            return jsonify({
                "erro": f"A próxima dica deve possuir o nível {proximo_nivel}."
            }), 409

        # Cenário do seed: o professor adota o cenário nesta edição.
        _adotar_cenario_seed(cursor, cenario, usuario_id)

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
    Cadastra uma alternativa de diagnóstico em um cenário do
    professor autenticado ou em um cenário do seed (criado_por
    NULL, adotado na edição). Cenário de outro professor retorna 403.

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

    # Descrição segue o VARCHAR(255) do schema; a explicação é TEXT
    # no banco, então o teto de 2000 caracteres é só da API.
    if len(descricao) > 255 or len(explicacao) > 2000:
        return jsonify({
            "erro": (
                "A descrição ou a explicação ultrapassa "
                "o tamanho permitido."
            )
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

        # Verificar a posse do cenário, travando a linha dele
        # (FOR UPDATE) até o fim da transação. A trava reforça a
        # checagem de "exatamente 1 diagnóstico correto": dois
        # cadastros simultâneos de diagnóstico correto no mesmo
        # cenário passam um de cada vez, e o segundo enxerga o
        # correto já gravado pelo primeiro. Também serializa a
        # adoção de um cenário do seed.
        cursor.execute(
            """
            SELECT id, criado_por
            FROM cenario
            WHERE id = %s
            FOR UPDATE
            """,
            (cenario_id,)
        )

        cenario = cursor.fetchone()

        erro_posse = _erro_posse_cenario(cenario, usuario_id)

        if erro_posse is not None:
            return erro_posse

        # Consultar a quantidade de diagnósticos corretos.
        cursor.execute(
            """
            SELECT COUNT(*) AS diagnosticos_corretos
            FROM diagnostico
            WHERE cenario_id = %s
              AND correto = TRUE
            """,
            (cenario_id,)
        )

        diagnosticos_corretos = int(
            cursor.fetchone()["diagnosticos_corretos"]
        )

        # Impedir mais de um diagnóstico correto.
        if correto and diagnosticos_corretos > 0:
            return jsonify({
                "erro": "Este cenário já possui um diagnóstico correto."
            }), 409

        # Cenário do seed: o professor adota o cenário nesta edição.
        _adotar_cenario_seed(cursor, cenario, usuario_id)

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


# -----------------------------------------------------------------------------
# Ativar cenário (sair do rascunho)
# -----------------------------------------------------------------------------

@app.route(
    "/cenarios/<int:cenario_id>/ativar",
    methods=["PATCH"]
)
@professor_required
def ativar_cenario(cenario_id):
    """
    Ativa um cenário em rascunho do professor autenticado.

    Cenário do seed (criado_por NULL) também pode ser ativado: se
    ele já está ativo, a resposta é 200 sem alterar nada
    (idempotente, sem adoção); se está inativo, ativar conta como
    primeira edição e o professor adota o cenário (criado_por).
    Cenário de outro professor retorna 403.

    O cenário só pode ser ativado quando já possui o conteúdo
    mínimo para ser jogável:
        - pelo menos 2 ações de investigação;
        - pelo menos 1 dica;
        - pelo menos 2 diagnósticos;
        - exatamente 1 diagnóstico correto.

    Método HTTP:
        PATCH

    Endpoint:
        /cenarios/<cenario_id>/ativar

    Returns:
        Response: JSON com ativo=true e status="ativo".

    Códigos HTTP:
        200: Cenário ativado com sucesso.
        400: Conteúdo mínimo incompleto (a mensagem diz o que falta).
        401: Token JWT ausente ou inválido.
        403: Usuário não é professor ou o cenário é de outro professor.
        404: Cenário não encontrado.
        500: Erro de conexão ou consulta ao banco de dados.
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

        # Verificar se o cenário existe e quem é o dono, travando a
        # linha (FOR UPDATE) até o fim da transação.
        cursor.execute(
            """
            SELECT id, criado_por, ativo
            FROM cenario
            WHERE id = %s
            FOR UPDATE
            """,
            (cenario_id,)
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado."
            }), 404

        # Outro professor não ativa; cenário do seed (NULL) pode.
        if (
            cenario.get("criado_por") is not None
            and cenario["criado_por"] != usuario_id
        ):
            return jsonify({
                "erro": "Você não tem permissão para ativar este cenário."
            }), 403

        # Contar o conteúdo já cadastrado no cenário.
        cursor.execute(
            """
            SELECT
                (
                    SELECT COUNT(*)
                    FROM acao
                    WHERE cenario_id = %s
                ) AS total_acoes,
                (
                    SELECT COUNT(*)
                    FROM dica
                    WHERE cenario_id = %s
                ) AS total_dicas,
                (
                    SELECT COUNT(*)
                    FROM diagnostico
                    WHERE cenario_id = %s
                ) AS total_diagnosticos,
                (
                    SELECT COUNT(*)
                    FROM diagnostico
                    WHERE cenario_id = %s
                      AND correto = TRUE
                ) AS diagnosticos_corretos
            """,
            (cenario_id, cenario_id, cenario_id, cenario_id)
        )

        contagens = cursor.fetchone()

        total_acoes = int(contagens["total_acoes"])
        total_dicas = int(contagens["total_dicas"])
        total_diagnosticos = int(contagens["total_diagnosticos"])
        diagnosticos_corretos = int(
            contagens["diagnosticos_corretos"]
        )

        # Já ativo (inclusive cenário do seed): ativar de novo é
        # idempotente — responde 200 sem alterar nada e, no caso do
        # seed, sem adotar o cenário só por esta chamada.
        if cenario.get("ativo"):
            return jsonify({
                "mensagem": "Cenário já estava ativo.",
                "id": cenario_id,
                "cenario_id": cenario_id,
                "ativo": True,
                "status": "ativo",
                "cenario": {
                    "id": cenario_id,
                    "ativo": True,
                    "status": "ativo",
                    "total_acoes": total_acoes,
                    "total_dicas": total_dicas,
                    "total_diagnosticos": total_diagnosticos,
                },
            }), 200

        # Listar o que falta para o cenário ficar jogável.
        faltas = []

        if total_acoes < 2:
            faltas.append(
                f"pelo menos 2 ações de investigação "
                f"(atual: {total_acoes})"
            )

        if total_dicas < 1:
            faltas.append(
                f"pelo menos 1 dica (atual: {total_dicas})"
            )

        if total_diagnosticos < 2:
            faltas.append(
                f"pelo menos 2 diagnósticos "
                f"(atual: {total_diagnosticos})"
            )

        if diagnosticos_corretos != 1:
            faltas.append(
                f"exatamente 1 diagnóstico correto "
                f"(atual: {diagnosticos_corretos})"
            )

        if faltas:
            return jsonify({
                "erro": (
                    "Cenário incompleto para ativação. Falta: "
                    + "; ".join(faltas)
                    + "."
                )
            }), 400

        # Ativar o cenário. Se era um cenário do seed inativo, o
        # professor adota o cenário nesta ativação (criado_por);
        # se já era dele, criado_por é regravado com o mesmo valor.
        cursor.execute(
            """
            UPDATE cenario
            SET ativo = TRUE,
                criado_por = %s
            WHERE id = %s
              AND (criado_por = %s OR criado_por IS NULL)
            """,
            (usuario_id, cenario_id, usuario_id)
        )

        connection.commit()

        return jsonify({
            "mensagem": "Cenário ativado com sucesso!",
            "id": cenario_id,
            "cenario_id": cenario_id,
            "ativo": True,
            "status": "ativo",
            "cenario": {
                "id": cenario_id,
                "ativo": True,
                "status": "ativo",
                "total_acoes": total_acoes,
                "total_dicas": total_dicas,
                "total_diagnosticos": total_diagnosticos,
            },
        }), 200

    except Error:
        connection.rollback()

        app.logger.exception("Erro ao ativar cenário")

        return jsonify({
            "erro": "Não foi possível ativar o cenário."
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

    A rota continua pública para cenários ativos (com ou sem
    token). Cenário inativo (rascunho) só pode ser consultado
    pelo professor dono; para os demais, responde 404, sem
    revelar que o cenário existe.

    Processamento:
        - Estabelece uma conexão com o banco de dados.
        - Verifica se o cenário existe e pode ser consultado.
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
        # ativo e criado_por servem para barrar rascunho alheio.
        cursor.execute(
            """
            SELECT id, titulo, descricao, categoria, dificuldade,
                   ativo, criado_por
            FROM cenario
            WHERE id = %s
            """,
            (cenario_id,),
        )

        cenario = cursor.fetchone()

        if cenario is None:
            return jsonify({
                "erro": "Cenário não encontrado.",
            }), 404

        # Rascunho (inativo) só é consultável pelo professor dono.
        # Para os demais, 404 como se o cenário não existisse.
        esta_ativo = bool(cenario.get("ativo", True))

        if not esta_ativo:
            professor_id = professor_autenticado_id()
            eh_dono = (
                professor_id is not None
                and cenario.get("criado_por") == professor_id
            )

            if not eh_dono:
                return jsonify({
                    "erro": "Cenário não encontrado.",
                }), 404

        # Não expor o dono; expor a situação do cenário.
        cenario.pop("criado_por", None)
        cenario["ativo"] = esta_ativo
        cenario["status"] = "ativo" if esta_ativo else "rascunho"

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

        # Verificar se a tentativa existe, travando a linha dela
        # (FOR UPDATE) até o fim da transação: registrar ação,
        # pedir dica e finalizar na mesma tentativa passam um de
        # cada vez, sem pontuação desatualizada por corrida.
        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            FOR UPDATE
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

    Cada dica custa uma penalidade de 2 pontos, gravada em
    dica_tentativa.penalidade e descontada na pontuação final.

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
        - Registra a dica utilizada na tabela dica_tentativa,
          com penalidade de 2 pontos.
        - Atualiza a quantidade de dicas utilizadas na tentativa.
        - Confirma a transação no banco de dados.
        - Retorna o conteúdo da dica disponibilizada.

    Autenticação:
        Requer um token JWT válido.

    Returns:
        Response: Resposta JSON contendo o identificador da tentativa,
            o nível, o texto da dica disponibilizada e a penalidade
            aplicada (2 pontos).

    Códigos HTTP:
        200: Dica disponibilizada com sucesso.
        401: Token JWT ausente ou inválido.
        403: Tentativa pertence a outro usuário.
        404: Tentativa não encontrada ou não existem mais dicas.
        409: Tentativa já concluída ou dica já solicitada
            (duas solicitações simultâneas da mesma dica).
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

        # Travar a linha da tentativa (FOR UPDATE) até o fim da
        # transação: duas dicas simultâneas passam uma de cada vez
        # e a segunda calcula o próximo nível já atualizado.
        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            FOR UPDATE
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

        # Cada dica custa 2 pontos (penalidade na pontuação final).
        cursor.execute(
            """
            INSERT INTO dica_tentativa (
                tentativa_id,
                dica_id,
                penalidade
            )
            VALUES (%s, %s, %s)
            """,
            (tentativa_id, dica["id"], 2.00),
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
            "penalidade": 2,
        }), 200

    except IntegrityError:
        # A UNIQUE (tentativa_id, dica_id) estourou: a mesma dica
        # foi registrada por uma solicitação simultânea. Isso é
        # conflito (409), não erro interno (500).
        connection.rollback()

        return jsonify({
            "erro": "Esta dica já foi solicitada nesta tentativa.",
        }), 409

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
        - Exige pelo menos 2 investigações registradas.
        - Verifica se o diagnóstico pertence ao cenário da tentativa.
        - Impede que uma alternativa seja respondida mais de uma vez.
        - Registra a resposta na tabela resposta_diagnostico.
        - Aplica uma penalidade de 5 pontos para diagnósticos incorretos.
        - Calcula a pontuação como max(soma das ações - penalidades, 0),
          somando as penalidades de diagnósticos errados (5 pontos cada)
          e as das dicas utilizadas (2 pontos cada).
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
        400: Dados inválidos, diagnóstico incompatível com o cenário
            ou menos de 2 investigações registradas.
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

        # Buscar a tentativa, travando a linha dela (FOR UPDATE)
        # até o fim da transação: uma ação registrada ao mesmo
        # tempo entra antes ou depois deste cálculo, nunca no meio.
        cursor.execute(
            """
            SELECT id, usuario_id, cenario_id, concluida
            FROM tentativa
            WHERE id = %s
            FOR UPDATE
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

        # Exigir investigação mínima antes de avaliar o diagnóstico.
        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM acao_tentativa
            WHERE tentativa_id = %s
            """,
            (tentativa_id,),
        )

        total_investigacoes = int(cursor.fetchone()["total"])

        if total_investigacoes < 2:
            return jsonify({
                "erro": (
                    "Realize pelo menos 2 investigações antes de "
                    "finalizar a tentativa."
                ),
            }), 400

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
        # Diagnóstico errado custa 5 pontos.
        penalidade = 0.00 if acertou else 5.00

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

        # Somar as penalidades acumuladas: diagnósticos errados
        # (5 pontos cada) e dicas utilizadas (2 pontos cada).
        cursor.execute(
            """
            SELECT
                COALESCE((
                    SELECT SUM(penalidade)
                    FROM resposta_diagnostico
                    WHERE tentativa_id = %s
                ), 0)
                + COALESCE((
                    SELECT SUM(penalidade)
                    FROM dica_tentativa
                    WHERE tentativa_id = %s
                ), 0) AS total
            """,
            (tentativa_id, tentativa_id),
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
        401: Token JWT ausente ou inválido, ou usuário do token
            não existe mais no banco.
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

        # Conferir se o usuário do token ainda existe: token válido
        # de usuário excluído não consulta desempenho de ninguém.
        cursor.execute(
            "SELECT id FROM usuario WHERE id = %s",
            (usuario_id,),
        )

        if cursor.fetchone() is None:
            return jsonify({
                "erro": "Usuário não encontrado.",
            }), 401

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
