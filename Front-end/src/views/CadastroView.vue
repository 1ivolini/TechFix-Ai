/**
 * Tela responsável pelo cadastro de novos usuários
 * na aplicação TECHFIX AI.
 *
 * Principais responsabilidades:
 * - Coletar os dados pessoais e credenciais do usuário.
 * - Validar o preenchimento dos campos.
 * - Verificar a confirmação dos Termos de Uso.
 * - Verificar a confirmação do Aviso de Privacidade.
 * - Realizar o cadastro por meio do composable useAuth.
 * - Efetuar o login automaticamente após o cadastro.
 * - Redirecionar o usuário para a página inicial.
 * - Apresentar os documentos em janelas modais.
 *
 * @module CadastroView
 */
<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth.js'

const router = useRouter()

const {
  cadastrar,
  login,
  carregando,
  erro,
  limparErro
} = useAuth()

// O erro de autenticação é compartilhado com a tela de
// login: limpar ao abrir para não mostrar erro antigo.
onMounted(() => {
  limparErro()
})

// Dados do usuário.
const nome = ref('')
const nome_usuario = ref('')
const email = ref('')
const senha = ref('')
const confirmarSenha = ref('')

// Estados do cadastro.
const mensagemSucesso = ref('')
const erroValidacao = ref('')
const erroLoginAutomatico = ref('')
const autenticandoAposCadastro = ref(false)
const redirecionando = ref(false)

// Confirmação dos documentos.
const aceitouTermos = ref(false)
const confirmouAvisoPrivacidade = ref(false)

// Documento atualmente aberto no modal.
const documentoAberto = ref(null)
/**
 * Armazena os conteúdos preliminares dos documentos
 * apresentados durante o cadastro.
 *
 * Contém:
 * - termos: conteúdo dos Termos de Uso.
 * - privacidade: conteúdo do Aviso de Privacidade.
 *
 * Cada documento possui título, versão e seções
 * compostas por títulos e parágrafos.
 *
 * Os conteúdos são utilizados na apresentação dos
 * documentos ao usuário por meio de um modal.
 */
