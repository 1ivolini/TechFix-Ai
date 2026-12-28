/**
 * Composable responsável pelo gerenciamento das funcionalidades
 * administrativas do professor no TECHFIX AI.
 *
 * Principais responsabilidades:
 * - Consultar os cenários cadastrados pelo professor.
 * - Armazenar os cenários recuperados da API.
 * - Controlar os estados de carregamento e erro.
 * - Verificar a autenticação e o perfil do usuário.
 */

import { ref } from 'vue'

import { useAuth } from './useAuth.js'

import {
  consultarCenariosProfessor as consultarCenariosProfessorApi,
  cadastrarCenario as cadastrarCenarioApi,
  cadastrarAcao as cadastrarAcaoApi,
  cadastrarDica as cadastrarDicaApi,
  cadastrarDiagnostico as cadastrarDiagnosticoApi,
  ativarCenario as ativarCenarioApi
} from '../services/professorService.js'
// Estados do cadastro de cenários.

export function useProfessor() {
  const {
    token,
    autenticado,
    ehProfessor
  } = useAuth()

  // Estados dos cenários do professor.
  const cenarios = ref([])
  const carregandoCenarios = ref(false)
  const erroCenarios = ref('')
  const cadastrandoCenario = ref(false)
  const erroCadastroCenario = ref('')
  // Estados do cadastro de conteúdo e da ativação de cenários.
  const salvandoConteudo = ref(false)
  const erroConteudo = ref('')
  // Aviso separado quando o cadastro dá certo, mas a recarga
  // da lista falha (o sucesso não vira erro por causa disso).
  const avisoRecarga = ref('')
  /**
   * Carrega os cenários pertencentes ao professor autenticado.
   *
   * @async
   * @returns {Promise<Array>}
   */
  async function carregarCenarios() {
    erroCenarios.value = ''

    if (!autenticado.value || !token.value) {
      erroCenarios.value = 'Usuário não autenticado.'
      throw new Error(erroCenarios.value)
    }

    if (!ehProfessor.value) {
      erroCenarios.value = 'Acesso permitido apenas para professores.'
      throw new Error(erroCenarios.value)
    }

    carregandoCenarios.value = true

    try {
      const resultado = await consultarCenariosProfessorApi(token.value)

      cenarios.value = resultado.cenarios

      return resultado.cenarios

    } catch (error) {
      erroCenarios.value = error.message
      throw error

    } finally {
      carregandoCenarios.value = false
    }
  }
  /**
   * Recarrega a listagem de cenários sem transformar uma
   * falha de recarga em falha da operação já concluída.
   *
   * O cadastro/ativação já foi confirmado pela API quando
   * esta função é chamada; se a recarga falhar, o sucesso
   * é mantido, o aviso fica registrado em avisoRecarga e
   * no console, e a lista pode ser atualizada depois pelo
   * botão de atualizar. Isso evita o professor cadastrar
   * de novo (duplicando) achando que deu erro.
   */
  async function recarregarCenariosSemFalhar() {
    avisoRecarga.value = ''

    try {
      await carregarCenarios()
    } catch (error) {
      // A operação principal já deu certo: não exibir o erro
      // da recarga como se fosse erro de cadastro.
      erroCenarios.value = ''
      avisoRecarga.value =
        'O cadastro foi concluído, mas não foi possível atualizar a lista agora. Use o botão de atualizar para recarregar.'
      console.warn(
        'Cadastro concluído, mas a recarga da lista de cenários falhou:',
        error
      )
    }
  }

/**
 * Realiza o cadastro de um novo cenário.
 *
 * Verifica a autenticação e o perfil do usuário,
 * encaminha os dados para a API e atualiza a listagem.
 *
 * @param {Object} dados Informações do cenário.
 * @returns {Promise<Object>} Resultado do cadastro.
 */
async function cadastrarCenario(dados) {
  erroCadastroCenario.value = ''

  if (!autenticado.value || !token.value) {
    erroCadastroCenario.value = 'Usuário não autenticado.'
    throw new Error(erroCadastroCenario.value)
  }

  if (!ehProfessor.value) {
    erroCadastroCenario.value =
      'Acesso permitido apenas para professores.'

    throw new Error(erroCadastroCenario.value)
  }

  cadastrandoCenario.value = true

  try {
    const resultado = await cadastrarCenarioApi(
      token.value,
      dados
    )

    // Atualizar a listagem com o cenário cadastrado.
    // A recarga é best-effort: se ela falhar, o cadastro
    // continua sendo sucesso (ver recarregarCenariosSemFalhar).
    await recarregarCenariosSemFalhar()

    return resultado

  } catch (error) {
    erroCadastroCenario.value = error.message
    throw error

  } finally {
    cadastrandoCenario.value = false
  }
}


  /**
   * Verifica se o usuário autenticado pode gerenciar cenários.
   *
   * Registra a mensagem em erroConteudo e lança um erro
   * quando o usuário não está autenticado ou não é professor.
   */
  function verificarProfessor() {
    if (!autenticado.value || !token.value) {
      erroConteudo.value = 'Usuário não autenticado.'
      throw new Error(erroConteudo.value)
    }

    if (!ehProfessor.value) {
      erroConteudo.value =
        'Acesso permitido apenas para professores.'

      throw new Error(erroConteudo.value)
    }
  }

  /**
   * Executa uma operação de conteúdo de um cenário.
   *
   * Verifica a autenticação e o perfil do usuário, controla
   * os estados de salvamento e erro e atualiza a listagem
   * de cenários após o sucesso, para refletir os novos
   * totais e o status (rascunho/ativo) do cenário.
   *
   * @param {Function} operacao Chamada ao serviço do professor.
   * @returns {Promise<Object>} Resultado da operação.
   */
  async function executarOperacaoConteudo(operacao) {
    erroConteudo.value = ''

    verificarProfessor()

    salvandoConteudo.value = true

    try {
      const resultado = await operacao()

      // Atualizar a listagem com os totais/status mais recentes.
      // Best-effort: falha na recarga não apaga o sucesso da
      // operação de conteúdo/ativação já confirmada pela API.
      await recarregarCenariosSemFalhar()

      return resultado

    } catch (error) {
      erroConteudo.value = error.message
      throw error

    } finally {
      salvandoConteudo.value = false
    }
  }

  /**
   * Cadastra uma investigação em um cenário do professor.
   *
   * @param {number|string} cenarioId Identificador do cenário.
   * @param {Object} dados Descrição, resultado, relevância
   * e pontos da investigação.
   * @returns {Promise<Object>} Resultado do cadastro.
   */
  async function cadastrarAcao(cenarioId, dados) {
    return executarOperacaoConteudo(() =>
      cadastrarAcaoApi(token.value, cenarioId, dados)
    )
  }

  /**
   * Cadastra uma dica progressiva em um cenário do professor.
   *
   * @param {number|string} cenarioId Identificador do cenário.
   * @param {Object} dados Nível sequencial e texto da dica.
   * @returns {Promise<Object>} Resultado do cadastro.
   */
  async function cadastrarDica(cenarioId, dados) {
    return executarOperacaoConteudo(() =>
      cadastrarDicaApi(token.value, cenarioId, dados)
    )
  }

  /**
   * Cadastra um diagnóstico em um cenário do professor.
   *
   * @param {number|string} cenarioId Identificador do cenário.
   * @param {Object} dados Descrição, indicação de correto
   * e explicação do diagnóstico.
   * @returns {Promise<Object>} Resultado do cadastro.
   */
  async function cadastrarDiagnostico(cenarioId, dados) {
    return executarOperacaoConteudo(() =>
      cadastrarDiagnosticoApi(token.value, cenarioId, dados)
    )
  }

  /**
   * Ativa um cenário em rascunho do professor.
   *
   * Quando o conteúdo mínimo ainda está incompleto, a API
   * responde informando o que falta e o erro é repassado
   * para a tela apresentar ao professor.
   *
   * @param {number|string} cenarioId Identificador do cenário.
   * @returns {Promise<Object>} Cenário ativado.
   */
  async function ativarCenario(cenarioId) {
    return executarOperacaoConteudo(() =>
      ativarCenarioApi(token.value, cenarioId)
    )
  }

  return {
  cenarios,
  carregandoCenarios,
  erroCenarios,
  carregarCenarios,
  cadastrandoCenario,
  erroCadastroCenario,
  cadastrarCenario,
  salvandoConteudo,
  erroConteudo,
  avisoRecarga,
  cadastrarAcao,
  cadastrarDica,
  cadastrarDiagnostico,
  ativarCenario
}
}