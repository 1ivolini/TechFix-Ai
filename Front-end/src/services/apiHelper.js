/**
 * Helper compartilhado pelos services do TECHFIX AI.
 *
 * Centraliza a leitura das mensagens de erro da API e o
 * tratamento de sessão expirada (HTTP 401):
 *
 * - A API Flask responde erros de negócio no campo "erro",
 *   mas os erros do JWT (token expirado/inválido) vêm no
 *   campo "msg". Os dois campos são considerados.
 * - Ao receber 401 havendo uma sessão salva, a sessão é
 *   limpa e o usuário é redirecionado para a tela de login.
 *   O redirecionamento recarrega a página, o que também
 *   reinicia os estados reativos de autenticação.
 * - Sem sessão salva, o 401 não redireciona: é o caso do
 *   login com credenciais inválidas, tratado apenas como
 *   erro comum por quem chamou.
 *
 * - Também centraliza o endereço da API (VITE_API_URL com
 *   fallback local) e transforma falha de rede ou JSON
 *   inválido em mensagem amigável em português.
 *
 * Este arquivo deve ficar na mesma pasta dos demais
 * services (src/services/), pois eles o importam por
 * caminho relativo.
 *
 * @module apiHelper
 */

// Mensagem apresentada quando a sessão expira.
export const MENSAGEM_SESSAO_EXPIRADA =
  'Sua sessão expirou. Faça login novamente.'

// Mensagem apresentada quando não é possível falar com a API
// (back-end fora do ar, rede indisponível ou resposta inválida).
export const MENSAGEM_ERRO_CONEXAO =
  'Não foi possível conectar ao servidor. Verifique se o back-end está rodando e tente novamente.'

/**
 * Endereço base da API Flask.
 *
 * Utiliza a variável VITE_API_URL quando configurada e,
 * na ausência dela, o endereço local padrão do back-end.
 * Barras no final são removidas para não gerar endereços
 * com barra dupla (ex.: "http://localhost:5000//cenarios").
 */
export const API_URL =
  (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '') ||
  'http://localhost:5000'

/**
 * Realiza uma requisição HTTP para a API Flask.
 *
 * Centraliza a montagem do endereço (API_URL + caminho) e
 * o tratamento de falha de rede: quando o fetch é rejeitado
 * (back-end fora do ar, por exemplo), lança um erro com
 * mensagem amigável em português em vez da mensagem crua
 * do navegador ("Failed to fetch").
 *
 * @param {string} caminho Caminho do endpoint, começando
 * com "/" (ex.: "/cenarios").
 * @param {Object} [opcoes] Opções do fetch (método, headers,
 * corpo etc.).
 * @returns {Promise<Response>} Resposta retornada pelo fetch.
 * @throws {Error} Com MENSAGEM_ERRO_CONEXAO quando a
 * requisição não chega ao servidor.
 */
export async function requisitarApi(caminho, opcoes) {
  const caminhoNormalizado = caminho.startsWith('/')
    ? caminho
    : `/${caminho}`

  try {
    return await fetch(`${API_URL}${caminhoNormalizado}`, opcoes)
  } catch {
    throw new Error(MENSAGEM_ERRO_CONEXAO)
  }
}

/**
 * Lê o corpo JSON de uma resposta da API com segurança.
 *
 * Se uma resposta de sucesso trouxer corpo que não é JSON
 * válido, lança o erro de conexão com mensagem amigável,
 * pois não dá para confiar nos dados recebidos. Já numa
 * resposta de erro sem JSON (ex.: página HTML de erro),
 * retorna um objeto vazio para quem chamou usar a mensagem
 * padrão e o tratamento de 401 continuar funcionando.
 *
 * @param {Response} resposta Resposta retornada pelo fetch.
 * @returns {Promise<Object>} Dados retornados pela API.
 */
export async function lerResultado(resposta) {
  try {
    return (await resposta.json()) || {}
  } catch {
    // Sucesso com JSON inválido: mensagem amigável de conexão.
    if (resposta.ok) {
      throw new Error(MENSAGEM_ERRO_CONEXAO)
    }

    // Erro sem JSON: objeto vazio para a mensagem padrão/401.
    return {}
  }
}

/**
 * Extrai a mensagem de erro de uma resposta da API.
 *
 * Considera o campo "erro" (erros de negócio) e o campo
 * "msg" (erros do JWT), nessa ordem.
 *
 * @param {Object} resultado Dados retornados pela API.
 * @param {string} mensagemPadrao Mensagem utilizada quando
 * a API não informa o motivo do erro.
 * @returns {string} Mensagem de erro para apresentação.
 */
export function mensagemErroApi(resultado, mensagemPadrao) {
  return resultado?.erro || resultado?.msg || mensagemPadrao
}

/**
 * Verifica se existe uma sessão salva no navegador.
 *
 * Utiliza as mesmas chaves gravadas pelo useAuth
 * ("token" e "usuario" no sessionStorage).
 *
 * @returns {boolean} Verdadeiro quando há token salvo.
 */
function possuiSessaoSalva() {
  try {
    return Boolean(sessionStorage.getItem('token'))
  } catch {
    return false
  }
}

/**
 * Limpa a sessão salva e redireciona para o login.
 *
 * Remove o token e os dados do usuário do sessionStorage
 * (mesmas chaves utilizadas pelo useAuth) e navega para
 * "/login", exceto se o usuário já estiver nessa tela.
 */
function encerrarSessaoExpirada() {
  try {
    sessionStorage.removeItem('token')
    sessionStorage.removeItem('usuario')
  } catch {
    // Sem acesso ao sessionStorage, apenas redireciona.
  }

  if (
    typeof window !== 'undefined' &&
    window.location.pathname !== '/login'
  ) {
    window.location.href = '/login'
  }
}

/**
 * Lança o erro correspondente a uma resposta da API.
 *
 * Quando a resposta é 401 e existe uma sessão salva, a
 * sessão é considerada expirada: ela é limpa, o usuário
 * é redirecionado para o login e o erro lançado informa
 * a expiração. Nos demais casos, lança um Error com a
 * mensagem retornada pela API (campo "erro" ou "msg").
 *
 * @param {Response} resposta Resposta retornada pelo fetch.
 * @param {Object} resultado Dados retornados pela API.
 * @param {string} mensagemPadrao Mensagem utilizada quando
 * a API não informa o motivo do erro.
 *
 * @throws {Error} Sempre lança um erro descrevendo a falha.
 */
export function lancarErroApi(resposta, resultado, mensagemPadrao) {
  if (resposta.status === 401 && possuiSessaoSalva()) {
    encerrarSessaoExpirada()

    throw new Error(MENSAGEM_SESSAO_EXPIRADA)
  }

  throw new Error(mensagemErroApi(resultado, mensagemPadrao))
}
