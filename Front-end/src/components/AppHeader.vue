/**
 * Componente responsável pelo cabeçalho principal do TECHFIX AI.
 *
 * Apresenta a identificação da aplicação e os links de navegação.
 * Também adapta as opções exibidas de acordo com o estado
 * de autenticação do usuário.
 *
 * Principais responsabilidades:
 * - Apresentar a marca e o nome do sistema.
 * - Disponibilizar a navegação para a página inicial.
 * - Exibir opções de login e cadastro para visitantes.
 * - Exibir o nome do usuário autenticado.
 * - Permitir o encerramento da sessão.
 *
 * Propriedades:
 * - nomeSistema: nome apresentado no cabeçalho.
 *
 * Integrações:
 * - Vue Router: navegação entre as páginas.
 * - useAuth: gerenciamento da autenticação.
 */
<script setup>
import { useRouter } from 'vue-router'
import { useAuth } from '../composables/useAuth.js'
/**
 * Propriedades recebidas pelo componente.
 *
 * @property {string} nomeSistema
 * Nome da aplicação apresentado no cabeçalho.
 * Valor padrão: TECHFIX AI.
 */
defineProps({
  nomeSistema: {
    type: String,
    default: 'TECHFIX AI'
  }
})

const router = useRouter()

const {
  autenticado,
  usuario,
  ehProfessor,
  encerrarSessao
} = useAuth()
/**
 * Encerra a sessão do usuário autenticado.
 *
 * Remove os dados de autenticação por meio do composable
 * useAuth e redireciona o usuário para a página de login.
 */
function sair() {
  encerrarSessao()
  router.push('/login')
}
</script>

<template>
  <header class="cabecalho">
    <div class="cabecalho-conteudo">

      <RouterLink class="marca" to="/" aria-label="TECHFIX AI - início">
        <span class="marca-icone">TF</span>

        <span class="marca-texto">
          <strong>{{ nomeSistema }}</strong>
          <small>Aprendizado em informática</small>
        </span>
      </RouterLink>

      <nav class="cabecalho-navegacao">

        <RouterLink
          to="/"
          class="navegacao-link"
          exact-active-class="rota-ativa"
        >
          Início
        </RouterLink>

        <template v-if="!autenticado">

          <RouterLink
            to="/login"
            class="navegacao-link"
          >
            Entrar
          </RouterLink>

          <RouterLink
            to="/cadastro"
            class="navegacao-link navegacao-destaque"
          >
            Criar conta
          </RouterLink>

        </template>

       <template v-else>

  <!-- Acesso exclusivo para professores -->
  <RouterLink
    v-if="ehProfessor"
    to="/professor"
    class="navegacao-link"
    active-class="rota-ativa"
  >
    Área do professor
  </RouterLink>

  <span class="usuario-saudacao">
    Olá, {{ usuario?.nome_usuario || 'Usuário' }}
  </span>

  <button
    type="button"
    class="navegacao-link navegacao-sair"
    @click="sair"
  >
    Sair
  </button>

</template>

      </nav>

    </div>
  </header>
</template>
