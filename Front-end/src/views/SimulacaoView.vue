/**
 * Tela responsável pela execução dos estudos de caso
 * e das simulações de manutenção de computadores.
 *
 * Este componente integra os dados dos cenários com as
 * funcionalidades de investigação, dicas, diagnósticos
 * e navegação entre as atividades.
 *
 * Principais responsabilidades:
 * - Carregar os dados do estudo de caso.
 * - Apresentar as informações do problema.
 * - Disponibilizar ações de investigação.
 * - Apresentar os resultados das investigações.
 * - Solicitar e exibir dicas progressivas.
 * - Apresentar alternativas de diagnóstico.
 * - Enviar respostas para avaliação.
 * - Exibir feedback e pontuação.
 * - Recuperar o histórico de uma tentativa.
 * - Controlar a navegação entre os estudos de caso.
 * - Apresentar o progresso do aluno.
 *
 * Integrações:
 * - Vue Router: controle de navegação.
 * - cenarioService: consulta dos estudos de caso.
 * - useTentativas: gerenciamento das tentativas,
 *   investigações, dicas e diagnósticos.
 *
 * @module SimulacaoView
 */
<script setup>
import {
  ref,
  computed,
  watch
} from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  consultarCenario,
  listarCenarios
} from '../services/cenarioService.js'

import { useTentativas } from '../composables/useTentativas.js'

const route = useRoute()
const router = useRouter()
/**
 * Identificadores obtidos dos parâmetros da rota.
 *
 * tentativaId: identifica a tentativa atual do usuário.
 * cenarioId: identifica o estudo de caso em execução.
 *
 * Os valores são computados para acompanhar possíveis
 * alterações nos parâmetros da navegação.
 */
const tentativaId = computed(() => route.params.tentativaId)
const cenarioId = computed(() => route.params.cenarioId)

// Gerenciamento das tentativas.
const {
  tentativa,
  iniciarTentativa,
  buscarTentativaPorCenario,
  restaurarTentativa,
  registrarAcao,
  registrandoAcao,
  acoesRegistradas,
  respostasDiagnostico,

  solicitarDica,
  dicasSolicitadas,
  carregandoDica,
  erroDica,

  diagnosticosRespondidos,
  resultadoDiagnostico,
  avaliandoDiagnostico,
  erroDiagnostico,
  avaliarDiagnostico

} = useTentativas()
/**
 * Estados e referências utilizados no gerenciamento
 * da simulação e da navegação entre os estudos de caso.
 *
 * Incluem informações do cenário atual, alternativas
 * de investigação, diagnósticos, carregamentos,
 * mensagens de erro e progresso da atividade.
 */
const carregandoProximoCaso = ref(false)
// Controlar a criação de uma nova tentativa ao refazer o desafio.
const refazendoDesafio = ref(false)
const mensagemNavegacao = ref('')
// Controlar a exibição do modal de conclusão.
const mostrarModalConclusao = ref(false)
// Verificar se existe um caso anterior no histórico.
const temCasoAnterior = ref(false)
// Dados do cenário.
const cenario = ref(null)
const acoes = ref([])
// Alternativas de diagnóstico do cenário.
const diagnosticos = ref([])


// Lista de cenários disponíveis.
const cenariosDisponiveis = ref([])

/**
 * Identifica a posição do cenário atual na lista
 * de estudos de caso disponíveis.
 *
 * @returns {number} Índice do cenário atual.
 * Retorna -1 quando o cenário não é encontrado.
 */
const indiceCasoAtual = computed(() => {
  return cenariosDisponiveis.value.findIndex(
    item => Number(item.id) === Number(cenarioId.value)
  )
})

/**
 * Determina o número sequencial do cenário atual
 * para apresentação ao usuário.
 *
 * @returns {number|null} Posição do cenário atual,
 * considerando a numeração iniciada em 1, ou null
 * quando a lista de cenários não foi carregada.
 */
const numeroCasoAtual = computed(() => {
  return indiceCasoAtual.value >= 0
    ? indiceCasoAtual.value + 1
    : null
})

/**
 * Obtém a quantidade de estudos de caso disponíveis.
 *
 * Utiliza a quantidade de cenários recuperada pela API.
 * Sem a lista, o total é desconhecido (null): nenhum
 * número é afirmado na tela e o caso atual não é
 * tratado como o último.
 *
 * @returns {number|null} Quantidade de cenários disponíveis
 * ou null quando a lista ainda não foi carregada.
 */
const totalCenarios = computed(() => {
  return cenariosDisponiveis.value.length || null
})
/**
 * Calcula o percentual de progresso do aluno
 * em relação à sequência de estudos de caso.
 *
 * O cálculo considera a posição do cenário atual
 * e a quantidade total de cenários disponíveis.
 *
 * Sem a lista de cenários, o progresso é desconhecido
 * e o percentual apresentado é zero.
 *
 * @returns {number} Percentual de progresso arredondado.
 */
// Porcentagem da posição na sequência.
const progressoCaso = computed(() => {
  if (!totalCenarios.value || !numeroCasoAtual.value) {
    return 0
  }

  return Math.round(
    (numeroCasoAtual.value / totalCenarios.value) * 100
  )
})

// Somar os pontos conquistados nas investigações.
const pontosInvestigacoes = computed(() => {
  return acoesRegistradas.value.reduce(
    (total, registro) => {
      return total + Number(registro.pontos_obtidos || 0)
    },
    0
  )
})

// Somar as penalidades das respostas incorretas e das dicas.
// Cada dica desconta 2 pontos; quando a dica restaurada não
// traz a penalidade, o valor padrão da regra é utilizado.
const penalidadesAcumuladas = computed(() => {
  const penalidadesRespostas = respostasDiagnostico.value.reduce(
    (total, resposta) => {
      return total + Number(resposta.penalidade || 0)
    },
    0
  )

  const penalidadesDicas = dicasSolicitadas.value.reduce(
    (total, dica) => {
      return total + Number(dica.penalidade ?? 2)
    },
    0
  )

  return penalidadesRespostas + penalidadesDicas
})

