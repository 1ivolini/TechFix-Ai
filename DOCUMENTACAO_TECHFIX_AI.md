# TechFix AI — Documentação completa do projeto

> Levantamento feito em 27/12/2026, a pedido do Gabriel, **antes** de qualquer
> mudança nova (conexão com IA, imagens dos cenários, cenários novos).
> Base: leitura da estrutura e dos arquivos do projeto no PC dele
> (`Documentos/Projeto de inovação/TechFix-Ai`), sem rodar o sistema ao vivo
> e sem ler o arquivo `.env` (segredos não fazem parte desta documentação).

## 1. O que é o projeto

Plataforma educacional gamificada de **simulação de manutenção de
computadores**. O aluno resolve estudos de caso de diagnóstico: lê o sintoma,
executa ações de investigação, pede dicas progressivas (níveis 1–4), escolhe
um diagnóstico e recebe pontuação/penalidades. Tem histórico de tentativas,
painel de desempenho e área do professor (cadastro de cenários, ações, dicas
e diagnósticos pela API; pela interface, hoje só o cadastro básico do cenário).

Perfis: **aluno** e **professor**, com autenticação JWT e controle de acesso.

## 2. Stack

| Camada | Tecnologia |
| --- | --- |
| Front-end | Vue 3.5 + Vite 8 + Vue Router 5 (Node ^22.18 ou >=24.12) |
| Back-end | Python + Flask + Flask-Cors + Flask-JWT-Extended |
| Banco de dados | MySQL (banco `techfixai`), via mysql-connector-python |
| Configuração | Variáveis de ambiente em `.env` (python-dotenv) |
| Testes | pytest — 52 testes automatizados da API |

## 3. Estrutura de pastas e arquivos

```text
TechFix-Ai/
├── README.md                  (20 bytes — praticamente vazio)
├── README_DEPENDENCIAS.md     (como instalar dependências e rodar testes/back)
├── setup.ps1                  (PowerShell: cria .venv e instala requirements)
├── Back-end/
│   ├── requirements.txt       (Flask, Flask-Cors, Flask-JWT-Extended,
│   │                           mysql-connector-python, pytest, python-dotenv)
│   └── Banco de dados/
│       ├── app.py             (~2.762 linhas — TODA a API Flask num arquivo só)
│       ├── database.py        (conexão MySQL a partir do .env)
│       ├── TechFixAI.sql      (~1.055 linhas — schema + cenários populados)
│       └── __pycache__/       (bytecode gerado — não é código-fonte)
├── Front-end/
│   ├── package.json           (scripts: dev, build, preview)
│   ├── package-lock.json      (versões travadas das dependências npm)
│   ├── vite.config.js         (configuração do Vite)
│   ├── index.html             (página base da SPA)
│   ├── jsconfig.json          (configuração do editor/JS)
│   ├── README.md              (README padrão do template Vue/Vite)
│   ├── public/
│   │   ├── favicon.ico
│   │   └── images/casos/      (2 imagens de casos já existentes:
│   │       ├── caso-computador-reinicia-sozinho.png
│   │       └── caso-computador-sem-video.png)
│   ├── src/
│   │   ├── main.js            (ponto de entrada do Vue)
│   │   ├── App.vue            (componente raiz)
│   │   ├── assets/
│   │   │   ├── logo.svg       (logo padrão do Vue — ainda não trocado)
│   │   │   └── styles/        (global.css, home.css, login.css, simulacao.css)
│   │   ├── components/        (AppHeader, AppFooter, HeroSection,
│   │   │                       ScenarioSection + icons/ do template Vue)
│   │   ├── composables/       (useAuth, useCenarios, useTentativas,
│   │   │                       useDesempenho, useProfessor)
│   │   ├── services/          (authService, cenarioService, tentativaService,
│   │   │                       desempenhoService, professorService)
│   │   ├── router/index.js    (rotas da SPA + guardas de autenticação)
│   │   └── views/             (HomeView, LoginView, CadastroView,
│   │                           SimulacaoView, ProfessorView)
│   └── node_modules/          (dependências instaladas — gerado pelo npm)
└── tests/
    ├── conftest.py            (fixture do cliente de testes do Flask)
    ├── test_api.py            (~1.630 linhas, 52 testes)
    └── __pycache__/           (bytecode gerado)
```

Observações do inventário:

- **Não há `.gitignore` na raiz** (busca feita em 27/12/2026). Isso explica
  `node_modules/`, `__pycache__/` e o zip do projeto circulando junto.
  Criar um `.gitignore` é uma melhoria simples e recomendada.
- O `.env` (segredos: JWT e banco) não aparece nas listagens por ser arquivo
  oculto e **não foi lido** neste levantamento.
- Já existem **2 imagens de casos** em `Front-end/public/images/casos/`, mas os
  nomes ("reinicia sozinho", "sem vídeo") não batem exatamente com os 4
  cenários atuais do banco — vale conferir onde elas são usadas.

## 4. Front-end em detalhe

### Rotas da SPA (`src/router/index.js`)

