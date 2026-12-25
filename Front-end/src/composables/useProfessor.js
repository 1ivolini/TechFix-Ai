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
  cadastrarCenario as cadastrarCenarioApi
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
    await carregarCenarios()

    return resultado

  } catch (error) {
    erroCadastroCenario.value = error.message
    throw error

  } finally {
    cadastrandoCenario.value = false
  }
}

  return {
  cenarios,
  carregandoCenarios,
  erroCenarios,
  carregarCenarios,
  cadastrandoCenario,
  erroCadastroCenario,
  cadastrarCenario
}
}