// Calcular a pontuação atual da tentativa.
const pontuacaoAtual = computed(() => {
  return Math.max(
    0,
    pontosInvestigacoes.value - penalidadesAcumuladas.value
  )
})
// Verificar se o aluno está no último estudo de caso.
// Sem a lista de cenários, o total é desconhecido e o
// caso atual nunca é considerado o último.
const ultimoCasoAtual = computed(() => {
  return (
    totalCenarios.value !== null &&
    indiceCasoAtual.value >= 0 &&
    indiceCasoAtual.value >= totalCenarios.value - 1
  )
})
// Estados da consulta.
const carregando = ref(false)
const erro = ref('')

// Estados das ações.
const resultadoAcao = ref(null)
const erroAcao = ref('')

// Erro ao restaurar a tentativa (estado visível na tela,
// com opção de tentar novamente ou voltar para a Home).
const erroRestauracao = ref('')
const carregandoRestauracao = ref(false)

// Trava síncrona contra duplo clique nas operações do jogo
// (investigar, pedir dica e avaliar diagnóstico): ligada
// antes de qualquer await e desligada no finally.
const operacaoEmAndamento = ref(false)

// Contador de sequência das cargas de cenário/tentativa:
// ao navegar rápido entre casos, respostas antigas são
// descartadas em vez de sobrescrever a tela atual.
let sequenciaCarga = 0

// As ações do jogo ficam bloqueadas enquanto a tentativa
// não foi restaurada com sucesso (carregando ou erro),
// para a tela não fingir que está tudo bem.
const acoesBloqueadas = computed(() => {
  return (
    carregandoRestauracao.value ||
    Boolean(erroRestauracao.value) ||
    !tentativa.value
  )
})
/**
 * Identifica a imagem ilustrativa correspondente
 * ao estudo de caso atual.
 *
 * Utiliza o título do cenário para identificar
 * qual imagem deve ser apresentada na interface.
 *
 * Normaliza o texto para facilitar a comparação,
 * removendo acentos e diferenças entre maiúsculas
 * e minúsculas.
 *
 * @returns {string|null} Caminho da imagem correspondente
 * ou null quando não houver correspondência.
 */