const documentos = {
  termos: {
    titulo: 'Termos de Uso',
    versao: 'rascunho-1',
    secoes: [
      {
        titulo: '1. Sobre o TECHFIX AI',
        paragrafos: [
          'O TECHFIX AI é uma plataforma educacional voltada ao aprendizado de montagem e manutenção de computadores, utilizando estudos de caso, desafios e atividades interativas.'
        ]
      },
      {
        titulo: '2. Cadastro e utilização da conta',
        paragrafos: [
          'Para utilizar as funcionalidades que exigem identificação, o usuário deverá fornecer as informações solicitadas durante o cadastro.',
          'O usuário deverá manter suas credenciais de acesso protegidas e utilizar sua conta de maneira adequada.'
        ]
      },
      {
        titulo: '3. Finalidade educacional',
        paragrafos: [
          'A plataforma disponibiliza atividades educacionais para estimular o aprendizado e o desenvolvimento de habilidades na área de informática.',
          'As atividades envolvendo equipamentos físicos devem seguir orientações de segurança e contar com supervisão adequada quando necessário.'
        ]
      },
      {
        titulo: '4. Uso responsável',
        paragrafos: [
          'O usuário deverá utilizar a plataforma de maneira respeitosa, sem tentar comprometer seu funcionamento, acessar informações de terceiros ou utilizar indevidamente suas funcionalidades.'
        ]
      },
      {
        titulo: '5. Atualizações da plataforma',
        paragrafos: [
          'As funcionalidades e os conteúdos do TECHFIX AI poderão ser modificados durante o desenvolvimento do projeto. Os documentos também poderão ser atualizados conforme a evolução da plataforma.'
        ]
      },
      {
        titulo: '6. Situação do projeto',
        paragrafos: [
          'O TECHFIX AI encontra-se em desenvolvimento acadêmico. Este documento é uma versão preliminar, destinada à avaliação e aos testes do projeto, e poderá ser revisado antes de uma eventual disponibilização pública.'
        ]
      }
    ]
  },

  privacidade: {
    titulo: 'Aviso de Privacidade',
    versao: 'rascunho-1',
    secoes: [
      {
        titulo: '1. Apresentação',
        paragrafos: [
          'O TECHFIX AI é um projeto de plataforma educacional voltado ao aprendizado de montagem e manutenção de computadores.',
          'Este aviso apresenta as informações sobre os dados utilizados pelo sistema, suas finalidades e as medidas de proteção consideradas durante o desenvolvimento.'
        ]
      },
      {
        titulo: '2. Quais informações são utilizadas?',
        paragrafos: [
          'Dados de cadastro: nome completo, nome de usuário, endereço de e-mail, senha armazenada em formato de hash e tipo de usuário.',
          'Dados das atividades: cenários acessados, início e conclusão das tentativas, diagnósticos selecionados, pontuações obtidas, ações realizadas e dicas utilizadas.',
          'Registros dos documentos: identificação do usuário, tipo e versão do documento confirmado e data e horário do registro.'
        ]
      },
      {
        titulo: '3. Para quais finalidades?',
        paragrafos: [
          'As informações são utilizadas para permitir a criação e identificação das contas, autenticar os usuários, registrar o desempenho nas atividades, acompanhar o progresso educacional e manter o histórico das ações e dicas utilizadas.',
          'Os registros dos documentos permitem identificar quais versões foram apresentadas e confirmadas durante o cadastro.'
        ]
      },
      {
        titulo: '4. Armazenamento e segurança',
        paragrafos: [
          'Durante o desenvolvimento, as informações são armazenadas em um banco de dados MySQL.',
          'As senhas são armazenadas por meio de hash, e o sistema utiliza mecanismos de autenticação e configurações de ambiente para proteger informações sensíveis.',
          'Essas medidas fazem parte da estrutura atual do projeto e poderão ser ampliadas conforme sua evolução.'
        ]
      },
      {
        titulo: '5. Compartilhamento de informações',
        paragrafos: [
          'Na etapa atual, o TECHFIX AI está em desenvolvimento e testes locais, sem disponibilização pública para outros usuários.',
          'Ainda não existe integração implementada com serviços externos de inteligência artificial para análise de perfis ou recomendações personalizadas.',
          'Caso sejam adotados serviços externos ou ferramentas de terceiros, suas condições de utilização e o eventual compartilhamento de dados deverão ser avaliados antes da disponibilização pública.'
        ]
      },
      {
        titulo: '6. Período de armazenamento',
        paragrafos: [
          'Na fase atual, as informações utilizadas nos testes permanecem armazenadas no banco de dados local do projeto.',
          'O prazo definitivo de retenção e os procedimentos de exclusão de contas e registros ainda serão definidos antes de uma eventual disponibilização pública.'
        ]
      },
      {
        titulo: '7. Direitos dos titulares',
        paragrafos: [
          'Os titulares possuem direitos relacionados aos seus dados pessoais, incluindo confirmação da existência de tratamento, acesso, correção e, nas hipóteses aplicáveis, eliminação, anonimização ou bloqueio de informações.',
          'Os procedimentos para o exercício desses direitos e o canal de atendimento serão definidos antes da abertura da plataforma ao público.'
        ]
      },
      {
        titulo: '8. Proteção de crianças e adolescentes',
        paragrafos: [
          'O TECHFIX AI possui finalidade educacional e poderá futuramente ser utilizado por estudantes, incluindo crianças e adolescentes.',
          'Uma eventual disponibilização pública deverá considerar as proteções específicas aplicáveis a esse público, observando seu melhor interesse e adotando medidas adequadas de transparência e segurança.'
        ]
      },
      {
        titulo: '9. Alterações neste aviso',
        paragrafos: [
          'Este Aviso de Privacidade poderá ser atualizado conforme novas funcionalidades sejam implementadas ou mudanças ocorram nas práticas de tratamento de dados da plataforma.',
          'As atualizações deverão apresentar a identificação da versão correspondente.'
        ]
      },
      {
        titulo: '10. Contato',
        paragrafos: [
          'O canal oficial para dúvidas e solicitações relacionadas à privacidade será definido antes da disponibilização pública do TECHFIX AI.'
        ]
      }
    ]
  }
}

