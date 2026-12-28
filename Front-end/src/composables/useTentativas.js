/**
 * Composable responsável pelo gerenciamento das tentativas
 * de estudo de caso no TECHFIX AI.
 *
 * Centraliza a comunicação com os serviços da API e controla
 * os estados relacionados às atividades realizadas pelo aluno.
 *
 * Principais responsabilidades:
 * - Iniciar novas tentativas.
 * - Recuperar tentativas existentes.
 * - Registrar ações de investigação.
 * - Gerenciar as dicas progressivas.
 * - Avaliar as respostas de diagnóstico.
 * - Atualizar a pontuação e o estado da tentativa.
 * - Manter o histórico das atividades realizadas.
 *
 * @module useTentativas
 */
import { ref } from 'vue'
import { useAuth } from './useAuth.js'

import {
  iniciarTentativa as iniciarTentativaApi,
  consultarTentativa as consultarTentativaApi,
  buscarTentativaPorCenario as buscarTentativaPorCenarioApi,
  registrarAcao as registrarAcaoApi,
  solicitarDica as solicitarDicaApi,
  finalizarTentativa as finalizarTentativaApi
} from '../services/tentativaService.js'
/**
 * Disponibiliza os estados e operações para gerenciamento
 * das tentativas de estudo de caso.
 *
 * Retorna as referências reativas utilizadas pelos componentes
 * Vue para acompanhar as investigações, dicas, diagnósticos,
 * pontuação, carregamentos e possíveis erros.
 *
 * Também disponibiliza os métodos responsáveis por iniciar,
 * restaurar e atualizar as tentativas.
 *
 * @returns {Object} Recursos de gerenciamento das tentativas:
 * - tentativa: dados da tentativa atual.
 * - acoesRegistradas: histórico de investigações.
 * - dicasSolicitadas: dicas recebidas.
 * - diagnosticosRespondidos: alternativas já respondidas.
 * - resultadoDiagnostico: resultado da última avaliação.
 * - carregando: estado de carregamento da tentativa.
 * - registrandoAcao: estado de registro das investigações.
 * - carregandoDica: estado de solicitação das dicas.
 * - avaliandoDiagnostico: estado da avaliação.
 * - erro: mensagem de erro geral.
 * - erroDica: mensagem de erro das dicas.
 * - erroDiagnostico: mensagem de erro dos diagnósticos.
 * - iniciarTentativa: inicia uma nova atividade.
 * - restaurarTentativa: recupera uma atividade existente.
 * - registrarAcao: registra uma investigação.
 * - solicitarDica: solicita uma dica.
 * - avaliarDiagnostico: avalia uma resposta.
 */