const imagemCenario = computed(() => {
  if (!cenario.value?.titulo) return null

  const titulo = cenario.value.titulo
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

  // 1. Computador desliga sozinho.
  if (titulo.includes('desliga sozinho')) {
    return '/images/casos/caso-computador-desliga-sozinho.png'
  }

  // 2. Computador lento.
  if (titulo.includes('computador lento')) {
    return '/images/casos/caso-computador-lento.png'
  }

  // 3. Superaquecimento do computador.
  if (titulo.includes('superaquecimento')) {
    return '/images/casos/caso-superaquecimento.png'
  }

  // 4. Computador não liga.
  if (titulo.includes('nao liga')) {
    return '/images/casos/caso-computador-nao-liga.png'
  }

  // 5. Rede: conecta no Wi-Fi, mas não abre nenhum site.
  if (titulo.includes('wi-fi') || titulo.includes('nenhum site')) {
    return '/images/casos/caso-rede-wifi.png'
  }

  // 6. Sistema operacional: atualização trava e desfaz tudo.
  if (titulo.includes('atualizacao')) {
    return '/images/casos/caso-atualizacao-trava.png'
  }

  // 7. Segurança: antivírus desligado e sites estranhos.
  if (titulo.includes('antivirus') || titulo.includes('sites estranhos')) {
    return '/images/casos/caso-seguranca-adware.png'
  }

  // Cenários anteriores, caso ainda sejam utilizados.
  if (titulo.includes('reinicia')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  if (titulo.includes('video')) {
    return '/images/casos/caso-computador-sem-video.png'
  }

  return null
})

/**
 * Carrega os dados do estudo de caso atual.
 *
 * Consulta a API Flask para recuperar as informações
 * do cenário, suas ações de investigação e alternativas
 * de diagnóstico.
 *
 * Também consulta a lista de cenários disponíveis
 * para atualizar o indicador de progresso.
 *
 * Durante o processamento, controla o estado de
 * carregamento e apresenta mensagens de erro
 * quando necessário.
 *
 * @async
 * @returns {Promise<void>} Finaliza após o processamento
 * dos dados do cenário.
 */
async function carregarCenario(sequencia = sequenciaCarga) {
  carregando.value = true
  erro.value = ''

  try {
    const resultado = await consultarCenario(cenarioId.value)

    // Resposta antiga (navegação rápida entre casos):
    // descartar para não sobrescrever a tela atual.
    if (sequencia !== sequenciaCarga) {
      return
    }

    cenario.value = resultado.cenario
    acoes.value = resultado.acoes
    diagnosticos.value = resultado.diagnosticos || []
    // Consultar a lista para atualizar o indicador de progresso.
try {
  const respostaCenarios = await listarCenarios()

  if (sequencia !== sequenciaCarga) {
    return
  }

  cenariosDisponiveis.value = Array.isArray(respostaCenarios)
    ? respostaCenarios
    : respostaCenarios.cenarios || []

} catch (erroLista) {
  console.warn(
    'Não foi possível atualizar a lista de cenários:',
    erroLista
  )
}
  } catch (error) {
    // Erro de carga antiga não apaga o estado da carga atual.
    if (sequencia !== sequenciaCarga) {
      return
    }

    console.error('Erro ao carregar cenário:', error)

    erro.value =
      error.message || 'Não foi possível carregar o cenário.'

  } finally {
    if (sequencia === sequenciaCarga) {
      carregando.value = false
    }
  }
}

/**
 * Executa uma ação de investigação escolhida pelo aluno.
 *
 * Encaminha os identificadores da tentativa e da ação
 * ao composable useTentativas, que realiza o registro
 * por meio da API Flask.
 *
 * Após a execução, apresenta o resultado da investigação,
 * sua relevância e a pontuação conquistada.
 *
 * @param {Object} acao Ação de investigação selecionada.
 * @param {number} acao.id Identificador da ação.
 *
 * @async
 * @returns {Promise<void>} Finaliza após o processamento
 * da investigação.
 */
async function investigarAcao(acao) {
  // Trava síncrona contra duplo clique e bloqueio enquanto
  // a tentativa não estiver restaurada com sucesso.
  if (operacaoEmAndamento.value || acoesBloqueadas.value) {
    return
  }
  operacaoEmAndamento.value = true

  erroAcao.value = ''
  resultadoAcao.value = null

  try {
    const resultado = await registrarAcao(
      tentativaId.value,
      acao.id
    )

    resultadoAcao.value = resultado

  } catch (error) {
    console.error('Erro ao registrar ação:', error)

    erroAcao.value =
      error.message || 'Não foi possível registrar a ação.'
  } finally {
    operacaoEmAndamento.value = false
  }
}

/**
 * Solicita a próxima dica disponível para o cenário atual.
 *
 * Verifica se existe outra operação em andamento antes
 * de solicitar a dica ao composable useTentativas.
 *
 * Após a solicitação, a dica recebida é disponibilizada
 * para apresentação na interface.
 *
 * @async
 * @returns {Promise<void>} Finaliza após o processamento
 * da solicitação.
 */
async function solicitarProximaDica() {
  // Trava síncrona contra duplo clique e bloqueio enquanto
  // a tentativa não estiver restaurada com sucesso.
  if (
    operacaoEmAndamento.value ||
    acoesBloqueadas.value ||
    carregandoDica.value ||
    registrandoAcao.value
  ) {
    return
  }
  operacaoEmAndamento.value = true

  erroDica.value = ''

  try {
    await solicitarDica(tentativaId.value)

  } catch (error) {
    console.error('Erro ao solicitar dica:', error)
  } finally {
    operacaoEmAndamento.value = false
  }
}
// Identificar o tipo de orientação de cada nível de dica.
function nomeNivelDica(nivel) {
  const niveis = {
    1: 'Geral',
    2: 'Direcionada',
    3: 'Específica',
    4: 'Evidente'
  }

  return niveis[Number(nivel)] || 'Orientação'
}
/**
 * Envia a alternativa de diagnóstico escolhida pelo aluno
 * para avaliação.
 *
 * Impede o envio de respostas quando:
 * - Outra avaliação está em andamento.
 * - A tentativa já foi concluída.
 * - A alternativa já foi respondida anteriormente.
 *
 * Após a avaliação, apresenta uma mensagem de conclusão
 * quando o diagnóstico está correto.
 *
 * Se o diagnóstico estiver incorreto, mantém a tentativa
 * aberta para que o aluno continue investigando e escolha
 * outra alternativa.
 *
 * @param {Object} diagnostico Diagnóstico selecionado.
 * @param {number} diagnostico.id Identificador do diagnóstico.
 *
 * @async
 * @returns {Promise<void>} Finaliza após o processamento
 * da avaliação.
 */
async function responderDiagnostico(diagnostico) {
  // Trava síncrona contra duplo clique e bloqueio enquanto
  // a tentativa não estiver restaurada com sucesso.
  if (
    operacaoEmAndamento.value ||
    acoesBloqueadas.value ||
    avaliandoDiagnostico.value ||
    tentativa.value?.concluida ||
    diagnosticosRespondidos.value.includes(Number(diagnostico.id))
  ) {
    return
  }
  operacaoEmAndamento.value = true

  mensagemNavegacao.value = ''

  try {
    const resultado = await avaliarDiagnostico(
      tentativaId.value,
      Number(diagnostico.id)
    )

    // Se o diagnóstico estiver correto, concluir o desafio.
    if (resultado.tentativa_concluida) {
  mensagemNavegacao.value = ''
  mostrarModalConclusao.value = true
}

  } catch (error) {
    console.error('Erro ao avaliar diagnóstico:', error)
  } finally {
    operacaoEmAndamento.value = false
  }
}
/**
 * Fecha o modal de conclusão sem sair da tela.
 *
 * Apenas oculta o modal, permitindo revisar o resultado
 * na própria simulação. As ações de refazer o desafio e
 * avançar para o próximo caso continuam disponíveis na
 * navegação da tela.
 */
function fecharModalConclusao() {
  mostrarModalConclusao.value = false
}
/**
 * Cria uma nova tentativa para refazer o cenário atual.
 *
 * A tentativa anterior permanece armazenada no banco.
 * Após a criação, a tela é atualizada utilizando
 * o identificador da nova tentativa.
 *
 * @async
 * @returns {Promise<void>}
 */
async function refazerDesafio() {
  if (refazendoDesafio.value) return

  refazendoDesafio.value = true
  mensagemNavegacao.value = ''

  try {
    // Criar uma nova tentativa para o cenário atual.
    const novaTentativa = await iniciarTentativa(
      Number(cenarioId.value)
    )

    // Abrir o mesmo cenário com o novo identificador.
    await router.replace({
      name: 'simulacao',
      params: {
        tentativaId: novaTentativa.tentativa_id,
        cenarioId: cenarioId.value
      }
    })

  } catch (error) {
    console.error(
      'Erro ao refazer o desafio:',
      error
    )

    mensagemNavegacao.value =
      error.message || 'Não foi possível refazer o desafio.'

  } finally {
    refazendoDesafio.value = false
  }
}
function atualizarDisponibilidadeCasoAnterior() {
  const rotaAnterior = router.options.history.state.back

  temCasoAnterior.value = Boolean(
    typeof rotaAnterior === 'string' &&
    router.resolve(rotaAnterior).name === 'simulacao'
  )
}

/**
 * Recupera os dados da tentativa atual.
 *
 * Utiliza o composable useTentativas para consultar
 * a API e restaurar o histórico das atividades realizadas.
 *
 * Permite que o aluno retorne a uma tentativa existente
 * sem perder as informações anteriormente registradas.
 *
 * @async
 * @returns {Promise<void>} Finaliza após a restauração
 * dos dados da tentativa.
 */
// Recuperar os dados da tentativa atual.
async function restaurarTentativaAtual(sequencia = sequenciaCarga) {
  carregandoRestauracao.value = true
  erroRestauracao.value = ''

  try {
    // Passar o cenário da URL para conferir se a tentativa
    // realmente pertence a este caso (sem misturar casos).
    const dados = await restaurarTentativa(
      tentativaId.value,
      cenarioId.value
    )

    // Resposta antiga (navegação rápida entre casos):
    // descartar para não sobrescrever a tela atual.
    if (sequencia !== sequenciaCarga) {
      return
    }

    // Reabrir o resumo caso a tentativa já esteja concluída.
    mostrarModalConclusao.value = Boolean(
      dados?.tentativa?.concluida
    )

  } catch (error) {
    if (sequencia !== sequenciaCarga) {
      return
    }

    console.error(
      'Erro ao recuperar a tentativa:',
      error
    )

    // Estado de erro visível: nada de fingir "Em andamento".
    // As ações ficam desabilitadas (acoesBloqueadas) e a tela
    // oferece tentar novamente ou voltar para a Home. Isso
    // também cobre a tentativa de outro cenário (URL manual).
    erroRestauracao.value =
      error.message ||
      'Não foi possível recuperar os dados da sua tentativa.'
    mostrarModalConclusao.value = false

  } finally {
    if (sequencia === sequenciaCarga) {
      carregandoRestauracao.value = false
    }
  }
}

/**
 * Recarrega cenário e tentativa juntos.
 *
 * Utilizado pelo botão "Tentar novamente" das telas de
 * erro: recarregar só o cenário deixaria a tentativa
 * quebrada. A nova sequência descarta respostas antigas.
 *
 * @async
 * @returns {Promise<void>}
 */
async function tentarNovamente() {
  const sequencia = ++sequenciaCarga

  await Promise.all([
    carregarCenario(sequencia),
    restaurarTentativaAtual(sequencia)
  ])
}
/**
 * Retorna ao estudo de caso visitado anteriormente.
 *
 * Verifica se existe uma rota anterior válida e se não
 * há operações em andamento que impeçam a navegação.
 *
 * Quando as condições são atendidas, utiliza o Vue Router
 * para retornar à página anterior.
 */
function irParaCasoAnterior() {
  if (
    !temCasoAnterior.value ||
    registrandoAcao.value ||
    carregandoDica.value ||
    carregandoProximoCaso.value
  ) {
    return
  }

  router.back()
}
/**
 * Observa alterações nos identificadores da tentativa
 * e do cenário presentes na rota.
 *
 * Quando ocorre uma mudança:
 * - Limpa os resultados e mensagens anteriores.
 * - Limpa as alternativas do cenário anterior.
 * - Atualiza a disponibilidade do caso anterior.
 * - Carrega os dados do novo cenário.
 * - Recupera a tentativa correspondente.
 *
 * A opção immediate permite executar o observador
 * assim que o componente é inicializado.
 */
watch(
  () => [
    route.params.tentativaId,
    route.params.cenarioId
  ],
  async () => {

  
    mostrarModalConclusao.value = false
    // Limpar os resultados da tela.
    resultadoAcao.value = null
    erroAcao.value = ''
    mensagemNavegacao.value = ''

    // Limpar os dados do cenário anterior para não misturar
    // casos enquanto o novo carrega.
    cenario.value = null
    acoes.value = []
    diagnosticos.value = []
    erroRestauracao.value = ''

    // Atualizar a disponibilidade do botão anterior.
    atualizarDisponibilidadeCasoAnterior()

    // Carregar o cenário e restaurar sua tentativa.
    // A sequência nova faz respostas de cargas anteriores
    // serem descartadas ao navegar rápido entre casos.
    const sequencia = ++sequenciaCarga

    await Promise.all([
      carregarCenario(sequencia),
      restaurarTentativaAtual(sequencia)
    ])

  },
  { immediate: true }
)
/**
 * Abre o próximo estudo de caso disponível.
 *
 * Verifica se a tentativa atual foi concluída corretamente
 * antes de permitir o avanço.
 *
 * Consulta a lista de cenários, identifica o próximo
 * estudo de caso, cria uma nova tentativa e utiliza
 * o Vue Router para abrir a atividade seguinte.
 *
 * Caso não exista outro cenário disponível, apresenta
 * uma mensagem informando que o aluno chegou ao último
 * estudo de caso.
 *
 * @async
 * @returns {Promise<void>} Finaliza após a criação
 * da nova tentativa e a navegação.
 */

async function irParaProximoCaso() {
  if (carregandoProximoCaso.value) return

  // Verificar se o diagnóstico foi concluído.
  if (!tentativa.value?.concluida) {
    mensagemNavegacao.value =
      'Conclua o diagnóstico corretamente antes de avançar.'
    return
  }

  carregandoProximoCaso.value = true
  mensagemNavegacao.value = ''

  try {
    // Consultar os cenários disponíveis.
    const resposta = await listarCenarios()

    const listaCenarios = Array.isArray(resposta)
      ? resposta
      : resposta.cenarios || []

    // Identificar a posição do cenário atual.
    const indiceAtual = listaCenarios.findIndex(
      item => Number(item.id) === Number(cenarioId.value)
    )

    if (indiceAtual === -1) {
      throw new Error(
        'Não foi possível identificar o estudo de caso atual.'
      )
    }

    // Selecionar o próximo cenário.
    const proximoCenario = listaCenarios[indiceAtual + 1]

    if (!proximoCenario) {
      mensagemNavegacao.value =
        'Você chegou ao último estudo de caso disponível!'
      return
    }

    // Verificar se já existe uma tentativa para o próximo cenário.
    const consulta = await buscarTentativaPorCenario(
      proximoCenario.id
    )

    let tentativaId

    if (consulta.tentativa) {
      // Recuperar a tentativa existente.
      tentativaId = consulta.tentativa.id

    } else {
      // Criar uma nova somente se não existir outra.
      const novaTentativa = await iniciarTentativa(
        proximoCenario.id
      )

      tentativaId = novaTentativa.tentativa_id
    }

    // Abrir o próximo estudo de caso.
    await router.push({
      name: 'simulacao',
      params: {
        tentativaId: tentativaId,
        cenarioId: proximoCenario.id
      }
    })

  } catch (error) {
    console.error(
      'Erro ao avançar para o próximo caso:',
      error
    )

    mensagemNavegacao.value =
      error.message || 'Não foi possível abrir o próximo caso.'

  } finally {
    carregandoProximoCaso.value = false
  }
}
/**
 * Finaliza a jornada e retorna ao menu principal.
 */
function concluirJornada() {
  mostrarModalConclusao.value = false
  router.push('/')
}
</script>

<template>
  <main class="simulacao-pagina">

    <div class="simulacao-conteudo">
      <!-- Navegação entre os estudos de caso -->
<!--
  Navegação principal:
  apresenta o menu, a identificação do sistema,
  o progresso e os controles entre os estudos de caso.
-->
<nav class="simulacao-navegacao">

  <div class="nav-esquerda">
    <RouterLink to="/" class="botao-voltar-menu">
      ← Voltar ao menu
    </RouterLink>
  </div>

 <div class="nav-identidade">

  <span class="nav-logo">TECHFIX AI</span>

  <span class="nav-descricao">
    Área de aprendizado
  </span>

  <div class="nav-progresso-info">
    <span v-if="totalCenarios">
      Caso {{ numeroCasoAtual }} de {{ totalCenarios }}
    </span>

    <span v-else>
      Estudo de caso
    </span>

    <strong v-if="totalCenarios">{{ progressoCaso }}%</strong>
  </div>

  <div
    class="nav-progresso-trilho"
    role="progressbar"
    :aria-valuenow="progressoCaso"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-label="totalCenarios
    ? `Caso ${numeroCasoAtual} de ${totalCenarios}`
    : 'Progresso do estudo de caso'"
  >
    <span
      class="nav-progresso-preenchimento"
      :style="{ width: `${progressoCaso}%` }"
    ></span>
  </div>

</div>

  <div class="nav-direita">

  <button
    type="button"
    class="botao-caso-anterior"
   :disabled="
  !temCasoAnterior ||
  !tentativa?.concluida ||
  carregandoProximoCaso ||
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico
"
    @click="irParaCasoAnterior"
  >
    ← Caso anterior
  </button>

  <button
    type="button"
    class="botao-proximo-caso"
   :disabled="
  !tentativa?.concluida ||
  carregandoProximoCaso ||
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico ||
  ultimoCasoAtual
"
    @click="irParaProximoCaso"
  >
    {{
      carregandoProximoCaso
        ? 'Abrindo...'
        : 'Próximo caso →'
    }}
  </button>

</div>

</nav>

<p
  v-if="mensagemNavegacao"
  class="mensagem-navegacao"
  role="status"
>
  {{ mensagemNavegacao }}
</p>
      <!-- Identificação do sistema -->
      

      <!-- Carregamento -->
      <div v-if="carregando" class="estado-pagina">
        <h1>Preparando seu desafio...</h1>
        <p>Estamos organizando as informações do estudo de caso.</p>
      </div>

      <!-- Erro ao carregar -->
      <div v-else-if="erro" class="estado-pagina">
        <h1>Não foi possível carregar o desafio.</h1>
        <p>{{ erro }}</p>

        <button
          type="button"
          class="botao-investigar"
          :disabled="carregando || carregandoRestauracao"
          @click="tentarNovamente"
        >
          Tentar novamente
        </button>

        <RouterLink to="/" class="botao-investigar">
          Voltar para a página inicial
        </RouterLink>
      </div>

      <!-- Conteúdo do cenário -->
      <template v-else-if="cenario">

        <!-- Erro ao restaurar a tentativa: ações bloqueadas -->
        <div
          v-if="erroRestauracao"
          class="resultado-acao resultado-erro"
          role="alert"
        >
          <p>{{ erroRestauracao }}</p>

          <p>
            As ações deste desafio estão bloqueadas até a
            tentativa ser carregada corretamente.
          </p>

          <button
            type="button"
            class="botao-investigar"
            :disabled="carregando || carregandoRestauracao"
            @click="tentarNovamente"
          >
            Tentar novamente
          </button>

          <RouterLink to="/" class="botao-investigar">
            Voltar para a página inicial
          </RouterLink>
        </div>

        <!--
  Apresentação do estudo de caso:
  exibe o título, a descrição, a categoria,
  a dificuldade e a imagem ilustrativa do problema.
-->
        <section class="caso-apresentacao">

          <div class="caso-texto">

            <span class="caso-selo">
              Estudo de caso
            </span>

            <span
              v-if="cenario.categoria"
              class="caso-categoria"
            >
              {{ cenario.categoria }}
            </span>

            <h1>{{ cenario.titulo }}</h1>

            <p class="caso-descricao">
              {{ cenario.descricao }}
            </p>

            <div class="caso-missao">
              <strong>Sua missão</strong>

              <p>
                Investigue as opções disponíveis e descubra
                o que pode estar causando esse problema.
              </p>
            </div>

            <span
              v-if="cenario.dificuldade"
              class="caso-dificuldade"
            >
              Nível do desafio: {{ cenario.dificuldade }}
            </span>

          </div>

          <!-- Imagem ilustrativa -->
          <div class="caso-imagem">

            <img
              v-if="imagemCenario"
              :src="imagemCenario"
              :alt="`Ilustração: ${cenario.titulo}`"
            />

            <div v-else class="caso-imagem-indisponivel">
              <span>Ilustração do desafio</span>
              <p>
                Uma imagem para este estudo de caso será adicionada em breve.
              </p>
            </div>

          </div>

        </section>
        <!-- Painel de desempenho da tentativa -->
<section
  class="painel-desempenho"
  aria-label="Desempenho da tentativa atual"
>

  <div class="painel-desempenho-cabecalho">
    <div>
      <h2>Seu desempenho</h2>
      <p>Acompanhe sua evolução durante este desafio.</p>
    </div>

    <span class="desempenho-status">
      {{
        erroRestauracao
          ? 'Tentativa não carregada'
          : carregandoRestauracao || !tentativa
            ? 'Carregando tentativa...'
            : tentativa.concluida
              ? 'Desafio concluído'
              : 'Em andamento'
      }}
    </span>
  </div>

  <div class="desempenho-lista">

    <!-- Pontuação atual -->
    <article class="desempenho-card desempenho-total">
      <span class="desempenho-icone">🏆</span>

      <div>
        <span class="desempenho-label">
          Pontuação atual
        </span>

        <strong>
          {{ pontuacaoAtual }} pts
        </strong>
      </div>
    </article>

    <!-- Pontos das investigações -->
    <article class="desempenho-card desempenho-investigacoes">
      <span class="desempenho-icone">🔎</span>

      <div>
        <span class="desempenho-label">
          Pontos das investigações
        </span>

        <strong>
          +{{ pontosInvestigacoes }} pts
        </strong>
      </div>
    </article>

    <!-- Penalidades -->
    <article class="desempenho-card desempenho-penalidades">
      <span class="desempenho-icone">⚠️</span>

      <div>
        <span class="desempenho-label">
          Penalidades
        </span>

        <strong>
          {{ penalidadesAcumuladas > 0 ? '-' : '' }}{{ penalidadesAcumuladas }} pts
        </strong>
      </div>
    </article>

    <!-- Dicas utilizadas -->
    <article class="desempenho-card desempenho-dicas">
      <span class="desempenho-icone">💡</span>

      <div>
        <span class="desempenho-label">
          Dicas utilizadas
        </span>

        <strong>
          {{ dicasSolicitadas.length }} / 4
        </strong>
      </div>
    </article>

  </div>

</section>
      <!--
  Seção de investigação:
  disponibiliza as ações que o aluno pode executar
  e apresenta os resultados obtidos.
-->
        <section class="simulacao-secao investigacao-secao">

          <div class="secao-titulo investigacao-titulo">
            <h2>Vamos investigar?</h2>

            <p>
              Escolha uma opção para começar a descobrir o que aconteceu.
            </p>
          </div>

<!--
  Seção de dicas progressivas:
  apresenta as orientações solicitadas pelo aluno
  durante a investigação do problema.
-->
<div class="investigacao-ajuda">

  <div class="investigacao-ajuda-texto">
    <strong>Precisa de uma orientação?</strong>

    <p>
      Solicite uma dica para encontrar pistas sobre o problema.
      Cada dica desconta 2 pontos da sua pontuação.
    </p>
  </div>

  <button
    type="button"
    class="botao-dica"
   :disabled="
  operacaoEmAndamento ||
  acoesBloqueadas ||
  carregandoDica ||
  registrandoAcao ||
  avaliandoDiagnostico ||
  tentativa?.concluida ||
  dicasSolicitadas.length >= 4
"
    @click="solicitarProximaDica"
  >
    <span aria-hidden="true">💡</span>

    {{
  carregandoDica
    ? 'Buscando dica...'
    : tentativa?.concluida
      ? 'Desafio concluído'
      : dicasSolicitadas.length >= 4
        ? 'Todas as dicas foram exibidas'
        : dicasSolicitadas.length
          ? 'Solicitar próxima dica'
          : 'Solicitar dica'
}}
  </button>

</div>

<!-- Erro ao solicitar dica -->
<div
  v-if="erroDica"
  class="resultado-acao resultado-erro"
  role="alert"
>
  {{ erroDica }}
</div>

<!-- Histórico de dicas progressivas -->
<div
  v-if="dicasSolicitadas.length"
  class="dicas-lista"
  aria-live="polite"
>

  <!-- Cabeçalho e progresso das orientações -->
  <div class="dicas-lista-cabecalho">

    <div>
      <h3>Suas orientações</h3>

      <p>
        Utilize as pistas para avançar na investigação.
      </p>
    </div>

    <span class="dicas-contador">
      {{ dicasSolicitadas.length }} / 4 dicas
    </span>

  </div>

  <!-- Barra de progresso -->
  <div
    class="dicas-progresso"
    role="progressbar"
    :aria-valuenow="dicasSolicitadas.length"
    aria-valuemin="0"
    aria-valuemax="4"
    aria-label="Progresso das dicas liberadas"
  >
    <span
      :style="{
        width: `${(dicasSolicitadas.length / 4) * 100}%`
      }"
    ></span>
  </div>

  <!-- Cards individuais das dicas -->
  <div class="dicas-cards">

    <article
      v-for="dica in dicasSolicitadas"
      :key="dica.nivel"
      class="dica-card"
      :class="`dica-nivel-${dica.nivel}`"
    >

      <div class="dica-cabecalho">

        <div class="dica-identificacao">

          <span class="dica-icone" aria-hidden="true">
            💡
          </span>

          <div>
            <strong>Dica {{ dica.nivel }}</strong>

            <span class="dica-tipo">
              Orientação {{ nomeNivelDica(dica.nivel) }}
            </span>
          </div>

        </div>

        <span class="dica-status">
          RECEBIDA (-{{ dica.penalidade ?? 2 }} pts)
        </span>

      </div>

      <p>{{ dica.texto }}</p>

    </article>

  </div>

