# TechFix AI — Documentação completa do projeto

> Atualizado em 28/12/2026, depois da integração das correções críticas e
> importantes, da nova escala de pontuação, do README/`.gitignore` e do push
> para o GitHub. A versão anterior (27/12/2026) era o levantamento feito
> **antes** dessas mudanças e não descreve mais o estado atual.
> Segredos do `.env` não fazem parte desta documentação.

## 1. O que é o projeto

Plataforma educacional gamificada de **simulação de manutenção de
computadores**. O aluno resolve estudos de caso de diagnóstico: lê o sintoma,
executa ações de investigação, pede dicas progressivas (níveis 1–4), escolhe
um diagnóstico e recebe pontuação/penalidades. Tem histórico de tentativas,
painel de desempenho e área do professor completa pela interface (cadastro de
cenários, investigações, dicas e diagnósticos, com rascunho e ativação).

Perfis: **aluno** e **professor**, com autenticação JWT e controle de acesso.

> As dicas e os diagnósticos são textos pré-escritos cadastrados no banco.
> Ainda não há IA dentro do produto; a integração de IA (por exemplo,
> geração de feedback personalizado ao aluno) é uma possibilidade futura,
> a decidir. O Gabriel usava o ChatGPT para *desenvolver o código*, não como
> parte do produto.

## 2. Stack

| Camada | Tecnologia |
| --- | --- |
| Front-end | Vue 3.5 + Vite 8 + Vue Router 5 (Node ^22.18 ou >=24.12) |
| Back-end | Python + Flask + Flask-Cors + Flask-JWT-Extended |
| Banco de dados | MySQL (banco `techfixai`), via mysql-connector-python |
| Configuração | Variáveis de ambiente em `.env` (python-dotenv) |
| Testes | pytest — **91 testes** automatizados da API |

## 3. Estrutura de pastas e arquivos

```text
TechFix-Ai/
├── README.md                  (apresentação, regras e como rodar)
├── .gitignore                 (.env, node_modules, .venv, zips, backups…)
├── README_DEPENDENCIAS.md     (como instalar dependências e rodar testes/back)
├── DOCUMENTACAO_TECHFIX_AI.md (este arquivo)
├── atualizar-pontuacao.sql    (manutenção: escala 30/40/50 em banco existente)
├── limpar-tentativas.sql      (manutenção: zera tentativas/histórico — sem volta)
├── setup.ps1                  (PowerShell: cria .venv e instala requirements)
├── Back-end/
│   ├── requirements.txt
│   └── Banco de dados/
│       ├── app.py             (~3.470 linhas — TODA a API Flask num arquivo só)
│       ├── database.py        (conexão MySQL a partir do .env)
│       └── TechFixAI.sql      (~1.475 linhas — schema + 7 cenários populados)
├── Front-end/
│   ├── package.json           (scripts: dev, build, preview)
│   ├── public/images/casos/   (ilustração própria de cada um dos 7 cenários)
│   └── src/
│       ├── main.js / App.vue
│       ├── assets/styles/     (global.css, home.css, login.css, simulacao.css)
│       ├── components/        (AppHeader, AppFooter, HeroSection, ScenarioSection)
│       ├── composables/       (useAuth, useCenarios, useTentativas,
│       │                       useDesempenho, useProfessor)
│       ├── services/          (apiHelper + auth/cenario/tentativa/
│       │                       desempenho/professorService)
│       ├── router/index.js    (rotas da SPA + guardas de autenticação)
│       └── views/             (HomeView, LoginView, CadastroView,
│                               SimulacaoView, ProfessorView)
└── tests/
    ├── conftest.py            (fixture do cliente de testes + reset do rate-limit)
    └── test_api.py            (~3.485 linhas, 91 testes)
```

Repositório: `1ivolini/TechFix-Ai` no GitHub (público), atualizado em
28/12/2026 com cenários novos, correções, escala de pontuação, README e
`.gitignore`. A `.venv`, que tinha sido commitada antes, foi removida do
repositório (`git rm -r --cached .venv`) sem apagar a pasta local; o
`.gitignore` impede que ela, o `.env`, `node_modules`, zips e backups voltem.

