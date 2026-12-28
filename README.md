# TechFix AI

Plataforma educacional gamificada de **simulação de manutenção de
computadores**. O aluno resolve estudos de caso de diagnóstico: lê o sintoma,
executa ações de investigação, pede dicas progressivas, escolhe um diagnóstico
e recebe pontuação. Professores podem criar novos cenários pela interface.

> As dicas e os diagnósticos são textos pré-escritos cadastrados no banco.
> A integração de IA no produto (por exemplo, geração de feedback
> personalizado) é uma possibilidade futura.

## Funcionalidades

### Aluno

- Cadastro e login, com aceite de termos/privacidade.
- Lista de cenários ativos, cada um com ilustração própria.
- Simulação: investigações, dicas progressivas (níveis 1–4) e escolha do
  diagnóstico.
- Histórico de tentativas e painel de desempenho.

### Professor

- Área do professor com a lista de cenários e seus totais.
- Criação de cenário pela tela: ele nasce como **rascunho** (invisível para
  os alunos) e o professor adiciona investigações, dicas e diagnósticos.
- Ativação pela tela quando o cenário está completo: no mínimo
  2 investigações, 1 dica, 2 diagnósticos e exatamente 1 diagnóstico
  correto. Se faltar algo, a tela mostra o que falta.

## Cenários

São 7 cenários cadastrados:

| Cenário | Categoria | Dificuldade |
| --- | --- | --- |
| Conecta no Wi-Fi, mas não abre nenhum site | Rede | fácil |
| Computador desliga sozinho | Hardware | médio |
| Computador lento | Hardware | médio |
| Superaquecimento do computador | Hardware | médio |
| Computador não liga | Hardware | médio |
| A atualização sempre trava em 73% e desfaz tudo | Sistema operacional | médio |
| O antivírus desligou sozinho e o navegador abre sites estranhos | Segurança | difícil |

## Regras do jogo e pontuação

- A pontuação máxima de cada cenário depende da dificuldade:
  **fácil 30, médio 40, difícil 50** pontos, somando as investigações
  relevantes feitas.
- Cada dica pedida custa **2 pontos**.
- Cada diagnóstico errado custa **5 pontos** (e a tentativa continua aberta).
- Para concluir, é preciso fazer **pelo menos 2 investigações** e acertar o
  diagnóstico.
- A pontuação final é a soma das investigações menos as penalidades, nunca
  abaixo de zero.

## Stack

| Camada | Tecnologia |
| --- | --- |
| Front-end | Vue 3.5 + Vite 8 + Vue Router 5 (Node ^22.18 ou >=24.12) |
| Back-end | Python + Flask + Flask-Cors + Flask-JWT-Extended |
| Banco de dados | MySQL (banco `techfixai`), via mysql-connector-python |
| Configuração | Variáveis de ambiente em `.env` (python-dotenv) |
| Testes | pytest — 91 testes automatizados da API |

## Estrutura de pastas

```text
TechFix-Ai/
├── README.md
├── README_DEPENDENCIAS.md     (dependências e como rodar testes/back)
├── setup.ps1                  (PowerShell: cria .venv e instala requirements)
├── DOCUMENTACAO_TECHFIX_AI.md (documentação completa do projeto)
├── atualizar-pontuacao.sql    (manutenção: atualiza pontos no banco existente)
├── limpar-tentativas.sql      (manutenção: zera tentativas e histórico)
├── Back-end/
│   ├── requirements.txt
│   └── Banco de dados/
│       ├── app.py             (toda a API Flask)
│       ├── database.py        (conexão MySQL a partir do .env)
│       └── TechFixAI.sql      (schema + cenários populados)
├── Front-end/
│   ├── package.json           (scripts: dev, build, preview)
│   ├── public/images/casos/   (ilustração de cada cenário)
│   └── src/
│       ├── views/             (Home, Login, Cadastro, Simulação, Professor)
│       ├── components/
│       ├── composables/       (estado/lógica reutilizável das telas)
│       ├── services/          (chamadas HTTP à API, por domínio)
│       └── router/            (rotas da SPA + guardas de autenticação)
└── tests/
    ├── conftest.py
    └── test_api.py            (91 testes)
```

## Como rodar

Pré-requisitos: Python 3 no PATH, Node na versão indicada no
`Front-end/package.json` e MySQL Server.

### 1. Banco de dados

Crie o banco `techfixai` e rode o script
`Back-end/Banco de dados/TechFixAI.sql` (cria as tabelas e popula os
7 cenários; rodar de novo não duplica dados).

### 2. Back-end

Na raiz do projeto, no PowerShell:

```powershell
.\setup.ps1
.\.venv\Scripts\Activate.ps1
```

Crie o arquivo `.env` na pasta `Back-end/Banco de dados/` com as variáveis
(o `setup.ps1` não cria esse arquivo):

```text
JWT_SECRET_KEY=
DB_HOST=
DB_USER=
DB_PASSWORD=
DB_NAME=
DB_PORT=
```

`JWT_SECRET_KEY` é obrigatória — o app não sobe sem ela. As variáveis `DB_*`
têm padrões locais (localhost, root, `techfixai`, 3306) se não forem
definidas. Nunca versione o `.env`.

Depois, suba a API:

```powershell
cd "Back-end\Banco de dados"
python app.py
```

Padrão: `http://127.0.0.1:5000`.

### 3. Front-end

```powershell
cd Front-end
npm install
npm run dev
```

Padrão: `http://localhost:5173`. Se a API estiver em outro endereço, defina
`VITE_API_URL` (sem ela, o front usa `http://localhost:5000`).

## Testes

Com a `.venv` ativa, na raiz do projeto:

```powershell
python -m pytest -v
```

São **91 testes** da API (regras do jogo, autenticação, área do professor,
posse de tentativas/cenários e validações). Os testes mockam a conexão com o
banco, então não precisam do MySQL rodando.

## Scripts de manutenção do banco

Na raiz do projeto, para rodar manualmente no MySQL quando necessário:

- `atualizar-pontuacao.sql` — atualiza os pontos das ações dos cenários
  padrão num banco já existente para a escala fácil 30 / médio 40 /
  difícil 50. Rodar o `TechFixAI.sql` de novo não altera pontos já
  cadastrados, por isso este script existe.
- `limpar-tentativas.sql` — apaga todas as tentativas (com investigações,
  dicas e respostas), zerando histórico e pontuações de todo mundo.
  Usuários e cenários não são apagados. **Não tem volta.**

## Documentação completa

Estrutura arquivo a arquivo, rotas da API, tabelas do banco, segurança e
decisões do projeto estão em
[DOCUMENTACAO_TECHFIX_AI.md](DOCUMENTACAO_TECHFIX_AI.md).