</div>

          <div
            v-if="acoes.length"
            class="investigacao-lista"
          >

            <article
              v-for="acao in acoes"
              :key="acao.id"
              class="investigacao-card"
            >

              <div class="investigacao-texto">
                <h3>{{ acao.descricao }}</h3>
                <span
  v-if="acoesRegistradas.some(
    registro => Number(registro.acao_id) === Number(acao.id)
  )"
  class="investigacao-status status-realizada"
>
  ✓ Investigação realizada
</span>

<span
  v-else-if="tentativa?.concluida"
  class="investigacao-status status-finalizada"
>
  Desafio encerrado
</span>
              </div>

              <button
                type="button"
                class="botao-investigar"
                :disabled="
  operacaoEmAndamento ||
  acoesBloqueadas ||
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico ||
  carregandoProximoCaso ||
  tentativa?.concluida ||
  acoesRegistradas.some(
    registro => Number(registro.acao_id) === Number(acao.id)
  )
"
                @click="investigarAcao(acao)"
              >
                {{
  registrandoAcao
    ? 'Investigando...'
    : tentativa?.concluida
      ? 'Desafio concluído'
      : acoesRegistradas.some(
          registro => Number(registro.acao_id) === Number(acao.id)
        )
        ? 'Já investigada'
        : 'Investigar'
}}
              </button>

            </article>

          </div>

          <p v-else class="mensagem-vazia">
            Nenhuma opção de investigação está disponível neste momento.
          </p>

          <!-- Erro ao investigar -->
          <div
            v-if="erroAcao"
            class="resultado-acao resultado-erro"
            role="alert"
          >
            {{ erroAcao }}
          </div>

          <!-- Resultado da investigação -->
          <!-- Feedback da investigação -->