## 4. Cenários e regras do jogo

São **7 cenários** cadastrados pelo seed, cada um com investigações, dicas
em 4 níveis, diagnósticos (um correto) e ilustração própria:

| Cenário | Categoria | Dificuldade | Pontuação máxima |
| --- | --- | --- | ---: |
| Conecta no Wi-Fi, mas não abre nenhum site | Rede | fácil | 30 |
| Computador desliga sozinho | Hardware | médio | 40 |
| Computador lento | Hardware | médio | 40 |
| Superaquecimento do computador | Hardware | médio | 40 |
| Computador não liga | Hardware | médio | 40 |
| A atualização sempre trava em 73% e desfaz tudo | Sistema operacional | médio | 40 |
| O antivírus desligou sozinho e o navegador abre sites estranhos | Segurança | difícil | 50 |

Regras (escala fácil 30 / médio 40 / difícil 50, escolhida pelo Gabriel e
aplicada em 28/12/2026, com os pontos redistribuídos preservando o peso de
cada investigação; ações irrelevantes valem 0):

- Cada dica pedida custa **2 pontos** (penalidade registrada na tentativa).
- Cada diagnóstico errado custa **5 pontos** e a tentativa continua aberta.
- Para concluir, é preciso fazer **pelo menos 2 investigações** e acertar o
  diagnóstico.
- Pontuação final: soma das investigações menos as penalidades, nunca
  abaixo de zero.

Em banco já existente, a escala nova entra rodando `atualizar-pontuacao.sql`
uma vez (rodar o `TechFixAI.sql` de novo não altera pontos já cadastrados,
porque os seeds são idempotentes). Tentativas antigas ficam pontuadas na
escala anterior, salvo se forem apagadas com `limpar-tentativas.sql` — o
Gabriel rodou os dois em 28/12/2026 e o banco começou limpo na escala nova.

## 5. Front-end em detalhe

### Rotas da SPA (`src/router/index.js`)

| Rota | Tela | Acesso |
| --- | --- | --- |
| `/` | HomeView | público |
| `/login` | LoginView | só visitante (`guestOnly`) |
| `/cadastro` | CadastroView | só visitante (`guestOnly`) |
| `/simulacao/:tentativaId/:cenarioId` | SimulacaoView | logado |
| `/professor` | ProfessorView | logado + professor |

### Telas e comportamento

- **HomeView** — lista os cenários ativos com ilustração. Visitante vê
  convite para entrar (desempenho só carrega logado); clicar num caso
  deslogado leva ao `/login`, sem becos.
- **LoginView / CadastroView** — autenticação e cadastro com aceite de
  termos/privacidade. Sessão validada: token vazio/inválido não é salvo e
  sessão fantasma é limpa ao abrir.
- **SimulacaoView** — a tela do jogo: investigações, dicas, diagnóstico e
  resultado. Confere se a tentativa da URL pertence ao cenário, mostra erro
  visível com "Tentar novamente" se a restauração falhar, trava contra duplo
  clique e descarta respostas antigas ao navegar rápido entre casos. O modal
  de conclusão fecha sem sair da tela e o total de cenários é o real (sem
  fallback fixo).
- **ProfessorView** — área do professor funcional: botão "+ Novo cenário",
  formulários por card para adicionar investigação, dica (nível sequencial
  automático) e diagnóstico, e botão "Ativar cenário". Cenário novo nasce
  **rascunho** (invisível para alunos); a ativação só acontece quando ele está
  completo — no mínimo 2 investigações, 1 dica, 2 diagnósticos e exatamente
  1 diagnóstico correto — e a tela mostra o que falta quando não está.

### Organização do código

- `services/` — chamadas HTTP à API, um arquivo por domínio. O
  **`apiHelper.js`** centraliza as chamadas: lê `erro`/`msg` da API, trata
  token expirado (401 com sessão salva limpa a sessão, volta pro `/login` e
  avisa "Sua sessão expirou") e transforma falha de rede em mensagem
  amigável. `VITE_API_URL` define o endereço da API (padrão
  `http://localhost:5000`).