let timerRedirecionamento = null

/**
 * Abre o documento selecionado pelo usuário.
 *
 * Atualiza o estado documentoAberto com o tipo de documento
 * solicitado, permitindo sua apresentação no modal.
 *
 * @param {'termos'|'privacidade'} tipo Identificador do documento.
 */
function abrirDocumento(tipo) {
  documentoAberto.value = tipo
}
/**
 * Fecha o modal de apresentação dos documentos.
 *
 * Limpa o estado documentoAberto para indicar que
 * nenhum documento está atualmente selecionado.
 */
function fecharDocumento() {
  documentoAberto.value = null
}
/**
 * Executa o processo de cadastro de um novo usuário.
 *
 * Antes de enviar os dados, verifica se os documentos foram
 * confirmados e se as senhas informadas coincidem.
 *
 * Após o cadastro bem-sucedido:
 * - Apresenta a mensagem de sucesso.
 * - Realiza o login automaticamente.
 * - Redireciona o usuário para a página inicial.
 *
 * Caso o cadastro seja concluído, mas o login automático falhe,
 * apresenta uma orientação para que o usuário entre manualmente.
 *
 * Controla os estados de validação, carregamento,
 * autenticação e redirecionamento.
 *
 * @async
 * @returns {Promise<void>} Finaliza após o processamento
 * do cadastro e das etapas seguintes.
 */
async function enviarCadastro() {
  limparErro()

  mensagemSucesso.value = ''
  erroValidacao.value = ''
  erroLoginAutomatico.value = ''
  autenticandoAposCadastro.value = false
  redirecionando.value = false


 // Verificar a confirmação dos dois documentos.
if (
  !aceitouTermos.value ||
  !confirmouAvisoPrivacidade.value
) {
  erroValidacao.value =
    'Você precisa aceitar os Termos de Uso e confirmar a leitura do Aviso de Privacidade.'

  return
}

  // Verificar se as senhas coincidem.
  if (senha.value !== confirmarSenha.value) {
    erroValidacao.value = 'As senhas não coincidem.'
    return
  }

  const credenciais = {
    nome_usuario: nome_usuario.value.trim(),
    senha: senha.value
  }

  try {
    // Primeiro: cadastrar o usuário.
    const resultado = await cadastrar({
  nome: nome.value.trim(),
  ...credenciais,
  email: email.value.trim(),

  aceitou_termos: aceitouTermos.value,
  confirmou_aviso_privacidade: confirmouAvisoPrivacidade.value
})

    mensagemSucesso.value =
      resultado.mensagem || 'Cadastro realizado com sucesso!'

    // Segundo: realizar o login automaticamente.
    autenticandoAposCadastro.value = true

    try {
      await login(credenciais)

      autenticandoAposCadastro.value = false
      redirecionando.value = true

      // Terceiro: redirecionar para o menu principal.
      timerRedirecionamento = window.setTimeout(() => {
        router.replace('/')
      }, 1500)

    } catch (loginError) {
      console.error('Erro no login automático:', loginError)

      autenticandoAposCadastro.value = false

      erroLoginAutomatico.value =
        'Sua conta foi criada, mas não foi possível realizar o acesso automático. Entre utilizando suas credenciais.'
    }

  } catch (error) {
    console.error('Erro ao cadastrar usuário:', error)
  }
}

// Limpar o temporizador caso o componente seja desmontado.
onUnmounted(() => {
  if (timerRedirecionamento !== null) {
    clearTimeout(timerRedirecionamento)
  }
})
</script>

