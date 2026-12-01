"""
Módulo responsável pela configuração e conexão
com o banco de dados MySQL do TECHFIX AI.

As configurações de conexão são obtidas por meio
de variáveis de ambiente definidas no arquivo .env.
"""

import os
from pathlib import Path

import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv


# Localiza e carrega o arquivo .env do diretório atual.
ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_FILE)


def get_connection():
    """
    Estabelece uma conexão com o banco de dados MySQL.

    As informações de conexão são obtidas por meio
    das variáveis de ambiente:

        DB_HOST: endereço do servidor MySQL.
        DB_USER: usuário do banco de dados.
        DB_PASSWORD: senha do usuário.
        DB_NAME: nome do banco de dados.
        DB_PORT: porta utilizada pelo MySQL.

    Caso alguma variável não esteja definida,
    são utilizados valores padrão.

    Returns:
        MySQLConnection: conexão estabelecida com o banco.
        None: caso ocorra um erro na conexão ou configuração.
    """

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "techfixai"),
            port=int(os.getenv("DB_PORT", "3306")),
            use_pure=True
        )

        return connection

    except (Error, ValueError) as error:
        print(f"Erro ao conectar ao MySQL: {error}")
        return None