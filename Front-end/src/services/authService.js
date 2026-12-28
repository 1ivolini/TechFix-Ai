/**
 * Serviço responsável pelas operações de autenticação
 * e cadastro de usuários do TECHFIX AI.
 *
 * Centraliza as requisições HTTP relacionadas ao cadastro
 * de usuários e à realização do login na API Flask.
 *
 * Principais responsabilidades:
 * - Enviar dados ao backend por meio de requisições POST.
 * - Cadastrar novos usuários.
 * - Autenticar usuários existentes.
 * - Tratar respostas de erro retornadas pela API.
 *
 * @module authService
 */
import {
  requisitarApi,
  lerResultado,
  mensagemErroApi
} from './apiHelper.js'

/**
 * Envia dados para um endpoint da API Flask.
 *
 * Realiza uma requisição HTTP POST com conteúdo JSON,
 * processa a resposta e verifica se a operação foi concluída.
 *
 * @param {string} endpoint Caminho do endpoint da API.
 * @param {Object} dados Informações enviadas ao backend.
 *
 * @returns {Promise<Object>} Dados retornados pela API.
 *
 * @throws {Error} Caso a API retorne uma resposta HTTP
 * indicando falha na operação.
 */
async function enviarDados(endpoint, dados) {
  const resposta = await requisitarApi(`${endpoint}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(dados)
  })

  const resultado = await lerResultado(resposta)

  if (!resposta.ok) {
    // Login e cadastro não tratam 401 como sessão expirada:
    // aqui o 401 indica credenciais inválidas e o usuário
    // deve permanecer na tela para tentar novamente.
    throw new Error(
      mensagemErroApi(
        resultado,
        'Não foi possível realizar a operação.'
      )
    )
  }

  return resultado
}

/**
 * Realiza o cadastro de um novo usuário no TECHFIX AI.
 *
 * Encaminha os dados do usuário para o endpoint de cadastro
 * da API Flask.
 *
 * @param {Object} usuario Dados necessários para o cadastro,
 * incluindo nome, nome de usuário, e-mail, senha e confirmações
 * dos documentos.
 *
 * @returns {Promise<Object>} Resultado do cadastro retornado
 * pelo backend.
 *
 * @throws {Error} Caso ocorra uma falha na requisição
 * ou no processamento do cadastro.
 */
export async function cadastrarUsuario(usuario) {
  return await enviarDados('/usuarios', usuario)
}

/**
 * Realiza a autenticação de um usuário na aplicação.
 *
 * Encaminha as credenciais informadas para o endpoint
 * de login da API Flask.
 *
 * @param {Object} credenciais Dados de autenticação.
 * @param {string} credenciais.nome_usuario Nome de usuário.
 * @param {string} credenciais.senha Senha de acesso.
 *
 * @returns {Promise<Object>} Resultado da autenticação,
 * incluindo o token JWT e os dados do usuário.
 *
 * @throws {Error} Caso ocorra uma falha na autenticação
 * ou na comunicação com a API.
 */
export async function realizarLogin(credenciais) {
  return await enviarDados('/login', credenciais)
}
