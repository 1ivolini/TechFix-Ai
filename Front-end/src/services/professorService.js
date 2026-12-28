/**
 * Serviço responsável pela comunicação com as funcionalidades
 * administrativas do professor no TECHFIX AI.
 */

import {
  requisitarApi,
  lerResultado,
  lancarErroApi
} from './apiHelper.js'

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

  const resposta = await requisitarApi(`/professor/cenarios`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`
    }
  })

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível consultar os cenários.')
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

  const resposta = await requisitarApi(`/cenarios`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify(dados)
  })

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível cadastrar o cenário.')
  }

  return resultado
}

/**
 * Envia uma requisição autenticada de cadastro de conteúdo
 * de um cenário do professor (investigação, dica ou
 * diagnóstico) e trata a resposta da API.
 *
 * @param {string} token Token JWT do professor.
 * @param {string} caminho Caminho do endpoint na API.
 * @param {Object} dados Informações enviadas ao backend.
 * @param {string} mensagemErro Mensagem utilizada quando
 * a API não informa o motivo do erro.
 * @returns {Promise<Object>} Resultado do cadastro.
 */
async function cadastrarConteudoCenario(
  token,
  caminho,
  dados,
  mensagemErro
) {
  if (!token) {
    throw new Error('Token de autenticação não encontrado.')
  }

  const resposta = await requisitarApi(`${caminho}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + token
    },
    body: JSON.stringify(dados)
  })

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, mensagemErro)
  }

  return resultado
}

/**
 * Cadastra uma investigação em um cenário do professor.
 *
 * @param {string} token Token JWT do professor.
 * @param {number|string} cenarioId Identificador do cenário.
 * @param {Object} dados Informações da investigação.
 * @param {string} dados.descricao Descrição da investigação.
 * @param {string} dados.resultado Resultado apresentado ao aluno.
 * @param {boolean} dados.relevante Indica se é uma pista relevante.
 * @param {number} dados.pontos Pontos concedidos (zero se irrelevante).
 * @returns {Promise<Object>} Resultado do cadastro.
 */
export async function cadastrarAcao(token, cenarioId, dados) {
  return cadastrarConteudoCenario(
    token,
    `/cenarios/${cenarioId}/acoes`,
    dados,
    'Não foi possível cadastrar a investigação.'
  )
}

/**
 * Cadastra uma dica progressiva em um cenário do professor.
 *
 * O nível deve ser o próximo da sequência do cenário
 * (total de dicas cadastradas + 1).
 *
 * @param {string} token Token JWT do professor.
 * @param {number|string} cenarioId Identificador do cenário.
 * @param {Object} dados Informações da dica.
 * @param {number} dados.nivel Nível sequencial da dica.
 * @param {string} dados.texto Texto da dica.
 * @returns {Promise<Object>} Resultado do cadastro.
 */
export async function cadastrarDica(token, cenarioId, dados) {
  return cadastrarConteudoCenario(
    token,
    `/cenarios/${cenarioId}/dicas`,
    dados,
    'Não foi possível cadastrar a dica.'
  )
}

/**
 * Cadastra um diagnóstico em um cenário do professor.
 *
 * Cada cenário pode possuir somente um diagnóstico correto.
 *
 * @param {string} token Token JWT do professor.
 * @param {number|string} cenarioId Identificador do cenário.
 * @param {Object} dados Informações do diagnóstico.
 * @param {string} dados.descricao Descrição da alternativa.
 * @param {boolean} dados.correto Indica se é o diagnóstico correto.
 * @param {string} dados.explicacao Explicação apresentada ao aluno.
 * @returns {Promise<Object>} Resultado do cadastro.
 */
export async function cadastrarDiagnostico(token, cenarioId, dados) {
  return cadastrarConteudoCenario(
    token,
    `/cenarios/${cenarioId}/diagnosticos`,
    dados,
    'Não foi possível cadastrar o diagnóstico.'
  )
}

/**
 * Ativa um cenário em rascunho do professor.
 *
 * A ativação só é aceita quando o cenário possui o conteúdo
 * mínimo completo (investigações, dica e diagnósticos com
 * um correto); caso contrário, a API responde informando
 * o que ainda falta.
 *
 * @param {string} token Token JWT do professor.
 * @param {number|string} cenarioId Identificador do cenário.
 * @returns {Promise<Object>} Cenário ativado.
 */
export async function ativarCenario(token, cenarioId) {
  if (!token) {
    throw new Error('Token de autenticação não encontrado.')
  }

  const resposta = await requisitarApi(
    `/cenarios/${cenarioId}/ativar`,
    {
      method: 'PATCH',
      headers: {
        Authorization: 'Bearer ' + token
      }
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(
      resposta,
      resultado,
      'Não foi possível ativar o cenário.'
    )
  }

  return resultado
}