<div
  v-if="resultadoAcao"
  class="resultado-acao"
  :class="resultadoAcao.relevante
    ? 'resultado-acao-relevante'
    : 'resultado-acao-neutra'"
  role="status"
  aria-live="polite"
>

  <!-- Cabeçalho do resultado -->
  <div class="resultado-cabecalho">

    <div class="resultado-icone">
      {{
        resultadoAcao.relevante ? '✓' : '!'
      }}
    </div>

    <div>
      <span class="resultado-etiqueta">
        {{
          resultadoAcao.relevante
            ? 'PISTA RELEVANTE'
            : 'INVESTIGAÇÃO COMPLEMENTAR'
        }}
      </span>

      <h3>
        {{
          resultadoAcao.relevante
            ? 'Boa descoberta!'
            : 'Investigação realizada'
        }}
      </h3>
    </div>

  </div>

 
  <div class="resultado-descricao">
    <span>O que você descobriu?</span>

    <p>{{ resultadoAcao.resultado }}</p>
  </div>

 
  <p class="resultado-mensagem">
    {{
      resultadoAcao.relevante
        ? 'Essa investigação trouxe uma pista importante para identificar o problema!'
        : 'Essa investigação não ajudou diretamente a identificar o problema. Continue analisando as possibilidades!'
    }}
  </p>


  <div class="resultado-pontos">

    <span>Pontos conquistados</span>

    <strong>
      +{{ resultadoAcao.pontos_obtidos }} pontos
    </strong>

  </div>