- `composables/` — estado e lógica reutilizável das telas, um por domínio.
- `components/` — cabeçalho, rodapé, seção hero e seção de cenários.
- Scripts npm: apenas `dev`, `build` e `preview` (sem lint/teste no front).

## 6. Back-end em detalhe

### `app.py` (~3.470 linhas, 18 rotas)

Toda a API vive neste arquivo: configuração (CORS, JWT), autenticação,
regras do jogo e as 18 rotas abaixo.

| Método e rota | Função | Quem pode |
| --- | --- | --- |
| `GET /` | `inicio` — mensagem de status da API | público |
| `POST /usuarios` | `cadastrar_usuario` — cadastro com aceite de termos | público |
| `POST /login` | `login` — devolve token JWT (validade de 2h) | público |
| `GET /cenarios` | `listar_cenarios` (aluno/visitante: só ativos; professor vê os próprios rascunhos) | público/logado |
| `POST /cenarios` | `cadastrar_cenario` — nasce rascunho (`ativo=0`) | professor |
| `POST /cenarios/<id>/acoes` | `cadastrar_acao` | professor (dono ou seed) |
| `POST /cenarios/<id>/dicas` | `cadastrar_dica` | professor (dono ou seed) |
| `POST /cenarios/<id>/diagnosticos` | `cadastrar_diagnostico` | professor (dono ou seed) |
| `PATCH /cenarios/<id>/ativar` | `ativar_cenario` — só ativa completo | professor (dono) |
| `GET /professor/cenarios` | `listar_cenarios_professor` — com totais | professor |
| `GET /cenarios/<id>` | `consultar_cenario` (rascunho só pro dono; demais: 404) | público/logado |
| `POST /tentativas` | `iniciar_tentativa` (cenário inativo: 404) | logado |
| `GET /cenarios/<id>/tentativa` | `consultar_ultima_tentativa_cenario` | logado (dono) |
| `POST /tentativas/<id>/acoes` | `registrar_acao` — investigação | logado (dono) |
| `POST /tentativas/<id>/dicas` | `solicitar_dica` — dica progressiva, −2 pontos | logado (dono) |
| `POST /tentativas/<id>/finalizar` | `finalizar_tentativa` — diagnóstico + pontos (mín. 2 investigações; erro −5) | logado (dono) |
| `GET /tentativas/<id>` | `consultar_tentativa` | logado (dono) |
| `GET /desempenho` | `consultar_desempenho_usuario` | logado |

Segurança e regras implementadas:

- Senha com hash (Werkzeug). JWT com segredo obrigatório vindo do `.env`
  (`JWT_SECRET_KEY`); o app recusa subir sem ele. Token expira em 2 horas.
- Login protegido: rate-limit em memória por IP+usuário (10 falhas em
  5 minutos → 429; sucesso limpa), hash fictício verificado quando o usuário
  não existe (anti-timing/enumeração) e e-mail único case-insensitive
  (duplicado → 409, com UNIQUE no banco).
- `professor_required` confere existência e tipo atual do usuário **no
  banco**, não só no token: usuário excluído → 401, rebaixado → 403.
- CORS restrito às origens do front (`FRONTEND_ORIGINS`, padrão
  localhost:5173). Debug do Flask desligado por padrão.
- Posse verificada: aluno não acessa nem finaliza tentativa de outro;
  professor não edita cenário de outro professor. Cenário do seed
  (`criado_por NULL`) pode ser editado por um professor, que o **adota** na
  primeira edição; depois da adoção, rodar o SQL de novo recria a cópia
  original do seed ao lado.
- Concorrência: `SELECT ... FOR UPDATE` na tentativa ao registrar ação,
  pedir dica e finalizar; dica duplicada vira 409, não 500.
- Validações alinhadas ao schema: pontos de ação 0–100, nível de dica 1–10,
  tetos de texto (título 150, categoria 100, descrições curtas 255, textos
  longos 1000–2000), com CHECKs de pontos/nível no SQL.

