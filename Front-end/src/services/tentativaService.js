
const API_URL = import.meta.env.VITE_API_URL

// Iniciar uma tentativa utilizando autenticação JWT.
export async function iniciarTentativa(cenarioId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para iniciar uma tentativa.'
    )
  }

  const resposta = await fetch(`${API_URL}/tentativas`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`
    },
    body: JSON.stringify({
      cenario_id: cenarioId
    })
  })

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível iniciar a tentativa.'
    )
  }

  return resultado
}

// Consultar uma tentativa já existente.
export async function consultarTentativa(tentativaId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para consultar uma tentativa.'
    )
  }

  const resposta = await fetch(
    `${API_URL}/tentativas/${tentativaId}`,
    {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  )

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível consultar a tentativa.'
    )
  }

  return resultado
}

// Registrar uma ação na tentativa.
export async function registrarAcao(tentativaId, acaoId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para registrar uma ação.'
    )
  }

  const resposta = await fetch(
    `${API_URL}/tentativas/${tentativaId}/acoes`,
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

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível registrar a ação.'
    )
  }

  return resultado
}

// Solicitar a próxima dica de uma tentativa.
export async function solicitarDica(tentativaId, token) {
  if (!token) {
    throw new Error(
      'Você precisa estar autenticado para solicitar uma dica.'
    )
  }

  const resposta = await fetch(
    `${API_URL}/tentativas/${tentativaId}/dicas`,
    {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`
      }
    }
  )

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível solicitar uma dica.'
    )
  }

  return resultado
}
// Avaliar uma resposta de diagnóstico.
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

  const resposta = await fetch(
    `${API_URL}/tentativas/${tentativaId}/finalizar`,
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

  const resultado = await resposta.json()

  if (!resposta.ok) {
    throw new Error(
      resultado.erro || 'Não foi possível avaliar o diagnóstico.'
    )
  }

  return resultado
}