</div>

        </section>

<!--
  Seção de diagnóstico:
  apresenta as alternativas disponíveis e permite
  o envio das respostas para avaliação.
-->
<section
  v-if="diagnosticos.length"
  class="simulacao-secao diagnostico-secao"
>
  <div class="secao-titulo diagnostico-titulo">
    <h2>Qual é o diagnóstico?</h2>

    <p>
      Com base nas suas investigações, escolha a alternativa que
      melhor explica o problema apresentado.
      É preciso realizar pelo menos 2 investigações antes de
      responder, e cada diagnóstico incorreto desconta 5 pontos.
    </p>
  </div>

  <div class="diagnostico-lista">

    <article
      v-for="diagnostico in diagnosticos"
      :key="diagnostico.id"
      class="diagnostico-card"
    >
      <div class="diagnostico-texto">
        <h3>{{ diagnostico.descricao }}</h3>
      </div>

      <button
        type="button"
        class="botao-diagnostico"
        :disabled="
  operacaoEmAndamento ||
  acoesBloqueadas ||
  avaliandoDiagnostico ||
  registrandoAcao ||
  carregandoDica ||
  tentativa?.concluida ||
  diagnosticosRespondidos.includes(Number(diagnostico.id))
"
        @click="responderDiagnostico(diagnostico)"
      >
        {{
          avaliandoDiagnostico
            ? 'Avaliando...'
            : diagnosticosRespondidos.includes(Number(diagnostico.id))
              ? 'Já respondida'
              : 'Escolher diagnóstico'
        }}
      </button>
    </article>

  </div>
