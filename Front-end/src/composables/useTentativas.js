
import { ref } from 'vue'
import { useAuth } from './useAuth.js'

import {
  iniciarTentativa as iniciarTentativaApi,
  consultarTentativa as consultarTentativaApi,
  registrarAcao as registrarAcaoApi,
  solicitarDica as solicitarDicaApi,
  finalizarTentativa as finalizarTentativaApi
} from '../services/tentativaService.js'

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
  const resultadoDiagnostico = ref(null)
  const avaliandoDiagnostico = ref(false)
  const erroDiagnostico = ref('')

  const carregando = ref(false)
  const registrandoAcao = ref(false)
  const erro = ref('')

  function verificarAutenticacao() {
    if (!autenticado.value || !token.value) {
      throw new Error(
        'Você precisa estar autenticado para realizar esta operação.'
      )
    }
  }

  // Iniciar uma nova tentativa.
  async function iniciarTentativa(cenarioId) {
    erro.value = ''
    tentativa.value = null
    acoesRegistradas.value = []
    dicasSolicitadas.value = []
    diagnosticosRespondidos.value = []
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

  // Restaurar uma tentativa existente.
  async function restaurarTentativa(tentativaId) {
    erro.value = ''
    erroDica.value = ''
    erroDiagnostico.value = ''
    tentativa.value = null
    acoesRegistradas.value = []
    dicasSolicitadas.value = []
    diagnosticosRespondidos.value = []
    resultadoDiagnostico.value = null
    verificarAutenticacao()
    carregando.value = true

    try {
      const resultado = await consultarTentativaApi(
        tentativaId,
        token.value
      )

      tentativa.value = resultado.tentativa

      acoesRegistradas.value = (
        resultado.acoes_realizadas || []
      ).map(acao => ({
        acao: acao.descricao,
        relevante: acao.relevante,
        pontos_obtidos: acao.pontos_obtidos,
        realizada_em: acao.realizada_em
      }))

      dicasSolicitadas.value = (
        resultado.dicas_utilizadas || []
      )

      const respostas = resultado.respostas_diagnostico || []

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
      erro.value = error.message
      throw error

    } finally {
      carregando.value = false
    }
  }

  // Registrar uma ação.
  async function registrarAcao(tentativaId, acaoId) {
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

  // Solicitar uma dica.
  async function solicitarDica(tentativaId) {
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

  // Avaliar uma resposta de diagnóstico.
  async function avaliarDiagnostico(tentativaId, diagnosticoId) {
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

      diagnosticosRespondidos.value.push(
        Number(diagnosticoId)
      )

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
    resultadoDiagnostico,
    avaliandoDiagnostico,
    erroDiagnostico,

    iniciarTentativa,
    restaurarTentativa,
    registrarAcao,
    solicitarDica,
    avaliarDiagnostico
  }
}
