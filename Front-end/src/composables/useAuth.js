/**
 * Composable responsável pelo gerenciamento da autenticação
 * dos usuários no TECHFIX AI.
 *
 * Este módulo centraliza as operações de cadastro, login,
 * encerramento de sessão e gerenciamento dos dados do usuário.
 *
 * Principais responsabilidades:
 * - Armazenar e recuperar o token JWT.
 * - Recuperar os dados do usuário da sessão.
 * - Controlar os estados de carregamento e erro.
 * - Realizar o login por meio do serviço de autenticação.
 * - Realizar o cadastro de novos usuários.
 * - Encerrar a sessão do usuário.
 * - Disponibilizar os recursos de autenticação
 *   para os componentes da aplicação.
 */
import { ref, computed } from 'vue'

import {
  cadastrarUsuario as cadastrarUsuarioApi,
  realizarLogin as realizarLoginApi
} from '../services/authService.js'

// Recuperar o token salvo na sessão.
// Valores inválidos gravados por engano (ex.: as strings
// "undefined" ou "null") não contam como sessão: são
// removidos para não prender o usuário num estado fantasma.
const tokenSalvo = sessionStorage.getItem('token')

const tokenValido =
  typeof tokenSalvo === 'string' &&
  tokenSalvo.trim() !== '' &&
  tokenSalvo !== 'undefined' &&
  tokenSalvo !== 'null'

if (!tokenValido && tokenSalvo) {
  sessionStorage.removeItem('token')
}

const token = ref(tokenValido ? tokenSalvo : '')

// Recuperar os dados do usuário com segurança.
const usuarioSalvo = sessionStorage.getItem('usuario')

let dadosUsuario = null

try {
  dadosUsuario = usuarioSalvo ? JSON.parse(usuarioSalvo) : null

  // O usuário salvo precisa ser um objeto; qualquer outro
  // formato é descartado junto com a chave da sessão.
  if (
    dadosUsuario !== null &&
    (typeof dadosUsuario !== 'object' || Array.isArray(dadosUsuario))
  ) {
    dadosUsuario = null
    sessionStorage.removeItem('usuario')
  }
} catch {
  sessionStorage.removeItem('usuario')
}

const usuario = ref(dadosUsuario)

// Estados da autenticação.
const carregando = ref(false)
const erro = ref('')

// Verificar se existe um token armazenado.
const autenticado = computed(() => Boolean(token.value))
// Identificar o tipo de usuário autenticado.
const tipoUsuario = computed(() => usuario.value?.tipo || null)

// Verificar se o usuário possui perfil de professor.
const ehProfessor = computed(() => tipoUsuario.value === 'professor')
/**
 * Armazena os dados da autenticação na sessão do navegador.
 *
 * Atualiza os estados reativos do token e do usuário e
 * persiste essas informações utilizando sessionStorage.
 *
 * @param {Object} dados Dados retornados pela API de autenticação.
 * @param {string} dados.token Token JWT gerado pelo backend.
 * @param {Object} dados.usuario Informações do usuário autenticado.
 * @throws {Error} Quando a resposta vem em formato inesperado
 * (token ou usuário inválidos); nesse caso nada é salvo.
 */
function salvarSessao(dados) {
  // Validar o formato antes de salvar: sem isso, uma resposta
  // inesperada da API gravaria a string "undefined" como token
  // (que é truthy) e criaria uma sessão fantasma permanente.
  const tokenRecebido = dados?.token
  const usuarioRecebido = dados?.usuario

  const sessaoValida =
    typeof tokenRecebido === 'string' &&
    tokenRecebido.trim() !== '' &&
    tokenRecebido !== 'undefined' &&
    tokenRecebido !== 'null' &&
    usuarioRecebido !== null &&
    typeof usuarioRecebido === 'object' &&
    !Array.isArray(usuarioRecebido)

  if (!sessaoValida) {
    throw new Error(
      'Não foi possível concluir o login: a resposta do servidor veio em formato inesperado. Tente novamente.'
    )
  }

  token.value = tokenRecebido
  usuario.value = usuarioRecebido

  sessionStorage.setItem('token', tokenRecebido)
  sessionStorage.setItem('usuario', JSON.stringify(usuarioRecebido))
}
/**
 * Realiza a autenticação de um usuário no TECHFIX AI.
 *
 * Envia as credenciais ao serviço de autenticação e,
 * após o sucesso, armazena os dados da sessão.
 *
 * Durante a operação, controla os estados de carregamento
 * e registra possíveis mensagens de erro.
 *
 * @param {Object} credenciais Dados utilizados na autenticação.
 * @param {string} credenciais.nome_usuario Nome de usuário.
 * @param {string} credenciais.senha Senha de acesso.
 *
 * @returns {Promise<Object>} Dados retornados pela API,
 * incluindo o token JWT e as informações do usuário.
 *
 * @throws {Error} Repassa erros ocorridos durante a autenticação.
 */
async function login(credenciais) {
  carregando.value = true
  erro.value = ''

  try {
    const resultado = await realizarLoginApi(credenciais)

    salvarSessao(resultado)

    return resultado
  } catch (error) {
    erro.value = error.message
    throw error
  } finally {
    carregando.value = false
  }
}

/**
 * Realiza o cadastro de um novo usuário.
 *
 * Encaminha os dados informados ao serviço de autenticação,
 * responsável por realizar a comunicação com a API Flask.
 *
 * Controla os estados de carregamento e erro durante
 * a operação.
 *
 * @param {Object} dados Informações necessárias para o cadastro.
 *
 * @returns {Promise<Object>} Resultado retornado pela API
 * após o processamento do cadastro.
 *
 * @throws {Error} Repassa erros ocorridos durante o cadastro.
 */
async function cadastrar(dados) {
  carregando.value = true
  erro.value = ''

  try {
    return await cadastrarUsuarioApi(dados)
  } catch (error) {
    erro.value = error.message
    throw error
  } finally {
    carregando.value = false
  }
}

/**
 * Encerra a sessão atual do usuário na aplicação.
 *
 * Limpa os estados reativos de autenticação e remove
 * o token JWT e os dados do usuário do sessionStorage.
 */
function encerrarSessao() {
  token.value = ''
  usuario.value = null

  sessionStorage.removeItem('token')
  sessionStorage.removeItem('usuario')
}

/**
 * Limpa a mensagem de erro armazenada no estado de autenticação.
 */
function limparErro() {
  erro.value = ''
}
/**
 * Disponibiliza os estados e métodos de autenticação
 * para os componentes e demais partes da aplicação.
 *
 * Retorna as referências reativas relacionadas ao usuário,
 * ao token JWT, ao carregamento e às mensagens de erro,
 * além das funções de login, cadastro e encerramento de sessão.
 *
 * @returns {Object} Recursos necessários para gerenciar
 * a autenticação dos usuários no TECHFIX AI.
 */
export function useAuth() {
  return {
  token,
  usuario,
  autenticado,
  tipoUsuario,
  ehProfessor,
  carregando,
  erro,
  login,
  cadastrar,
  encerrarSessao,
  limparErro
}
}