</section>

<!-- Erro na avaliação -->
<div
  v-if="erroDiagnostico"
  class="resultado-acao resultado-erro"
  role="alert"
>
  {{ erroDiagnostico }}
</div>

<!--
  Seção de feedback:
  apresenta a avaliação do diagnóstico, sua explicação,
  as penalidades aplicadas e a pontuação atualizada.
-->
<div
  v-if="
  resultadoDiagnostico &&
  (!resultadoDiagnostico.tentativa_concluida || !mostrarModalConclusao)
"
  class="feedback-diagnostico"
  :class="resultadoDiagnostico.diagnostico_correto
    ? 'feedback-correto'
    : 'feedback-incorreto'"
  aria-live="polite"
>
  <p v-if="resultadoDiagnostico.tentativa_concluida">
  {{
    ultimoCasoAtual
      ? 'Você concluiu todos os estudos de caso!'
      : 'Seu desafio foi concluído. Você pode avançar para o próximo caso quando estiver pronto.'
  }}
</p>

  <p>
    <strong>Diagnóstico escolhido:</strong>
    {{ resultadoDiagnostico.diagnostico }}
  </p>

  <p>
    {{ resultadoDiagnostico.explicacao }}
  </p>

  <div class="feedback-pontuacao">
    <span>
      Pontuação atual:
    </span>

    <strong>
      {{ resultadoDiagnostico.pontuacao }} pontos
    </strong>
  </div>

  <p v-if="resultadoDiagnostico.penalidade > 0">
    Foram descontados
    {{ resultadoDiagnostico.penalidade }} pontos
    por esta resposta incorreta.
  </p>

 <p v-if="resultadoDiagnostico.tentativa_concluida">
  Seu desafio foi concluído! As investigações e as dicas foram
  bloqueadas. Clique em "Próximo caso" quando estiver pronto.
