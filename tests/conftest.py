import os
from pathlib import Path
import sys

import pytest

# Utiliza uma chave exclusiva para os testes automatizados.
# Não utilizar esta chave em ambiente de produção.
os.environ["JWT_SECRET_KEY"] = (
    "techfix-ai-test-secret-key-2026-with-at-least-32-bytes"
)

# Caminho até a pasta que contém app.py e database.py.
BACKEND_DIR = (
    Path(__file__).resolve().parents[1]
    / "Back-end"
    / "Banco de dados"
)

sys.path.insert(0, str(BACKEND_DIR))

import app as app_module  # noqa: E402


@pytest.fixture
def client():
    """
    Disponibiliza um cliente de testes para a aplicação Flask.

    Ativa o modo de testes e permite realizar requisições
    às rotas sem iniciar um servidor HTTP.
    """
    app_module.app.config.update(TESTING=True)

    with app_module.app.test_client() as client:
        yield client


@pytest.fixture(autouse=True)
def limpar_rate_limit_login():
    """
    Zera o contador de falhas de login (em memória no app) antes de
    cada teste, para as falhas de um teste não bloquearem o login
    de outro teste que use o mesmo IP + nome de usuário.
    """
    with app_module._falhas_login_lock:
        app_module._falhas_login.clear()

    yield

    with app_module._falhas_login_lock:
        app_module._falhas_login.clear()