<template>
  <main class="login-layout">

    <!-- Painel de identidade visual -->
    <section class="login-visual">

      <div class="login-marca">
        <div class="login-marca-icone">TF</div>

        <div class="login-marca-texto">
          <strong>TECHFIX <span>AI</span></strong>
          <small>Aprendizado em informática</small>
        </div>
      </div>

      <div class="login-apresentacao">
        <span class="login-etiqueta">COMECE SUA JORNADA</span>

        <h1>
          Conhecimento.
          <span>Prática.</span>
          Evolução.
        </h1>

        <p>
          Crie sua conta e desenvolva suas habilidades
          em montagem e manutenção de computadores.
        </p>

        <div class="login-ilustracao" aria-hidden="true">
          <svg
            viewBox="0 0 220 160"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <rect
              x="60" y="15"
              width="100" height="105"
              rx="10"
              stroke="#60A5FA"
              stroke-width="3"
            />

            <rect
              x="70" y="25"
              width="80" height="85"
              rx="5"
              fill="#1E3A6D"
            />

            <rect
              x="88" y="43"
              width="44" height="44"
              rx="8"
              stroke="#38BDF8"
              stroke-width="3"
            />

            <path
              d="M110 51V79M96 65H124"
              stroke="#60A5FA"
              stroke-width="3"
              stroke-linecap="round"
            />

            <path
              d="M45 135H175L160 120H60L45 135Z"
              fill="#2563EB"
              stroke="#60A5FA"
              stroke-width="2"
            />
          </svg>
        </div>
      </div>

      <div class="login-assinatura">
        Aprender, investigar e evoluir.
      </div>

    </section>

    <!-- Área de cadastro -->
    <section class="login-area">

      <div class="login-card cadastro-card">

        <!-- Formulário exibido antes do cadastro -->
        <template v-if="!mensagemSucesso">

          <div class="login-cabecalho">
            <span class="login-etiqueta-clara">
              CRIAR CONTA
            </span>

            <h2>Crie sua conta!</h2>

            <p>
              Preencha seus dados para começar a utilizar
              o TECHFIX AI.
            </p>
          </div>

          <form @submit.prevent="enviarCadastro">

            <div class="login-campo">
              <label for="nome">Nome completo</label>

              <input
                id="nome"
                v-model="nome"
                type="text"
                placeholder="Digite seu nome completo"
                maxlength="100"
                autocomplete="name"
                required
                @input="limparErro"
              />
            </div>

            <div class="login-campo">
              <label for="nome_usuario">Nome de usuário</label>

              <input
                id="nome_usuario"
                v-model="nome_usuario"
                type="text"
                placeholder="Escolha um nome de usuário"
                minlength="3"
                maxlength="50"
                autocomplete="username"
                required
                @input="limparErro"
              />
            </div>

            <div class="login-campo">
              <label for="email">E-mail</label>

              <input
                id="email"
                v-model="email"
                type="email"
                placeholder="Digite seu e-mail"
                maxlength="150"
                autocomplete="email"
                required
                @input="limparErro"
              />
            </div>

            <div class="login-campo">
              <label for="senha">Senha</label>

              <input
                id="senha"
                v-model="senha"
                type="password"
                placeholder="Mínimo de 8 caracteres"
                minlength="8"
                autocomplete="new-password"
                required
                @input="limparErro"
              />
            </div>

            <div class="login-campo">
              <label for="confirmarSenha">Confirmar senha</label>

              <input
                id="confirmarSenha"
                v-model="confirmarSenha"
                type="password"
                placeholder="Digite sua senha novamente"
                minlength="8"
                autocomplete="new-password"
                required
              />
            </div>

            <!-- Aceite dos termos -->
           
<!-- Confirmação dos documentos -->
<div class="cadastro-termos">

  <!-- Termos de Uso -->
  <div class="cadastro-termos-item">

    <input
      id="aceitouTermos"
      v-model="aceitouTermos"
      type="checkbox"
      required
      @change="erroValidacao = ''"
    />

    <div class="cadastro-termos-texto">

      <label for="aceitouTermos">
        Li e aceito os Termos de Uso do TECHFIX AI.
      </label>

      <button
        type="button"
        class="cadastro-termos-link"
        @click="abrirDocumento('termos')"
      >
        Consultar Termos de Uso
      </button>

    </div>

  </div>

  <!-- Aviso de Privacidade -->
  <div class="cadastro-termos-item">

    <input
      id="confirmouAvisoPrivacidade"
      v-model="confirmouAvisoPrivacidade"
      type="checkbox"
      required
      @change="erroValidacao = ''"
    />

    <div class="cadastro-termos-texto">

      <label for="confirmouAvisoPrivacidade">
        Li e estou ciente do Aviso de Privacidade.
      </label>

      <button
        type="button"
        class="cadastro-termos-link"
        @click="abrirDocumento('privacidade')"
      >
        Consultar Aviso de Privacidade
      </button>

    </div>

  </div>