</p>

  <p v-else>
    Analise a explicação e escolha outra alternativa.
    Sua investigação continua aberta!
  </p>
</div>

      <!--
  Histórico da investigação:
  apresenta as ações que já foram realizadas
  pelo aluno durante a tentativa atual.
-->
        <section
          v-if="acoesRegistradas.length"
          class="simulacao-secao historico-secao"
        >

          <h2>Suas investigações</h2>

          <div class="historico-lista">

            <article
              v-for="(registro, indice) in acoesRegistradas"
              :key="registro.registro_id || indice"
              class="historico-item"
            >

              <span>
                {{ registro.acao }}
              </span>

              <strong>
                +{{ registro.pontos_obtidos }} pontos
              </strong>

            </article>

          </div>

        </section>

      </template>

   
    </div>

<!-- Modal de conclusão do estudo de caso -->
<div
  v-if="mostrarModalConclusao && resultadoDiagnostico?.tentativa_concluida"
  class="modal-conclusao-overlay"
>
  <section
    class="modal-conclusao"
    role="dialog"
    aria-modal="true"
    aria-labelledby="titulo-modal-conclusao"
    aria-describedby="descricao-modal-conclusao"
  >

    <!-- Botão para fechar -->
    <button
      type="button"
      class="modal-conclusao-fechar"
      aria-label="Fechar resultado"
      @click="fecharModalConclusao"
    >
      ×
    </button>

    <!-- Ícone de conclusão -->
    <div class="modal-conclusao-icone">
      ✓
    </div>

    <span class="modal-conclusao-etiqueta">
      DESAFIO CONCLUÍDO
    </span>

    <h2 id="titulo-modal-conclusao">
      Parabéns! Você conseguiu!
    </h2>

    <p
      id="descricao-modal-conclusao"
      class="modal-conclusao-descricao"
    >
      {{
        ultimoCasoAtual
          ? 'Você concluiu todos os estudos de caso do TECHFIX AI!'
          : 'Você identificou corretamente o problema. Está pronto para o próximo desafio?'
      }}
    </p>

    <!-- Diagnóstico correto -->
    <div class="modal-conclusao-diagnostico">
      <span>DIAGNÓSTICO IDENTIFICADO</span>

      <strong>
        {{ resultadoDiagnostico.diagnostico }}
      </strong>

      <p>
        {{ resultadoDiagnostico.explicacao }}
      </p>
    </div>

    <!-- Pontuação -->
    <div class="modal-conclusao-pontuacao">
      <span>Pontuação conquistada neste caso</span>

      <strong>
        {{ resultadoDiagnostico.pontuacao }} pontos
      </strong>
    </div>

    <!-- Erro durante a navegação -->
    <p
      v-if="mensagemNavegacao"
      class="modal-conclusao-erro"
      role="alert"
    >
      {{ mensagemNavegacao }}
    </p>

    <!-- Ações -->
    <div class="modal-conclusao-acoes">

      <button
        type="button"
        class="modal-botao-secundario"
        @click="fecharModalConclusao"
      >
        Revisar resultado
      </button>
      <button
  type="button"
  class="modal-botao-secundario"
  :disabled="refazendoDesafio"
  @click="refazerDesafio"
>
  {{
    refazendoDesafio
      ? 'Criando nova tentativa...'
      : '↻ Refazer desafio'
  }}
</button>
      <button
        v-if="!ultimoCasoAtual"
        type="button"
        class="modal-botao-principal"
        :disabled="carregandoProximoCaso"
        @click="irParaProximoCaso"
      >
        {{
          carregandoProximoCaso
            ? 'Abrindo próximo caso...'
            : 'Próximo caso →'
        }}
      </button>

      <button
  v-else
  type="button"
  class="modal-botao-principal"
  @click="concluirJornada"
>
  Concluir jornada
</button>

    </div>

    <p class="modal-conclusao-nota">
      Seu resultado foi registrado com sucesso.
    </p>

  </section>
</div>


  </main>
</template>