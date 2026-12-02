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

import app as app_module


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