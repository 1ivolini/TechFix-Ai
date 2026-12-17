/**
 * Composable responsável pelo gerenciamento
 * do desempenho geral dos usuários do TECHFIX AI.
 *
 * Controla os estados relacionados à pontuação geral,
 * progresso dos cenários e histórico de tentativas.
 *
 * Principais responsabilidades:
 * - Consultar o desempenho do usuário.
 * - Armazenar os dados recebidos da API.
 * - Controlar o carregamento da consulta.
 * - Gerenciar possíveis mensagens de erro.
 *
 * @module useDesempenho
 */

import { ref } from 'vue'
import { useAuth } from './useAuth.js'

import {
  consultarDesempenho as consultarDesempenhoApi
} from '../services/desempenhoService.js'

/**
 * Disponibiliza os estados e operações para
 * gerenciamento do desempenho do usuário.
 *
 * @returns {Object} Recursos de gerenciamento:
 * - desempenho: dados gerais do usuário.
 * - carregandoDesempenho: estado de carregamento.
 * - erroDesempenho: mensagem de erro.
 * - carregarDesempenho: consulta os dados na API.
 */

export function useDesempenho() {
  const { token, autenticado } = useAuth()

  // Dados do desempenho geral.
  const desempenho = ref(null)

  // Estado de carregamento.
  const carregandoDesempenho = ref(false)

  // Mensagem de erro.
  const erroDesempenho = ref('')

  /**
   * Consulta e atualiza os dados de desempenho do usuário.
   *
   * Utiliza o token JWT para realizar a consulta
   * à API Flask.
   *
   * @async
   * @returns {Promise<Object>} Dados do desempenho.
   *
   * @throws {Error} Caso ocorra uma falha na autenticação
   * ou na consulta à API.
   */

  async function carregarDesempenho() {
    erroDesempenho.value = ''

    if (!autenticado.value || !token.value) {
      erroDesempenho.value =
        'Você precisa estar autenticado para consultar seu desempenho.'

      throw new Error(erroDesempenho.value)
    }

    carregandoDesempenho.value = true

    try {
      const resultado = await consultarDesempenhoApi(
        token.value
      )

      desempenho.value = resultado

      return resultado

    } catch (error) {
      erroDesempenho.value = error.message

      throw error

    } finally {
      carregandoDesempenho.value = false
    }
  }

  return {
    desempenho,
    carregandoDesempenho,
    erroDesempenho,
    carregarDesempenho
  }
}