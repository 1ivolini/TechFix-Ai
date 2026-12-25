/**
 * Serviço responsável pela comunicação com as funcionalidades
 * administrativas do professor no TECHFIX AI.
 */

const API_URL = import.meta.env.VITE_API_URL

/**
 * Consulta os cenários cadastrados pelo professor autenticado.
 *
 * @param {string} token Token JWT do usuário.
 * @returns {Promise<Object>} Cenários cadastrados.
 */
export async function consultarCenariosProfessor(token) {
  if (!token) {
    throw new Error('Token de autenticação não encontrado.')
  }

  const resposta = await fetch(`${API_URL}/professor/cenarios`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`
    }
  })

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível consultar os cenários.'
    )
  }

  return resultado
}
/**
 * Cadastra um novo cenário criado pelo professor.
 *
 * @param {string} token Token JWT do professor.
 * @param {Object} dados Informações do cenário.
 * @returns {Promise<Object>} Resultado do cadastro.
 */
export async function cadastrarCenario(token, dados) {
  if (!token) {
    throw new Error('Token de autenticação não encontrado.')
  }

  const resposta = await fetch(`${API_URL}/cenarios`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify(dados)
  })

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível cadastrar o cenário.'
    )
  }

  return resultado
}