export function useTentativas() {
  const { token, autenticado } = useAuth()

  const tentativa = ref(null)
  const acoesRegistradas = ref([])

  // Controle das dicas.
  const dicasSolicitadas = ref([])
  const carregandoDica = ref(false)
  const erroDica = ref('')

  // Controle dos diagnósticos.
  const diagnosticosRespondidos = ref([])
  // Histórico das respostas e penalidades de diagnóstico.
const respostasDiagnostico = ref([])
  const resultadoDiagnostico = ref(null)
  const avaliandoDiagnostico = ref(false)
  const erroDiagnostico = ref('')

  const carregando = ref(false)
  const registrandoAcao = ref(false)
  const erro = ref('')

  // Contador de sequência das restaurações de tentativa:
  // ao navegar rápido entre casos, a resposta de uma carga
  // antiga é descartada em vez de sobrescrever a atual.
  let sequenciaRestauracao = 0
/**
 * Verifica se o usuário possui uma sessão autenticada.
 *
 * Confere a existência de um usuário autenticado e de um
 * token JWT válido antes de permitir operações na API.
 *
 * @throws {Error} Caso o usuário não esteja autenticado
 * ou não possua um token de acesso.
 */
  function verificarAutenticacao() {
    if (!autenticado.value || !token.value) {
      throw new Error(
        'Você precisa estar autenticado para realizar esta operação.'
      )
    }
  }

/**
 * Inicia uma nova tentativa de estudo de caso.
 *
 * Limpa os estados relacionados à tentativa anterior,
 * verifica a autenticação e solicita ao backend a criação
 * de uma nova tentativa para o cenário informado.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 *
 * @returns {Promise<Object>} Dados da tentativa criada pela API.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na criação da tentativa.
 */
  async function iniciarTentativa(cenarioId) {
    erro.value = ''
    tentativa.value = null
    acoesRegistradas.value = []
    dicasSolicitadas.value = []
    diagnosticosRespondidos.value = []
    respostasDiagnostico.value = []
    resultadoDiagnostico.value = null
    erroDica.value = ''
    erroDiagnostico.value = ''

    verificarAutenticacao()
    carregando.value = true

    try {
      const resultado = await iniciarTentativaApi(
        cenarioId,
        token.value
      )

      tentativa.value = resultado

      return resultado

    } catch (error) {
      erro.value = error.message
      throw error

    } finally {
      carregando.value = false
    }
  }
/**
 * Busca a tentativa mais recente do usuário em determinado cenário.
 *
 * Consulta a API para verificar se existe uma tentativa anterior.
 * Não altera os estados da atividade atual.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 *
 * @returns {Promise<Object>} Dados da tentativa encontrada
 * ou null quando não existir uma tentativa anterior.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na consulta.
 */
async function buscarTentativaPorCenario(cenarioId) {
  erro.value = ''
  carregando.value = true

  try {
    verificarAutenticacao()

    const resultado = await buscarTentativaPorCenarioApi(
      cenarioId,
      token.value
    )

    return resultado

  } catch (error) {
    erro.value = error.message
    throw error

  } finally {
    carregando.value = false
  }
}
/**
 * Recupera os dados de uma tentativa existente.
 *
 * Consulta o backend para restaurar o estado da atividade,
 * incluindo as investigações realizadas, as dicas utilizadas
 * e o histórico das respostas de diagnóstico.
 *
 * Atualiza os estados reativos para que a interface apresente
 * as informações anteriormente registradas pelo aluno.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {number|string} [cenarioIdEsperado] Cenário da URL:
 * quando informado, a tentativa restaurada precisa pertencer
 * a esse cenário, senão a restauração é recusada.
 *
 * @returns {Promise<Object>} Dados recuperados da tentativa,
 * incluindo cenário, investigações, dicas e respostas.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na recuperação dos dados.
 */
 async function restaurarTentativa(tentativaId, cenarioIdEsperado) {
  // Registrar esta carga como a mais recente; respostas de
  // cargas anteriores serão descartadas ao chegar.
  const sequenciaAtual = ++sequenciaRestauracao

  erro.value = ''
  erroDica.value = ''
  erroDiagnostico.value = ''

  tentativa.value = null
  acoesRegistradas.value = []
  dicasSolicitadas.value = []
  diagnosticosRespondidos.value = []
  respostasDiagnostico.value = []
  resultadoDiagnostico.value = null

  verificarAutenticacao()
  carregando.value = true

    try {
      const resultado = await consultarTentativaApi(
        tentativaId,
        token.value
      )

      // Navegação rápida entre casos: se uma restauração mais
      // nova já começou, esta resposta é antiga e não deve
      // sobrescrever o estado da tela atual.
      if (sequenciaAtual !== sequenciaRestauracao) {
        return resultado
      }

      if (!resultado?.tentativa) {
        throw new Error(
          'Não foi possível recuperar os dados da tentativa.'
        )
      }

      // Conferir se a tentativa pertence ao cenário da URL:
      // sem isso, uma URL montada à mão mistura a tela de um
      // caso com o progresso/pontos de outro.
      if (
        cenarioIdEsperado !== undefined &&
        cenarioIdEsperado !== null &&
        Number(resultado.tentativa.cenario_id) !==
          Number(cenarioIdEsperado)
      ) {
        throw new Error(
          'Esta tentativa pertence a outro estudo de caso. Volte para a página inicial e abra o caso pela lista de desafios.'
        )
      }

      tentativa.value = resultado.tentativa

      acoesRegistradas.value = (
  resultado.acoes_realizadas || []
).map(acao => ({
  acao_id: Number(acao.acao_id),
  acao: acao.descricao,
  relevante: acao.relevante,
  pontos_obtidos: acao.pontos_obtidos,
  realizada_em: acao.realizada_em
}))

      dicasSolicitadas.value = (
        resultado.dicas_utilizadas || []
      )

      const respostas = resultado.respostas_diagnostico || []
      // Restaurar o histórico completo das respostas.
respostasDiagnostico.value = respostas

      diagnosticosRespondidos.value = respostas.map(
        resposta => Number(resposta.diagnostico_id)
      )

      // Recuperar o feedback do diagnóstico final,
      // caso a tentativa já tenha sido concluída.
      resultadoDiagnostico.value = resultado.tentativa.concluida
        ? {
            tentativa_concluida: true,
            diagnostico_correto: resultado.tentativa.diagnostico_correto,
            diagnostico: resultado.tentativa.diagnostico,
            explicacao: resultado.tentativa.explicacao_diagnostico,
            pontuacao: resultado.tentativa.pontuacao,
            penalidade: 0
          }
        : null

      return resultado

    } catch (error) {
      // Erro de carga antiga não apaga o estado da carga atual.
      if (sequenciaAtual === sequenciaRestauracao) {
        erro.value = error.message
      }
      throw error

    } finally {
      if (sequenciaAtual === sequenciaRestauracao) {
        carregando.value = false
      }
    }
  }

/**
 * Registra uma ação de investigação realizada pelo aluno.
 *
 * Encaminha os identificadores da tentativa e da ação ao backend.
 * Após o registro bem-sucedido, adiciona o resultado ao histórico
 * de investigações da interface.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {number|string} acaoId Identificador da ação realizada.
 *
 * @returns {Promise<Object>} Resultado da investigação,
 * incluindo descrição, relevância e pontuação obtida.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou no registro da investigação.
 */
  async function registrarAcao(tentativaId, acaoId) {
    // Trava síncrona contra duplo clique: registrandoAcao é
    // ligado antes de qualquer await e desligado no finally.
    if (registrandoAcao.value) {
      throw new Error('Aguarde a investigação atual terminar.')
    }

    erro.value = ''

    verificarAutenticacao()
    registrandoAcao.value = true

    try {
      const resultado = await registrarAcaoApi(
        tentativaId,
        acaoId,
        token.value
      )

      acoesRegistradas.value.push(resultado)

      return resultado

    } catch (error) {
      erro.value = error.message
      throw error

    } finally {
      registrandoAcao.value = false
    }
  }

/**
 * Solicita a próxima dica disponível para a tentativa.
 *
 * Realiza a comunicação com o backend para obter a próxima
 * dica progressiva cadastrada para o cenário.
 *
 * Após receber a resposta, adiciona a dica à lista de dicas
 * exibidas na interface.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 *
 * @returns {Promise<Object>} Dados da dica disponibilizada,
 * incluindo seu nível e conteúdo.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na solicitação da dica.
 */
  async function solicitarDica(tentativaId) {
    // Trava síncrona contra duplo clique: carregandoDica é
    // ligado antes de qualquer await e desligado no finally.
    if (carregandoDica.value) {
      throw new Error('Aguarde a dica atual ser carregada.')
    }

    erroDica.value = ''

    carregandoDica.value = true

    try {
      verificarAutenticacao()

      const resultado = await solicitarDicaApi(
        tentativaId,
        token.value
      )

      dicasSolicitadas.value.push(resultado)

      return resultado

    } catch (error) {
      erroDica.value = error.message
      throw error

    } finally {
      carregandoDica.value = false
    }
  }

/**
 * Envia a resposta escolhida pelo aluno para avaliação.
 *
 * Encaminha os identificadores da tentativa e do diagnóstico
 * ao backend, que verifica se a alternativa está correta.
 *
 * Atualiza o histórico de respostas, o feedback apresentado
 * e o estado de conclusão da tentativa.
 *
 * Quando o diagnóstico está correto, atualiza a pontuação
 * e marca a tentativa como concluída.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {number|string} diagnosticoId Identificador do diagnóstico.
 *
 * @returns {Promise<Object>} Resultado da avaliação,
 * incluindo correção, explicação, penalidade e pontuação.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na avaliação do diagnóstico.
 */
  async function avaliarDiagnostico(tentativaId, diagnosticoId) {
    // Trava síncrona contra duplo clique: avaliandoDiagnostico
    // é ligado antes de qualquer await e desligado no finally.
    if (avaliandoDiagnostico.value) {
      throw new Error('Aguarde a avaliação atual terminar.')
    }

    erroDiagnostico.value = ''
    resultadoDiagnostico.value = null

    verificarAutenticacao()
    avaliandoDiagnostico.value = true

    try {
      const resultado = await finalizarTentativaApi(
        tentativaId,
        diagnosticoId,
        token.value
      )
      // Atualizar a lista de alternativas já respondidas.
if (!diagnosticosRespondidos.value.includes(Number(diagnosticoId))) {
  diagnosticosRespondidos.value.push(Number(diagnosticoId))
}

      // Registrar a resposta e sua penalidade no histórico local.
respostasDiagnostico.value.push({
  diagnostico_id: Number(diagnosticoId),
  diagnostico: resultado.diagnostico,
  correto: Boolean(resultado.diagnostico_correto),
  penalidade: Number(resultado.penalidade) || 0
})

      resultadoDiagnostico.value = resultado

      // Atualizar o estado da tentativa.
      tentativa.value = {
        ...tentativa.value,
        concluida: resultado.tentativa_concluida,
        pontuacao: resultado.pontuacao
      }

      return resultado

    } catch (error) {
      erroDiagnostico.value = error.message
      throw error

    } finally {
      avaliandoDiagnostico.value = false
    }
  }

 return {
    tentativa,
    acoesRegistradas,
    carregando,
    registrandoAcao,
    erro,

    dicasSolicitadas,
    carregandoDica,
    erroDica,

    diagnosticosRespondidos,
    respostasDiagnostico,
    resultadoDiagnostico,
    avaliandoDiagnostico,
    erroDiagnostico,

    iniciarTentativa,
    buscarTentativaPorCenario,
    restaurarTentativa,
    registrarAcao,
    solicitarDica,
    avaliarDiagnostico
}
}