| Rota | Tela | Acesso |
| --- | --- | --- |
| `/` | HomeView | público |
| `/login` | LoginView | só visitante (`guestOnly`) |
| `/cadastro` | CadastroView | só visitante (`guestOnly`) |
| `/simulacao/:tentativaId/:cenarioId` | SimulacaoView | logado |
| `/professor` | ProfessorView | logado + professor |

A guarda de navegação (`beforeEach`) usa `useAuth` para barrar quem não está
logado, aluno tentando entrar na área do professor e usuário logado voltando
para login/cadastro.

### Telas (`src/views/`)

- **HomeView.vue** (~14,7 KB) — página inicial, lista os cenários.
- **LoginView.vue** (~8,2 KB) — login.
- **CadastroView.vue** (~22,6 KB) — cadastro, incluindo aceite de
  termos/privacidade.
- **SimulacaoView.vue** (~38,6 KB, ~1.560 linhas) — a tela do jogo:
  investigações, dicas, diagnóstico e resultado. É o maior arquivo do front.
- **ProfessorView.vue** (~11,2 KB, ~545 linhas) — área do professor: cadastra
  cenário (título, descrição, categoria, dificuldade) e lista cenários com
  totais. **Ainda não tem telas para cadastrar ações/dicas/diagnósticos**,
  embora a API já suporte — um cenário criado pela tela nasce vazio.

### Organização do código

- `services/` — chamadas HTTP à API, um arquivo por domínio
  (auth, cenários, tentativas, desempenho, professor).
- `composables/` — estado e lógica reutilizável das telas, um por domínio.
- `components/` — cabeçalho, rodapé, seção hero e seção de cenários.
  A pasta `components/icons/` e o `logo.svg` são resquícios do template
  padrão do Vue.
- `assets/styles/` — CSS separado por tela (home, login, simulação) + global.
- Scripts npm: apenas `dev`, `build` e `preview` (sem lint/teste no front).

## 5. Back-end em detalhe

### `app.py` (~2.762 linhas, 17 rotas)

Toda a API vive neste arquivo: configuração (CORS, JWT), autenticação,
regras do jogo e as 17 rotas abaixo.

| Método e rota | Função | Quem pode |
| --- | --- | --- |
| `GET /` | `inicio` — mensagem de status da API | público |
| `POST /usuarios` | `cadastrar_usuario` — cadastro com aceite de termos | público |
| `POST /login` | `login` — devolve token JWT (validade de 2h) | público |
| `GET /cenarios` | `listar_cenarios` | logado |
| `POST /cenarios` | `cadastrar_cenario` | professor |
| `POST /cenarios/<id>/acoes` | `cadastrar_acao` | professor (dono) |
| `POST /cenarios/<id>/dicas` | `cadastrar_dica` | professor (dono) |
| `POST /cenarios/<id>/diagnosticos` | `cadastrar_diagnostico` | professor (dono) |
| `GET /professor/cenarios` | `listar_cenarios_professor` — com totais | professor |
| `GET /cenarios/<id>` | `consultar_cenario` | logado |
| `POST /tentativas` | `iniciar_tentativa` | logado |
| `GET /cenarios/<id>/tentativa` | `consultar_ultima_tentativa_cenario` | logado (dono) |
| `POST /tentativas/<id>/acoes` | `registrar_acao` — investigação | logado (dono) |
| `POST /tentativas/<id>/dicas` | `solicitar_dica` — dica progressiva | logado (dono) |
| `POST /tentativas/<id>/finalizar` | `finalizar_tentativa` — diagnóstico + pontos | logado (dono) |
| `GET /tentativas/<id>` | `consultar_tentativa` | logado (dono) |
| `GET /desempenho` | `consultar_desempenho_usuario` | logado |

Segurança já implementada:

- Senha com hash (Werkzeug `generate_password_hash`/`check_password_hash`).
- JWT com segredo obrigatório vindo do `.env` (`JWT_SECRET_KEY`); o app
  recusa subir sem ele. Token expira em 2 horas.
- Decorator `professor_required` confere o tipo do usuário no token.
- CORS restrito às origens do front (`FRONTEND_ORIGINS`, padrão
  localhost:5173).
- Debug do Flask desligado por padrão (só liga via variável de ambiente).
- Verificações de posse: aluno não acessa nem finaliza tentativa de outro;
  professor não edita cenário de outro professor (coberto por testes).

Detalhe: existe um helper `gerar_headers` dentro do `app.py` de produção
(usado pelos testes) — candidato a sair na refatoração.

### `database.py` (57 linhas)

Função `get_connection()`: lê `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`
e `DB_PORT` do `.env` (padrões: localhost / root / senha vazia / `techfixai`
/ 3306) e devolve a conexão MySQL ou `None` em caso de erro.

### `TechFixAI.sql` (~1.055 linhas)

Script MySQL 8+/MariaDB, InnoDB, **não destrutivo** (`CREATE TABLE IF NOT
EXISTS`), com migrações protegidas e inserções idempotentes dos cenários
(chaveadas pelo título — rodar de novo não duplica).

