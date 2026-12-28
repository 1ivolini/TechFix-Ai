<!--
  Tela inicial do TECHFIX AI.

  Responsável por integrar os componentes de apresentação,
  navegação e seleção dos estudos de caso.

  Principais responsabilidades:
  - Apresentar o cabeçalho da aplicação.
  - Exibir a apresentação inicial do sistema.
  - Carregar e apresentar os cenários disponíveis.
  - Gerenciar o início de novas tentativas.
  - Encaminhar o usuário para a tela de simulação.
  - Apresentar o rodapé da aplicação.

  Integrações:
  - useCenarios: gerenciamento dos estudos de caso.
  - useTentativas: gerenciamento das tentativas.
  - Vue Router: navegação entre as telas.
-->
<script setup>
import { useRouter } from 'vue-router'
import { onMounted, nextTick, ref } from 'vue'

import AppHeader from '../components/AppHeader.vue'
import HeroSection from '../components/HeroSection.vue'
import ScenarioSection from '../components/ScenarioSection.vue'
import AppFooter from '../components/AppFooter.vue'

import { useTentativas } from '../composables/useTentativas.js'
import { useCenarios } from '../composables/useCenarios.js'
import { useDesempenho } from '../composables/useDesempenho.js'
import { useAuth } from '../composables/useAuth.js'
const router = useRouter()
// Referência para localizar a seção de cenários na página.
const secaoCenarios = ref(null)
/**
 * Nome da aplicação apresentado no cabeçalho.
 *
 * @type {string}
 */
const nomeSistema = 'TECHFIX AI'
/**
 * Texto utilizado na apresentação inicial do TECHFIX AI.
 *
 * Descreve a proposta educacional da aplicação,
 * destacando os desafios interativos de montagem
 * e manutenção de computadores.
 *
 * @type {string}
 */
const descricao =
  'Desenvolva suas habilidades em montagem e manutenção de computadores por meio de desafios interativos e situações do dia a dia.'

// Gerenciamento dos cenários.
const {
  cenarios,
  carregando,
  erro,
  mostrarCenarios,
  iniciarAprendizado
} = useCenarios()

// Gerenciamento das tentativas.
const {
  tentativa,
  carregando: iniciandoTentativa,
  erro: erroTentativa,
  iniciarTentativa,
  buscarTentativaPorCenario
} = useTentativas()
// Gerenciamento do desempenho geral do aluno.
const {
  desempenho,
  carregandoDesempenho,
  erroDesempenho,
  carregarDesempenho
} = useDesempenho()

// Saber se há um aluno logado: o painel de desempenho e o
// início de um desafio exigem login; o visitante deslogado
// recebe um convite para entrar em vez de cair num erro.
const { autenticado } = useAuth()

// Trava síncrona contra duplo clique ao iniciar um desafio:
// ligada antes de qualquer await e desligada no finally,
// para não criar tentativas duplicadas.
const iniciandoDesafio = ref(false)
/**
 * Atualiza as informações de desempenho do aluno.
 *
 * Consulta a API Flask para recuperar a pontuação geral
 * e o progresso dos estudos de caso.
 *
 * @async
 * @returns {Promise<void>}
 */
async function atualizarDesempenho() {
  // Visitante deslogado não consulta desempenho: a tela
  // mostra o convite para fazer login.
  if (!autenticado.value) {
    return
  }

  try {
    await carregarDesempenho()

  } catch (error) {
    console.error(
      'Erro ao carregar desempenho:',
      error
    )
  }
}
/**
 * Formata a data e hora de uma tentativa.
 *
 * @param {string|null} data Data recebida da API.
 * @returns {string} Data formatada em português.
 */
function formatarData(data) {
  if (!data) {
    return 'Não finalizada'
  }

  const dataFormatada = new Date(data.replace(' ', 'T'))

  if (Number.isNaN(dataFormatada.getTime())) {
    return data
  }

  return new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short'
  }).format(dataFormatada)
}
/**
 * Carrega os cenários e direciona a página
 * até a seção de desafios disponíveis.
 *
 * @async
 * @returns {Promise<void>}
 */
