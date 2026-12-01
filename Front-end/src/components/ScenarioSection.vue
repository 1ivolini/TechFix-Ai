<!--
  Componente responsável pela apresentação dos estudos de caso
  disponíveis no TECHFIX AI.

  Principais responsabilidades:
  - Apresentar a lista de cenários disponíveis.
  - Exibir título, descrição, categoria e dificuldade.
  - Apresentar os estados de carregamento e erro.
  - Permitir iniciar um novo desafio.
  - Exibir informações da tentativa iniciada.
  - Permitir solicitar novamente o carregamento dos cenários.

  Os dados são recebidos por propriedades e as ações do usuário
  são comunicadas ao componente pai por meio de eventos.
-->
<script setup>
/**
 * Propriedades recebidas pelo componente.
 *
 * @property {Array<Object>} cenarios
 * Lista de estudos de caso disponíveis.
 * Valor padrão: array vazio.
 *
 * @property {boolean} carregando
 * Indica se os cenários estão sendo carregados.
 * Valor padrão: false.
 *
 * @property {string} erro
 * Mensagem de erro durante a consulta dos cenários.
 * Valor padrão: string vazia.
 *
 * @property {boolean} mostrarCenarios
 * Controla a apresentação da listagem de cenários.
 * Valor padrão: false.
 *
 * @property {Object|null} tentativa
 * Dados da tentativa iniciada pelo usuário.
 * Valor padrão: null.
 *
 * @property {boolean} iniciandoTentativa
 * Indica se uma nova tentativa está sendo criada.
 * Valor padrão: false.
 *
 * @property {string} erroTentativa
 * Mensagem de erro durante a criação de uma tentativa.
 * Valor padrão: string vazia.
 */
defineProps({
  cenarios: {
    type: Array,
    default: () => []
  },
  carregando: {
    type: Boolean,
    default: false
  },
  erro: {
    type: String,
    default: ''
  },
  mostrarCenarios: {
    type: Boolean,
    default: false
  },
    tentativa: {
    type: Object,
    default: null
  },

  iniciandoTentativa: {
    type: Boolean,
    default: false
  },

  erroTentativa: {
    type: String,
    default: ''
  }
})
/**
 * Eventos emitidos pelo componente.
 *
 * @event tentar-novamente
 * Solicita ao componente pai uma nova consulta dos cenários.
 *
 * @event iniciar-desafio
 * Solicita ao componente pai o início de uma tentativa.
 *
 * @param {number|string} cenarioId
 * Identificador do cenário selecionado pelo usuário.
 */
const emit = defineEmits([
  'tentar-novamente',
  'iniciar-desafio'
])
/**
 * Formata o nível de dificuldade de um cenário para exibição.
 *
 * Converte os valores internos dos níveis de dificuldade
 * para textos em português.
 *
 * Os níveis reconhecidos são:
 * - facil: Fácil.
 * - medio: Médio.
 * - dificil: Difícil.
 *
 * @param {string|null|undefined} dificuldade
 * Nível de dificuldade recebido do cenário.
 *
 * @returns {string} Nome formatado do nível de dificuldade
 * ou o valor original quando não houver correspondência.
 */
function formatarDificuldade(dificuldade) {
  const niveis = {
    facil: 'Fácil',
    medio: 'Médio',
    dificil: 'Difícil'
  }

  return niveis[dificuldade?.toLowerCase()] || dificuldade || 'Não informada'
}
</script>

<template>
  <!--
  Estrutura principal da seção de cenários.

  Apresenta os diferentes estados da listagem:
  - Estado inicial.
  - Carregamento.
  - Erro na consulta.
  - Ausência de cenários.
  - Lista de desafios disponíveis.
  - Resultado da tentativa.
  - Erro ao iniciar um desafio.
-->
  <section id="cenarios" class="secao-cenarios">

    <div class="secao-cabecalho">
      <div>
        <span class="sobretitulo">DESAFIOS PRÁTICOS</span>
        <h2>Escolha seu cenário</h2>
        <p>
          Investigue os problemas e descubra as possíveis causas.
        </p>
      </div>

      <span class="contador" v-if="cenarios.length">
        {{ cenarios.length }}
        {{ cenarios.length === 1 ? 'cenário' : 'cenários' }}
      </span>
    </div>

    <!-- Estado inicial -->
    <div v-if="!mostrarCenarios" class="estado-inicial">
      <div class="estado-icone">⌕</div>
      <strong>Seu próximo desafio começa aqui</strong>
      <p>
        Clique em “Explorar cenários” para visualizar os desafios disponíveis.
      </p>
    </div>

    <!-- Carregamento dos cenários -->
    <div v-else-if="carregando" class="estado-inicial">
      <div class="carregando-icone"></div>
      <strong>Preparando seus desafios...</strong>
      <p>Buscando os cenários disponíveis.</p>
    </div>

    <!-- Erro ao carregar cenários -->
    <div v-else-if="erro" class="estado-inicial estado-erro">
      <div class="estado-icone">!</div>
      <strong>Não foi possível carregar os cenários</strong>
      <p>{{ erro }}</p>

      <button
        type="button"
        class="botao-secundario"
        @click="emit('tentar-novamente')"
      >
        Tentar novamente
      </button>
    </div>

    <!-- Nenhum cenário disponível -->
    <div v-else-if="cenarios.length === 0" class="estado-inicial">
      <div class="estado-icone">⌕</div>
      <strong>Nenhum cenário disponível</strong>
      <p>Novos desafios poderão aparecer aqui quando forem cadastrados.</p>
    </div>

    <!-- Listagem dos cenários -->
    <div v-else class="lista-cenarios">

      <article
        v-for="(cenario, indice) in cenarios"
        :key="cenario.id"
        class="card-cenario"
      >
        <div class="card-topo">
          <span class="categoria">
            {{ cenario.categoria }}
          </span>

          <span class="numero-cenario">
            {{ String(indice + 1).padStart(2, '0') }}
          </span>
        </div>

        <h3>{{ cenario.titulo }}</h3>

        <p class="card-descricao">
          {{ cenario.descricao }}
        </p>

        <div class="card-rodape">
          <span class="nivel">
            <span class="nivel-ponto"></span>
            {{ formatarDificuldade(cenario.dificuldade) }}
          </span>

          <span class="tipo-desafio">
            Desafio técnico
          </span>
        </div>

        <!-- Botão para iniciar desafio -->
        <button
          type="button"
          class="botao-iniciar-desafio"
          :disabled="iniciandoTentativa"
          @click="emit('iniciar-desafio', cenario.id)"
        >
          {{
            iniciandoTentativa
              ? 'Iniciando desafio...'
              : 'Iniciar desafio'
          }}

          <span aria-hidden="true">→</span>
        </button>

      </article>

    </div>

    <!-- Resultado da tentativa -->
    <div
      v-if="tentativa"
      class="tentativa-feedback"
      role="status"
    >
      <strong>{{ tentativa.mensagem }}</strong>

      <p>
        Cenário: {{ tentativa.cenario }}
      </p>

      <small>
        Número da tentativa: {{ tentativa.tentativa_id }}
      </small>
    </div>

    <!-- Erro ao iniciar tentativa -->
    <div
      v-if="erroTentativa"
      class="tentativa-feedback tentativa-feedback-erro"
      role="alert"
    >
      {{ erroTentativa }}
    </div>

  </section>
</template>

