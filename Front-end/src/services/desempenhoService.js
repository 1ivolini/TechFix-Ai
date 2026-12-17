/**
 * Serviço responsável pela consulta do desempenho
 * geral dos usuários do TECHFIX AI.
 *
 * Centraliza a comunicação com a API Flask para
 * recuperar a pontuação geral e o progresso
 * dos estudos de caso.
 *
 * Principais responsabilidades:
 * - Consultar a pontuação geral do usuário.
 * - Recuperar o progresso dos cenários.
 * - Recuperar a quantidade de tentativas realizadas.
 * - Recuperar a melhor pontuação por cenário.
 *
 * @module desempenhoService
 */

const API_URL = import.meta.env.VITE_API_URL

/**
 * Consulta o desempenho geral do usuário autenticado.
 *
 * Realiza uma requisição HTTP GET para a rota
 * /desempenho da API Flask.
 *
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Dados do desempenho geral
 * e das pontuações individuais dos cenários.
 *
 * @throws {Error} Caso o token não seja informado
 * ou a API retorne uma resposta de erro.
 */
export async function consultarDesempenho(token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para consultar seu desempenho.'
    )
  }

  const resposta = await fetch(`${API_URL}/desempenho`, {
    method: 'GET',
    headers: {
      'Authorization': `Bearer ${token}`
    }
  })

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível consultar o desempenho.'
    )
  }

  return resultado
}