async function explorarCenarios() {
  await iniciarAprendizado()

  // Aguardar a atualização da interface.
  await nextTick()

  // Rolar até a seção de cenários.
  secaoCenarios.value?.scrollIntoView({
    behavior: 'smooth',
    block: 'start'
  })
}
// Consultar o desempenho quando a tela inicial for aberta.
onMounted(() => {
  atualizarDesempenho()
})
/**
 * Inicia uma tentativa para o cenário selecionado.
 *
 * Utiliza o composable useTentativas para solicitar
 * a criação de uma nova tentativa ao backend.
 *
 * Após a criação, utiliza o Vue Router para encaminhar
 * o usuário à tela de simulação, enviando os identificadores
 * da tentativa e do cenário pela rota.
 *
 * Caso ocorra uma falha durante o processo, registra
 * o erro no console.
 *
 * @param {number|string} cenarioId Identificador do cenário
 * selecionado pelo usuário.
 *
 * @async
 * @returns {Promise<void>} Finaliza após a tentativa
 * ser criada e a navegação ser processada.
 */
/**
 * Inicia ou recupera uma tentativa do cenário selecionado.
 *
 * Primeiro verifica se o usuário possui uma tentativa anterior.
 * Caso exista, reutiliza seu identificador.
 * Caso contrário, solicita ao backend a criação de uma nova tentativa.
 *
 * Após identificar a tentativa, encaminha o usuário
 * para a tela de simulação.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 *
 * @async
 * @returns {Promise<void>}
 */
async function iniciarDesafio(cenarioId) {
  // Trava síncrona contra duplo clique: o segundo clique é
  // ignorado enquanto o primeiro ainda está em andamento,
  // evitando criar tentativas duplicadas. A flag também é
  // passada ao ScenarioSection para desabilitar o botão.
  if (iniciandoDesafio.value) {
    return
  }
  iniciandoDesafio.value = true

  try {
    // Deslogado, o clique num caso leva para o login em vez
    // de falhar em silêncio no console.
    if (!autenticado.value) {
      await router.push('/login')
      return
    }

    // Verificar se existe uma tentativa anterior.
    const consulta = await buscarTentativaPorCenario(cenarioId)

    let tentativaId

    if (consulta.tentativa) {
      // Reutilizar a tentativa encontrada.
      tentativaId = consulta.tentativa.id

    } else {
      // Criar uma nova tentativa somente se não existir outra.
      const novaTentativa = await iniciarTentativa(cenarioId)

      tentativaId = novaTentativa.tentativa_id
    }

    // Abrir a simulação com o identificador correto.
    await router.push({
      name: 'simulacao',
      params: {
        tentativaId: tentativaId,
        cenarioId: cenarioId
      }
    })

  } catch (error) {
    console.error('Erro ao iniciar desafio:', error)
  } finally {
    iniciandoDesafio.value = false
  }
}
</script>
<!--
  Estrutura visual da página inicial.

  Organiza:
  - AppHeader: cabeçalho principal.
  - HeroSection: apresentação do sistema.
  - ScenarioSection: listagem e seleção dos cenários.
  - AppFooter: rodapé da aplicação.
-->

<template>
  <div class="pagina">

    <AppHeader :nome-sistema="nomeSistema" />

    <main class="conteudo">

      <HeroSection
        :descricao="descricao"
        :carregando="carregando"
        @explorar="explorarCenarios"
      />
      <!-- Painel de desempenho geral do aluno -->
<section
  class="desempenho-home"
  aria-label="Meu desempenho"
