/**
 * Composable responsável pelo gerenciamento dos estudos de caso
 * disponíveis no TECHFIX AI.
 *
 * Este módulo centraliza o carregamento dos cenários e os estados
 * utilizados para controlar sua apresentação na interface.
 *
 * Principais responsabilidades:
 * - Armazenar a lista de cenários disponíveis.
 * - Controlar o estado de carregamento.
 * - Armazenar mensagens de erro.
 * - Controlar a exibição dos estudos de caso.
 * - Consultar os cenários por meio do serviço da API.
 *
 * @module useCenarios
 */

import { ref } from 'vue'
import { listarCenarios } from '../services/cenarioService.js'

/**
 * Disponibiliza os estados e operações necessários para
 * gerenciar os estudos de caso na aplicação.
 *
 * @returns {Object} Recursos para gerenciamento dos cenários.
 * @returns {import('vue').Ref<Array>} returns.cenarios
 * Lista de estudos de caso recuperados da API.
 * @returns {import('vue').Ref<boolean>} returns.carregando
 * Indica se os cenários estão sendo carregados.
 * @returns {import('vue').Ref<string>} returns.erro
 * Mensagem de erro durante a consulta dos cenários.
 * @returns {import('vue').Ref<boolean>} returns.mostrarCenarios
 * Controla a exibição da lista de cenários.
 * @returns {Function} returns.iniciarAprendizado
 * Inicia o processo de carregamento dos cenários.
 */
export function useCenarios() {
  const cenarios = ref([])
  const carregando = ref(false)
  const erro = ref('')
  const mostrarCenarios = ref(false)

  /**
   * Inicia o carregamento dos estudos de caso.
   *
   * Atualiza os estados da interface e solicita ao serviço
   * da API a lista de cenários disponíveis.
   *
   * Caso ocorra um erro durante a consulta, registra a falha
   * no console e disponibiliza uma mensagem para a interface.
   *
   * @returns {Promise<void>} Finaliza após o processamento
   * da consulta dos cenários.
   */
  async function iniciarAprendizado() {
    carregando.value = true
    erro.value = ''
    mostrarCenarios.value = true

    try {
      cenarios.value = await listarCenarios()
    } catch (error) {
      console.error('Erro ao buscar cenários:', error)

      erro.value =
        'Não foi possível carregar os cenários. Verifique se a API está funcionando.'
    } finally {
      carregando.value = false
    }
  }

  return {
    cenarios,
    carregando,
    erro,
    mostrarCenarios,
    iniciarAprendizado
  }
}