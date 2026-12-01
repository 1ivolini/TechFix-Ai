/**
 * Serviço responsável pela consulta dos estudos de caso
 * disponíveis no TECHFIX AI.
 *
 * Centraliza as requisições HTTP relacionadas à listagem
 * e à consulta individual dos cenários disponibilizados
 * pela API Flask.
 *
 * Principais responsabilidades:
 * - Consultar a lista de cenários disponíveis.
 * - Recuperar os detalhes de um cenário específico.
 * - Processar as respostas recebidas da API.
 * - Tratar erros durante as consultas.
 *
 * @module cenarioService
 */
const API_URL = import.meta.env.VITE_API_URL
/**
 * Consulta os estudos de caso disponíveis no TECHFIX AI.
 *
 * Realiza uma requisição HTTP GET ao endpoint de listagem
 * de cenários da API Flask.
 *
 * @returns {Promise<Array<Object>>} Lista de cenários
 * disponibilizados pelo backend.
 *
 * @throws {Error} Caso a consulta à API não seja concluída
 * com sucesso.
 */
export async function listarCenarios() {
  const resposta = await fetch(`${API_URL}/cenarios`)

  if (!resposta.ok) {
    throw new Error('Falha ao consultar a API.')
  }

  return await resposta.json()
}
/**
 * Consulta os detalhes de um estudo de caso específico.
 *
 * Realiza uma requisição HTTP GET ao endpoint correspondente
 * ao identificador do cenário informado.
 *
 * A resposta contém as informações básicas do cenário,
 * as ações de investigação, os níveis de dicas e as
 * alternativas de diagnóstico.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 *
 * @returns {Promise<Object>} Dados do cenário retornados
 * pela API, incluindo suas ações, dicas e diagnósticos.
 *
 * @throws {Error} Caso o cenário não possa ser consultado
 * ou ocorra uma falha na comunicação com a API.
 */
export async function consultarCenario(cenarioId) {
  const resposta = await fetch(`${API_URL}/cenarios/${cenarioId}`)

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível consultar o cenário.'
    )
  }

  return resultado
}
