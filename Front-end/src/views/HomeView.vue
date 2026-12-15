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

import AppHeader from '../components/AppHeader.vue'
import HeroSection from '../components/HeroSection.vue'
import ScenarioSection from '../components/ScenarioSection.vue'
import AppFooter from '../components/AppFooter.vue'

import { useTentativas } from '../composables/useTentativas.js'
import { useCenarios } from '../composables/useCenarios.js'

const router = useRouter()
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
  try {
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
        @explorar="iniciarAprendizado"
      />

      <ScenarioSection
        :cenarios="cenarios"
        :carregando="carregando"
        :erro="erro"
        :mostrar-cenarios="mostrarCenarios"
        :tentativa="tentativa"
        :iniciando-tentativa="iniciandoTentativa"
        :erro-tentativa="erroTentativa"
        @tentar-novamente="iniciarAprendizado"
        @iniciar-desafio="iniciarDesafio"
      />

    </main>

    <AppFooter />

  </div>
</template>