</div>

            <!-- Mensagens de erro -->
            <p
              v-if="erro || erroValidacao"
              class="login-erro"
              role="alert"
            >
              {{ erro || erroValidacao }}
            </p>

            <!-- Botão de cadastro -->
            <button
              type="submit"
              class="login-botao"
              :disabled="carregando"
            >
              <span
                v-if="carregando"
                class="login-spinner"
              ></span>

              {{ carregando ? 'Cadastrando...' : 'Criar minha conta' }}

              <span v-if="!carregando">→</span>
            </button>

          </form>

          <!-- Janela de Termos de Uso e Privacidade -->
          
<!-- Janela de documentos -->
<div
  v-if="documentoAberto"
  class="cadastro-modal-overlay"
  @click.self="fecharDocumento"
>

  <section
    class="cadastro-modal"
    role="dialog"
    aria-modal="true"
    aria-labelledby="tituloDocumento"
  >

    <!-- Cabeçalho -->
    <header class="cadastro-modal-cabecalho">

      <div>

        <span class="login-etiqueta-clara">
          TECHFIX AI
        </span>

        <h2 id="tituloDocumento">
          {{ documentos[documentoAberto].titulo }}
        </h2>

        <small>
          Versão {{ documentos[documentoAberto].versao }}
        </small>

      </div>

      <button
        type="button"
        class="cadastro-modal-fechar"
        aria-label="Fechar documento"
        @click="fecharDocumento"
      >
        ×
      </button>

    </header>

    <!-- Conteúdo -->
    <div class="cadastro-modal-conteudo">

      <div class="cadastro-termos-aviso">
        Documento preliminar elaborado para fins acadêmicos.
        Seu conteúdo poderá ser revisado antes de uma futura
        disponibilização pública.
      </div>

      <section
        v-for="secao in documentos[documentoAberto].secoes"
        :key="secao.titulo"
      >

        <h3>{{ secao.titulo }}</h3>

        <p
          v-for="(paragrafo, indice) in secao.paragrafos"
          :key="indice"
        >
          {{ paragrafo }}
        </p>

      </section>

    </div>

    <!-- Rodapé -->
    <footer class="cadastro-modal-rodape">

      <button
        type="button"
        class="cadastro-modal-botao"
        @click="fecharDocumento"
      >
        Entendi
      </button>

    </footer>

  </section>

</div>

          <div class="login-divisor">
            <span>TECHFIX AI</span>
          </div>

          <div class="login-navegacao">

            <RouterLink to="/" class="login-voltar">
              ← Página inicial
            </RouterLink>

            <RouterLink to="/login" class="login-cadastro-link">
              Já possui uma conta? Entrar
            </RouterLink>

          </div>

          <p class="login-rodape">
            Aprenda, pratique e evolua no seu ritmo.
          </p>

        </template>

        <!-- Tela exibida após o cadastro -->
        <div
          v-else
          class="cadastro-sucesso"
          role="status"
        >

          <div class="cadastro-sucesso-icone">
            ✓
          </div>

          <span class="login-etiqueta-clara">
            CADASTRO CONCLUÍDO
          </span>

          <h3>Cadastro realizado com sucesso!</h3>

          <p v-if="autenticandoAposCadastro">
            Estamos autenticando sua conta...
          </p>

          <p v-else-if="redirecionando">
            Seu acesso foi confirmado! Você será direcionado
            ao menu principal do TECHFIX AI.
          </p>

          <template v-else-if="erroLoginAutomatico">

            <p>
              Sua conta foi criada, mas o acesso automático
              não pôde ser concluído.
            </p>

            <p class="login-erro">
              {{ erroLoginAutomatico }}
            </p>

            <RouterLink
              to="/login"
              class="login-botao cadastro-link"
            >
              Acessar minha conta →
            </RouterLink>

          </template>

        </div>

      </div>

    </section>

  </main>
</template>
