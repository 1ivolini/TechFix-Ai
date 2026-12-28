/**
 * Serviço responsável pela comunicação das operações
 * relacionadas às tentativas de estudo de caso do TECHFIX AI.
 *
 * Centraliza as requisições HTTP utilizadas para iniciar,
 * consultar e atualizar as tentativas dos usuários.
 *
 * Principais responsabilidades:
 * - Iniciar novas tentativas.
 * - Recuperar tentativas existentes.
 * - Registrar ações de investigação.
 * - Solicitar dicas progressivas.
 * - Enviar respostas de diagnóstico para avaliação.
 * - Processar as respostas retornadas pela API Flask.
 * - Verificar a autenticação antes das requisições.
 *
 * @module tentativaService
 */
import {
  requisitarApi,
  lerResultado,
  lancarErroApi
} from './apiHelper.js'

/**
 * Inicia uma nova tentativa de estudo de caso.
 *
 * Envia uma requisição HTTP POST para a API Flask,
 * informando o identificador do cenário que será realizado.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Dados da tentativa criada,
 * incluindo seu identificador e informações do cenário.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function iniciarTentativa(cenarioId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para iniciar uma tentativa.'
    )
  }

  const resposta = await requisitarApi(`/tentativas`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    },
    body: JSON.stringify({
      cenario_id: cenarioId
    })
  })

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível iniciar a tentativa.')
  }

  return resultado
}

/**
 * Consulta os dados de uma tentativa já existente.
 *
 * Realiza uma requisição HTTP GET para recuperar as informações
 * da atividade, incluindo os registros das investigações,
 * as dicas utilizadas e o histórico das respostas.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Dados recuperados da tentativa,
 * incluindo seu histórico e estado atual.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function consultarTentativa(tentativaId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para consultar uma tentativa.'
    )
  }

  const resposta = await requisitarApi(
    `/tentativas/${tentativaId}`,
    {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível consultar a tentativa.')
  }

  return resultado
}
/**
 * Busca a tentativa mais recente do usuário em determinado cenário.
 *
 * Realiza uma requisição HTTP GET para verificar se existe
 * uma tentativa anterior relacionada ao cenário informado.
 *
 * @param {number|string} cenarioId Identificador do cenário.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Dados da tentativa encontrada
 * ou null quando não existir uma tentativa anterior.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function buscarTentativaPorCenario(cenarioId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para consultar uma tentativa.'
    )
  }

  const resposta = await requisitarApi(
    `/cenarios/${cenarioId}/tentativa`,
    {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível consultar a tentativa.')
  }

  return resultado
}
/**
 * Registra uma ação de investigação em uma tentativa.
 *
 * Envia uma requisição HTTP POST com o identificador
 * da ação escolhida pelo usuário.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {number|string} acaoId Identificador da ação realizada.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Resultado da investigação,
 * incluindo a descrição da ação, seu resultado,
 * relevância e pontuação obtida.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function registrarAcao(tentativaId, acaoId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para registrar uma ação.'
    )
  }

  const resposta = await requisitarApi(
    `/tentativas/${tentativaId}/acoes`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        acao_id: acaoId
      })
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível registrar a ação.')
  }

  return resultado
}

/**
 * Solicita a próxima dica disponível para uma tentativa.
 *
 * Envia uma requisição HTTP POST para obter a próxima
 * orientação progressiva cadastrada para o cenário.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Dados da dica disponibilizada,
 * incluindo seu nível e texto.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function solicitarDica(tentativaId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para solicitar uma dica.'
    )
  }

  const resposta = await requisitarApi(
    `/tentativas/${tentativaId}/dicas`,
    {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível solicitar uma dica.')
  }

  return resultado
}
/**
 * Envia uma resposta de diagnóstico para avaliação.
 *
 * Realiza uma requisição HTTP POST para a API Flask,
 * encaminhando o diagnóstico escolhido pelo usuário.
 *
 * O backend verifica se a alternativa está correta,
 * registra a resposta e atualiza a pontuação da tentativa.
 * A conclusão da atividade ocorre somente quando
 * o diagnóstico está correto.
 *
 * @param {number|string} tentativaId Identificador da tentativa.
 * @param {number|string} diagnosticoId Identificador do diagnóstico.
 * @param {string} token Token JWT utilizado na autenticação.
 *
 * @returns {Promise<Object>} Resultado da avaliação,
 * incluindo correção, explicação, penalidade, pontuação
 * atualizada e estado de conclusão da tentativa.
 *
 * @throws {Error} Caso o token não seja informado ou
 * a API retorne uma resposta de erro.
 */
export async function finalizarTentativa(
  tentativaId,
  diagnosticoId,
  token
) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para responder ao diagnóstico.'
    )
  }

  const resposta = await requisitarApi(
    `/tentativas/${tentativaId}/finalizar`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        diagnostico_id: diagnosticoId
      })
    }
  )

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    lancarErroApi(resposta, resultado, 'Não foi possível avaliar o diagnóstico.')
  }

  return resultado
}