### `database.py`

Função `get_connection()`: lê `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`
e `DB_PORT` do `.env` (padrões: localhost / root / senha vazia / `techfixai`
/ 3306) e devolve a conexão MySQL ou `None` em caso de erro.

### `TechFixAI.sql` (~1.475 linhas)

Script MySQL 8+/MariaDB, InnoDB, **não destrutivo** (`CREATE TABLE IF NOT
EXISTS`), com migrações protegidas (coluna `penalidade` em `dica_tentativa`,
UNIQUE de e-mail, CHECKs) e inserções idempotentes dos 7 cenários, chaveadas
por título + `criado_por IS NULL` (rodar de novo não duplica nem mistura
conteúdo do seed em cenário de professor com título igual). A consulta final
do script lista e-mails duplicados — deve vir vazia.

Tabelas (10): `usuario`, `registro_aceite_documento`, `cenario`, `acao`,
`dica`, `diagnostico`, `tentativa`, `acao_tentativa`, `dica_tentativa`,
`resposta_diagnostico`.

## 7. Testes (`tests/`)

- `conftest.py` — coloca a pasta do back-end no `sys.path`, define uma chave
  JWT exclusiva de testes, expõe o `test_client` do Flask e zera o rate-limit
  de login entre testes. (Atenção: ele aponta para `Back-end/Banco de dados`
  do projeto real; uma versão de cópias de revisão já foi entregue por engano
  uma vez e corrigida em 28/12/2026.)
- `test_api.py` — **91 testes** cobrindo sucesso e erro de cada rota,
  cadastro/login (hash, termos, duplicado, senha errada, rate-limit),
  rascunho/ativação do professor, penalidades e mínimo de investigações,
  posse de tentativas/cenários, validações e desempenho. Os testes mockam a
  conexão com `patch("app.get_connection", ...)` — não precisam do MySQL, e
  esse mock é o principal cuidado na futura refatoração do `app.py`.

## 8. Como rodar

Resumo; o passo a passo completo está no `README.md` e no
`README_DEPENDENCIAS.md`.

1. Pré-requisitos: Python 3 no PATH, Node (versão do `package.json`) e
   MySQL Server. Crie o banco `techfixai` e rode o `TechFixAI.sql`.
2. Na raiz do projeto, no PowerShell: `.\setup.ps1` e depois
   `.\.venv\Scripts\Activate.ps1`.
3. Criar o `.env` na pasta `Back-end/Banco de dados/` com `JWT_SECRET_KEY`
   e as variáveis `DB_*` (o setup não cria esse arquivo; nunca versione o
   `.env`).
4. Back-end: `cd "Back-end\Banco de dados"` e `python app.py`
   (padrão: 127.0.0.1:5000).
5. Front-end: `cd Front-end`, `npm install` (primeira vez) e `npm run dev`
   (padrão: localhost:5173).
6. Testes: `python -m pytest -v` na raiz, com a `.venv` ativa — esperado:
   **91 passed**.

## 9. Estado atual e próximos passos possíveis

Fechado em 27–28/12/2026: 7 cenários com imagens próprias, área do professor
funcional com rascunho/ativação, regras anti-trapaça, token expirado tratado,
login protegido, escala de pontuação 30/40/50 com banco limpo, README,
`.gitignore` e push no GitHub — tudo testado pelo Gabriel no PC dele.

Em aberto, para quando o Gabriel quiser:

- **IA no produto**: decidir o primeiro papel (feedback personalizado ao
  aluno é o candidato principal) e o provedor/chave de API — chave sempre no
  `.env` do back-end, com modo reserva sem IA. Enquanto isso, o discurso
  honesto é "simulador gamificado", sem prometer IA que não existe.
- **Refatoração do `app.py`**: plano pronto (`PLANO_REFATORACAO_APP_PY.md`),
  execução adiada pelo Gabriel — só retomar quando ele pedir.
- **Conteúdo**: mais cenários/categorias e, se fizer sentido, prints do
  sistema no README.