>

  <div class="desempenho-home-cabecalho">
    <div>
      <span class="desempenho-home-etiqueta">
        ACOMPANHAMENTO
      </span>

      <h2>Meu desempenho</h2>

      <p>
        Acompanhe sua evolução nos estudos de caso.
      </p>
    </div>

    <button
      v-if="autenticado"
      type="button"
      class="desempenho-home-atualizar"
      :disabled="carregandoDesempenho"
      @click="atualizarDesempenho"
    >
      {{ carregandoDesempenho ? 'Atualizando...' : '↻ Atualizar' }}
    </button>
  </div>

  <!-- Visitante deslogado: convite para fazer login -->
  <div
    v-if="!autenticado"
    class="desempenho-home-estado"
  >
    <p>
      Faça login para acompanhar sua pontuação, os cenários
      concluídos e o histórico das suas tentativas.
    </p>

    <RouterLink
      to="/login"
      class="desempenho-home-atualizar"
    >
      Fazer login
    </RouterLink>
  </div>

  <!-- Carregamento -->
  <div
    v-else-if="carregandoDesempenho && !desempenho"
    class="desempenho-home-estado"
  >
    Carregando suas informações de desempenho...
  </div>

  <!-- Erro -->
  <div
    v-else-if="erroDesempenho && !desempenho"
    class="desempenho-home-estado"
    role="alert"
  >
    <p>{{ erroDesempenho }}</p>

    <button
      type="button"
      @click="atualizarDesempenho"
    >
      Tentar novamente
    </button>
  </div>

  <!-- Informações do desempenho -->
  <template v-else-if="desempenho">

    <div class="desempenho-home-indicadores">

      <!-- Pontuação geral -->
      <article class="desempenho-home-card destaque">
        <span class="desempenho-home-icone">🏆</span>

        <span>Pontuação geral</span>

        <strong>
          {{ desempenho.pontuacao_geral }} pts
        </strong>
      </article>

      <!-- Cenários concluídos -->
      <article class="desempenho-home-card">
        <span class="desempenho-home-icone">✓</span>

        <span>Cenários concluídos</span>

        <strong>
          {{ desempenho.cenarios_concluidos }}
          / {{ desempenho.total_cenarios }}
        </strong>
      </article>

      <!-- Tentativas -->
      <article class="desempenho-home-card">
        <span class="desempenho-home-icone">📋</span>

        <span>Tentativas realizadas</span>

        <strong>
          {{ desempenho.total_tentativas }}
        </strong>
      </article>

      <!-- Cenários pendentes -->
      <article class="desempenho-home-card">
        <span class="desempenho-home-icone">🎯</span>

        <span>Cenários pendentes</span>

        <strong>
          {{ desempenho.cenarios_pendentes }}
        </strong>
      </article>

    </div>

    <!-- Desempenho individual por cenário -->
    <div class="desempenho-home-cenarios">

      <div class="desempenho-home-lista-cabecalho">
        <h3>Resultado por cenário</h3>

        <span>
          {{ desempenho.cenarios.length }} desafios
        </span>
      </div>

      <article
        v-for="cenario in desempenho.cenarios"
        :key="cenario.cenario_id"
        class="desempenho-home-cenario"
      >

        <div class="desempenho-home-cenario-info">

          <div>
            <h4>{{ cenario.cenario }}</h4>

            <span
              :class="cenario.concluido
                ? 'desempenho-concluido'
                : 'desempenho-pendente'"
            >
              {{ cenario.concluido
                ? 'Desafio concluído'
                : 'Ainda não concluído'
              }}
            </span>
          </div>

          <div class="desempenho-home-cenario-pontos">
            <strong>
              {{ cenario.concluido
                ? `${cenario.melhor_pontuacao} pts`
                : '—'
              }}
            </strong>

            <span>
              Melhor pontuação
            </span>
          </div>

        </div>

        <div class="desempenho-home-cenario-rodape">
          {{ cenario.total_tentativas }}
          {{ cenario.total_tentativas === 1
            ? 'tentativa realizada'
            : 'tentativas realizadas'
          }}
        </div>

      </article>

    </div>

<!-- Histórico detalhado das tentativas -->