Tabelas (10):

| Tabela | Papel |
| --- | --- |
| `usuario` | contas (aluno/professor), senha com hash |
| `registro_aceite_documento` | histórico de aceite de termos/privacidade |
| `cenario` | estudos de caso (título, descrição, categoria, dificuldade) |
| `acao` | investigações possíveis de cada cenário |
| `dica` | dicas progressivas (níveis 1–4) |
| `diagnostico` | diagnósticos possíveis (um correto por cenário) |
| `tentativa` | partida do aluno num cenário |
| `acao_tentativa` | investigações feitas na tentativa |
| `dica_tentativa` | dicas pedidas na tentativa |
| `resposta_diagnostico` | diagnóstico escolhido e resultado |

Cenários populados hoje (4, todos **hardware / dificuldade média**, cada um
com 4 investigações, dicas 1–4 e diagnósticos):

1. Computador desliga sozinho
2. Computador lento
3. Superaquecimento do computador
4. Computador não liga

## 6. Testes (`tests/`)

- `conftest.py` — coloca a pasta do back-end no `sys.path`, define uma chave
  JWT exclusiva de testes e expõe o `test_client` do Flask como fixture.
- `test_api.py` — **52 testes** cobrindo: sucesso e erro de cada rota, falta
  de conexão com o banco, falta de token, aluno tentando ação de professor,
  acesso a tentativa/cenário de outro usuário, dados inválidos, dica fora de
  sequência, dois diagnósticos corretos no mesmo cenário, desempenho e
  listagem do professor. Os testes mockam a conexão com
  `patch("app.get_connection", ...)` em dezenas de pontos — é o principal
  cuidado na futura refatoração do `app.py`.

## 7. Como rodar (resumo do `README_DEPENDENCIAS.md` + `setup.ps1`)

1. Pré-requisitos: Python 3 no PATH, Node (versão do `package.json`) e
   MySQL Server com o banco `techfixai` criado a partir do `TechFixAI.sql`.
2. Na raiz do projeto, no PowerShell: `.\setup.ps1` (cria `.venv` e instala
   o `Back-end/requirements.txt`) e depois `.\.venv\Scripts\Activate.ps1`.
3. Criar o `.env` na pasta `Back-end/Banco de dados/` com `JWT_SECRET_KEY`
   e as variáveis `DB_*` (o setup não cria esse arquivo).
4. Back-end: `cd "Back-end\Banco de dados"` e `python app.py`
   (padrão: 127.0.0.1:5000).
5. Front-end: `cd Front-end`, `npm install` (primeira vez) e `npm run dev`
   (padrão: localhost:5173).
6. Testes: `python -m pytest -v` na raiz, com a `.venv` ativa.

## 8. Estado atual e lacunas conhecidas

1. **O nome promete IA, mas ainda não há IA**: dicas e diagnósticos são
   textos pré-escritos no banco. O Gabriel vinha usando o ChatGPT para
   *desenvolver o código*; a integração de IA no produto (ex.: geração de
   feedback personalizado pro aluno) é um passo futuro, a decidir.
2. **Professor não cria cenário jogável pela interface** (faltam telas de
   ações/dicas/diagnósticos; a API já tem os endpoints).
3. **Conteúdo curto**: 4 cenários, todos hardware/médio. Já existem 3
   cenários novos escritos (rede/fácil, sistema operacional,
   segurança/difícil) aguardando cadastro — preparados em 27/12/2026,
   ainda fora do banco.
4. **Imagens dos cenários**: só 2 imagens de casos existem no front e os
   nomes não batem com os cenários atuais. Uma ilustração de amostra no
   estilo novo (cenário de rede) foi gerada em 27/12/2026 e aguarda
   aprovação de estilo para gerar o conjunto completo.
5. **Organização**: `app.py` com ~2.762 linhas e `SimulacaoView.vue` com
   ~1.560 linhas. O plano de refatoração do `app.py` já está montado
   (`PLANO_REFATORACAO_APP_PY.md`) e a execução foi adiada pelo Gabriel.
6. **Vitrine**: `README.md` da raiz tem 20 bytes; falta apresentar problema,
   solução, prints e como rodar tudo junto. Também falta `.gitignore`.

## 9. Próximos passos combinados (27/12/2026)

- [ ] Gabriel aprova o estilo da ilustração de amostra → gerar imagens de
      todos os cenários (4 atuais + 3 novos) e ligar no front/banco.
- [ ] Cadastrar os 3 cenários novos (rede, sistema operacional, segurança).
- [ ] Decidir o primeiro papel da IA no produto (feedback ao aluno é o
      candidato principal) e o provedor/chave de API — chave sempre no
      `.env` do back-end, com modo reserva sem IA.
- [ ] Telas do professor para ações/dicas/diagnósticos.
- [ ] `.gitignore` + README de verdade.
- [ ] Refatoração do `app.py` quando o Gabriel quiser (plano pronto).