<!-- Histórico detalhado das tentativas -->
<details class="desempenho-home-historico">

  <!-- Cabeçalho do accordion principal -->
  <summary class="desempenho-home-historico-cabecalho">

    <div>
      <h3>Histórico de tentativas</h3>

      <p>
        Consulte os detalhes das suas atividades anteriores.
      </p>
    </div>

    <span>
      {{ desempenho.historico_tentativas?.length || 0 }}
      registros
    </span>

  </summary>

  <!-- Conteúdo do histórico -->
  <div class="desempenho-home-historico-conteudo">

    <!-- Quando não existem tentativas -->
    <p
      v-if="!desempenho.historico_tentativas?.length"
      class="desempenho-home-estado"
    >
      Você ainda não possui tentativas registradas.
    </p>

    <!-- Lista de tentativas -->
    <details
      v-for="item in desempenho.historico_tentativas"
      :key="item.tentativa_id"
      class="desempenho-home-tentativa"
    >

      <summary>
        <div class="historico-tentativa-info">

          <strong>{{ item.cenario }}</strong>

          <span>
            {{ formatarData(item.inicio) }}
          </span>

          <span
            :class="item.concluida
              ? 'desempenho-concluido'
              : 'desempenho-pendente'"
          >
            {{ item.concluida ? 'Concluída' : 'Em andamento' }}
          </span>

        </div>

        <div class="historico-tentativa-pontos">
          <strong>{{ item.pontuacao }} pts</strong>
          <span>Ver detalhes</span>
        </div>

      </summary>

      <!-- Informações detalhadas -->
      <div class="historico-tentativa-detalhes">

        <div class="historico-dados">

          <p>
            <strong>Início:</strong>
            {{ formatarData(item.inicio) }}
          </p>

          <p>
            <strong>Finalização:</strong>
            {{ formatarData(item.fim) }}
          </p>

          <p>
            <strong>Investigações:</strong>
            {{ item.total_investigacoes }}
          </p>

          <p>
            <strong>Dicas utilizadas:</strong>
            {{ item.dicas_usadas }}
          </p>

          <p>
            <strong>Penalidades:</strong>
            {{ item.total_penalidades }} pts
          </p>

          <p>
            <strong>Diagnósticos incorretos:</strong>
            {{ item.total_diagnosticos_incorretos }}
          </p>

        </div>

        <div class="historico-diagnostico">

          <h4>Diagnóstico final</h4>

          <p>
            {{ item.diagnostico_final || 'Ainda não definido.' }}
          </p>

        </div>

        <!-- Respostas dos diagnósticos -->
        <div class="historico-respostas">

          <h4>Respostas dos diagnósticos</h4>

          <p
            v-if="!item.respostas_diagnostico?.length"
            class="historico-sem-respostas"
          >
            Nenhum diagnóstico respondido nesta tentativa.
          </p>

          <article
            v-for="(resposta, index) in item.respostas_diagnostico"
            :key="resposta.diagnostico_id"
            class="historico-resposta"
          >

            <strong>
              Diagnóstico {{ index + 1 }}:
              {{ resposta.diagnostico }}
            </strong>

            <span
              :class="resposta.correto
                ? 'desempenho-concluido'
                : 'desempenho-pendente'"
            >
              {{ resposta.correto
                ? 'Resposta correta'
                : 'Resposta incorreta'
              }}
            </span>

            <small>
              Penalidade: {{ resposta.penalidade }} pts
            </small>

            <small>
              Respondido em:
              {{ formatarData(resposta.respondida_em) }}
            </small>

          </article>

        </div>

      </div>

    </details>

  </div>

</details>


  </template>

</section>
     <div ref="secaoCenarios">

  <ScenarioSection
    :cenarios="cenarios"
    :carregando="carregando"
    :erro="erro"
    :mostrar-cenarios="mostrarCenarios"
    :tentativa="tentativa"
    :iniciando-tentativa="iniciandoTentativa || iniciandoDesafio"
    :erro-tentativa="erroTentativa"
    @tentar-novamente="explorarCenarios"
    @iniciar-desafio="iniciarDesafio"
  />

</div>

    </main>

    <AppFooter />

  </div>
</template>
