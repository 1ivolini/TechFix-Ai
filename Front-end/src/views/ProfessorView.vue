
<script setup>
import { onMounted, computed, ref, watch } from 'vue'

import AppHeader from '../components/AppHeader.vue'
import AppFooter from '../components/AppFooter.vue'

import { useAuth } from '../composables/useAuth.js'
import { useProfessor } from '../composables/useProfessor.js'

// Dados do usuário autenticado.
const { usuario } = useAuth()

// Gerenciamento dos cenários do professor.
const {
  cenarios,
  carregandoCenarios,
  erroCenarios,
  carregarCenarios,
  cadastrandoCenario,
  erroCadastroCenario,
  cadastrarCenario,
  salvandoConteudo,
  cadastrarAcao,
  cadastrarDica,
  cadastrarDiagnostico,
  ativarCenario
} = useProfessor()
// Controle do formulário de cadastro.
const mostrarFormulario = ref(false)

// Mensagem apresentada após o cadastro.
const mensagemSucesso = ref('')

// Dados preenchidos pelo professor.
const formularioCenario = ref({
  titulo: '',
  descricao: '',
  categoria: '',
  dificuldade: 'medio'
})
// Quantidade de cenários cadastrados.
const totalCenarios = computed(() => cenarios.value.length)

// Quantidade de cenários ativos.
const cenariosAtivos = computed(() =>
  cenarios.value.filter(cenario => cenario.ativo).length
)

// Quantidade de cenários desativados.
const cenariosInativos = computed(() =>
  cenarios.value.filter(cenario => !cenario.ativo).length
)

/**
 * Carrega os cenários do professor ao abrir o painel.
 */
async function atualizarCenarios() {
  try {
    await carregarCenarios()
  } catch (error) {
    console.error('Erro ao carregar cenários:', error)
  }
}

// Consultar os cenários ao entrar na tela.
onMounted(() => {
  atualizarCenarios()
})
/**
 * Alterna a exibição do formulário de cadastro.
 */
function alternarFormulario() {
  mostrarFormulario.value = !mostrarFormulario.value

  mensagemSucesso.value = ''
  erroCadastroCenario.value = ''
}

/**
 * Limpa os campos do formulário.
 */
function limparFormulario() {
  formularioCenario.value = {
    titulo: '',
    descricao: '',
    categoria: '',
    dificuldade: 'medio'
  }
}

/**
 * Realiza o cadastro de um novo cenário.
 */
async function salvarCenario() {
  mensagemSucesso.value = ''
  erroCadastroCenario.value = ''

  try {
    await cadastrarCenario(formularioCenario.value)

    mensagemSucesso.value =
      'Cenário cadastrado como rascunho! Adicione investigações, ' +
      'dicas e diagnósticos no card dele e depois ative o cenário.'

    limparFormulario()

    mostrarFormulario.value = false

  } catch (error) {
    console.error('Erro ao cadastrar cenário:', error)
  }
}
// Formulários de conteúdo (investigação, dica e diagnóstico)
// de cada cenário, indexados pelo identificador do cenário.
const formulariosConteudo = ref({})

// Formulários de conteúdo abertos, por cenário e tipo.
const conteudosAbertos = ref({})

// Mensagens de sucesso/erro das operações de cada cenário.
const mensagensConteudo = ref({})

// Cenário cuja ativação está em andamento.
const ativandoCenarioId = ref(null)

/**
 * Garante que exista um formulário de conteúdo para o cenário.
 *
 * O nível da próxima dica é mantido sincronizado com a
 * quantidade de dicas já cadastradas, pois a API exige o
 * nível sequencial (total de dicas + 1).
 *
 * @param {Object} cenario Cenário do professor.
 * @returns {Object} Formulários de conteúdo do cenário.
 */
function garantirFormularioConteudo(cenario) {
  if (!formulariosConteudo.value[cenario.id]) {
    formulariosConteudo.value[cenario.id] = {
      acao: {
        descricao: '',
        resultado: '',
        relevante: false,
        pontos: 0
      },
      dica: {
        nivel: Number(cenario.total_dicas || 0) + 1,
        texto: ''
      },
      diagnostico: {
        descricao: '',
        correto: false,
        explicacao: ''
      }
    }
  } else {
    formulariosConteudo.value[cenario.id].dica.nivel =
      Number(cenario.total_dicas || 0) + 1
  }

  return formulariosConteudo.value[cenario.id]
}

// Preparar os formulários sempre que a lista for atualizada.
watch(cenarios, lista => {
  lista.forEach(garantirFormularioConteudo)
})

/**
 * Alterna a exibição de um formulário de conteúdo do card.
 *
 * @param {Object} cenario Cenário do professor.
 * @param {string} tipo Tipo de conteúdo: acao, dica ou diagnostico.
 */
function alternarConteudo(cenario, tipo) {
  garantirFormularioConteudo(cenario)

  const chave = `${cenario.id}-${tipo}`

  conteudosAbertos.value[chave] = !conteudosAbertos.value[chave]
}

/**
 * Verifica se um formulário de conteúdo está aberto.
 *
 * @param {Object} cenario Cenário do professor.
 * @param {string} tipo Tipo de conteúdo.
 * @returns {boolean} Verdadeiro quando o formulário está aberto.
 */
function conteudoAberto(cenario, tipo) {
  return Boolean(conteudosAbertos.value[`${cenario.id}-${tipo}`])
}

/**
 * Registra a mensagem de sucesso ou erro de um cenário.
 *
 * @param {number} cenarioId Identificador do cenário.
 * @param {string} tipo Tipo da mensagem: sucesso ou erro.
 * @param {string} texto Mensagem apresentada no card.
 */
function definirMensagemConteudo(cenarioId, tipo, texto) {
  mensagensConteudo.value[cenarioId] = {
    erro: tipo === 'erro' ? texto : '',
    sucesso: tipo === 'sucesso' ? texto : ''
  }
}

/**
 * Cadastra uma investigação no cenário informado.
 *
 * Investigações irrelevantes são enviadas com zero pontos,
 * conforme a regra da API.
 *
 * @param {Object} cenario Cenário do professor.
 */
async function adicionarAcao(cenario) {
  const formulario = garantirFormularioConteudo(cenario).acao

  definirMensagemConteudo(cenario.id, 'sucesso', '')

  try {
    const resultado = await cadastrarAcao(cenario.id, {
      descricao: formulario.descricao.trim(),
      resultado: formulario.resultado.trim(),
      relevante: Boolean(formulario.relevante),
      pontos: formulario.relevante
        ? Number(formulario.pontos) || 0
        : 0
    })

    formulario.descricao = ''
    formulario.resultado = ''
    formulario.relevante = false
    formulario.pontos = 0

    definirMensagemConteudo(
      cenario.id,
      'sucesso',
      resultado.mensagem || 'Investigação cadastrada com sucesso!'
    )

  } catch (error) {
    console.error('Erro ao cadastrar investigação:', error)

    definirMensagemConteudo(
      cenario.id,
      'erro',
      error.message || 'Não foi possível cadastrar a investigação.'
    )
  }
}

/**
 * Cadastra uma dica progressiva no cenário informado.
 *
 * @param {Object} cenario Cenário do professor.
 */
async function adicionarDica(cenario) {
  const formulario = garantirFormularioConteudo(cenario).dica

  definirMensagemConteudo(cenario.id, 'sucesso', '')

  try {
    const resultado = await cadastrarDica(cenario.id, {
      nivel: Number(formulario.nivel),
      texto: formulario.texto.trim()
    })

    formulario.texto = ''

    definirMensagemConteudo(
      cenario.id,
      'sucesso',
      resultado.mensagem || 'Dica cadastrada com sucesso!'
    )

  } catch (error) {
    console.error('Erro ao cadastrar dica:', error)

    definirMensagemConteudo(
      cenario.id,
      'erro',
      error.message || 'Não foi possível cadastrar a dica.'
    )
  }
}

/**
 * Cadastra um diagnóstico no cenário informado.
 *
 * @param {Object} cenario Cenário do professor.
 */
async function adicionarDiagnostico(cenario) {
  const formulario = garantirFormularioConteudo(cenario).diagnostico

  definirMensagemConteudo(cenario.id, 'sucesso', '')

  try {
    const resultado = await cadastrarDiagnostico(cenario.id, {
      descricao: formulario.descricao.trim(),
      correto: Boolean(formulario.correto),
      explicacao: formulario.explicacao.trim()
    })

    formulario.descricao = ''
    formulario.correto = false
    formulario.explicacao = ''

    definirMensagemConteudo(
      cenario.id,
      'sucesso',
      resultado.mensagem || 'Diagnóstico cadastrado com sucesso!'
    )

  } catch (error) {
    console.error('Erro ao cadastrar diagnóstico:', error)

    definirMensagemConteudo(
      cenario.id,
      'erro',
      error.message || 'Não foi possível cadastrar o diagnóstico.'
    )
  }
}

/**
 * Ativa um cenário em rascunho.
 *
 * Se o conteúdo mínimo ainda estiver incompleto, a API
 * informa o que falta e a mensagem é exibida no card.
 *
 * @param {Object} cenario Cenário do professor.
 */
async function ativarCenarioRascunho(cenario) {
  definirMensagemConteudo(cenario.id, 'sucesso', '')

  ativandoCenarioId.value = cenario.id

  try {
    const resultado = await ativarCenario(cenario.id)

    definirMensagemConteudo(
      cenario.id,
      'sucesso',
      resultado.mensagem ||
        'Cenário ativado com sucesso! ' +
        'Agora ele está disponível para os alunos.'
    )

  } catch (error) {
    console.error('Erro ao ativar cenário:', error)

    definirMensagemConteudo(
      cenario.id,
      'erro',
      error.message || 'Não foi possível ativar o cenário.'
    )

  } finally {
    ativandoCenarioId.value = null
  }
}
</script>

<template>
  <div class="pagina-professor">

    <AppHeader />

    <main class="conteudo-professor">

      <!-- Apresentação do painel -->
      <section class="professor-apresentacao">

        <div>
          <span class="professor-etiqueta">
            ÁREA ADMINISTRATIVA
          </span>

          <h1>
            Olá, {{ usuario?.nome_usuario || 'Professor' }}!
          </h1>

          <p>
            Gerencie seus cenários e os conteúdos utilizados
            nas atividades do TECHFIX AI.
          </p>
        </div>

      </section>

      <!-- Indicadores -->
      <section class="professor-indicadores">

        <article class="professor-indicador">
          <span>📋</span>

          <div>
            <p>Total de cenários</p>
            <strong>{{ totalCenarios }}</strong>
          </div>
        </article>

        <article class="professor-indicador">
          <span>✓</span>

          <div>
            <p>Cenários ativos</p>
            <strong>{{ cenariosAtivos }}</strong>
          </div>
        </article>

        <article class="professor-indicador">
          <span>⏸</span>

          <div>
            <p>Cenários em rascunho</p>
            <strong>{{ cenariosInativos }}</strong>
          </div>
        </article>

      </section>

      <!-- Mensagem de sucesso do cadastro -->
      <p
        v-if="mensagemSucesso"
        class="professor-mensagem professor-mensagem-sucesso"
        role="status"
      >
        {{ mensagemSucesso }}
      </p>

      <!-- Formulário de cadastro de cenário -->
      <section
        v-if="mostrarFormulario"
        class="professor-formulario"
      >

        <h2>Novo cenário</h2>

        <p class="professor-formulario-descricao">
          O cenário é cadastrado como rascunho. Depois de salvar,
          adicione as investigações, as dicas e os diagnósticos
          no card dele e ative o cenário para liberá-lo aos alunos.
        </p>

        <form @submit.prevent="salvarCenario">

          <div class="professor-formulario-grade">

            <div class="professor-campo">
              <label for="cenario-titulo">Título</label>

              <input
                id="cenario-titulo"
                v-model="formularioCenario.titulo"
                type="text"
                maxlength="150"
                placeholder="Ex.: Computador não liga"
                required
              >
            </div>

            <div class="professor-campo">
              <label for="cenario-categoria">Categoria</label>

              <input
                id="cenario-categoria"
                v-model="formularioCenario.categoria"
                type="text"
                maxlength="100"
                placeholder="Ex.: Hardware"
                required
              >
            </div>

            <div class="professor-campo">
              <label for="cenario-dificuldade">Dificuldade</label>

              <select
                id="cenario-dificuldade"
                v-model="formularioCenario.dificuldade"
                required
              >
                <option value="facil">Fácil</option>
                <option value="medio">Médio</option>
                <option value="dificil">Difícil</option>
              </select>
            </div>

          </div>

          <div class="professor-campo">
            <label for="cenario-descricao">Descrição do problema</label>

            <textarea
              id="cenario-descricao"
              v-model="formularioCenario.descricao"
              rows="4"
              placeholder="Descreva a situação apresentada ao aluno..."
              required
            ></textarea>
          </div>

          <p
            v-if="erroCadastroCenario"
            class="professor-mensagem professor-mensagem-erro"
            role="alert"
          >
            {{ erroCadastroCenario }}
          </p>

          <div class="professor-formulario-acoes">

            <button
              type="button"
              class="professor-botao-secundario"
              :disabled="cadastrandoCenario"
              @click="alternarFormulario"
            >
              Cancelar
            </button>

            <button
              type="submit"
              class="professor-botao-principal"
              :disabled="cadastrandoCenario"
            >
              {{
                cadastrandoCenario
                  ? 'Salvando...'
                  : 'Salvar rascunho'
              }}
            </button>

          </div>

        </form>

      </section>

      <!-- Listagem dos cenários -->
      <section class="professor-cenarios">

        <div class="professor-cenarios-cabecalho">

          <div>
            <h2>Meus cenários</h2>

            <p>
              Consulte os desafios cadastrados por você.
            </p>
          </div>

          <div class="professor-acoes-cabecalho">

            <button
              type="button"
              class="professor-novo-cenario"
              @click="alternarFormulario"
            >
              {{ mostrarFormulario ? 'Fechar formulário' : '+ Novo cenário' }}
            </button>

            <button
              type="button"
              class="professor-atualizar"
              :disabled="carregandoCenarios"
              @click="atualizarCenarios"
            >
              {{ carregandoCenarios ? 'Atualizando...' : '↻ Atualizar' }}
            </button>

          </div>

        </div>

        <!-- Carregamento -->
        <div
          v-if="carregandoCenarios && cenarios.length === 0"
          class="professor-estado"
        >
          Carregando seus cenários...
        </div>

        <!-- Erro -->
        <div
          v-else-if="erroCenarios && cenarios.length === 0"
          class="professor-estado"
          role="alert"
        >
          <p>{{ erroCenarios }}</p>

          <button
            type="button"
            @click="atualizarCenarios"
          >
            Tentar novamente
          </button>
        </div>

        <!-- Nenhum cenário cadastrado -->
        <div
          v-else-if="cenarios.length === 0"
          class="professor-estado professor-vazio"
        >
          <span>📂</span>

          <h3>Nenhum cenário cadastrado</h3>

          <p>
            Seus cenários cadastrados aparecerão aqui.
          </p>
        </div>

        <!-- Lista de cenários -->
        <div v-else class="professor-lista">

          <article
            v-for="cenario in cenarios"
            :key="cenario.id"
            class="professor-cenario-card"
          >

            <div class="professor-cenario-topo">

              <div>
                <span class="professor-categoria">
                  {{ cenario.categoria }}
                </span>

                <h3>{{ cenario.titulo }}</h3>
              </div>

              <span
                :class="cenario.ativo
                  ? 'professor-status-ativo'
                  : 'professor-status-inativo'"
              >
                {{ cenario.ativo ? 'Ativo' : 'Rascunho' }}
              </span>

            </div>

            <p class="professor-cenario-descricao">
              {{ cenario.descricao }}
            </p>

            <div class="professor-cenario-dificuldade">
              Dificuldade:

              <strong>
                {{ cenario.dificuldade }}
              </strong>
            </div>

            <div class="professor-conteudos">

              <div>
                <strong>{{ cenario.total_acoes }}</strong>
                <span>Investigações</span>
              </div>

              <div>
                <strong>{{ cenario.total_dicas }}</strong>
                <span>Dicas</span>
              </div>

              <div>
                <strong>{{ cenario.total_diagnosticos }}</strong>
                <span>Diagnósticos</span>
              </div>

            </div>

            <!-- Orientação para cenários em rascunho -->
            <p
              v-if="!cenario.ativo"
              class="professor-rascunho-orientacao"
            >
              Rascunho: para ativar, o cenário precisa de pelo menos
              2 investigações, 1 dica e 2 diagnósticos
              (um deles correto).
            </p>

            <!-- Ações de conteúdo do cenário -->
            <div class="professor-cenario-acoes">

              <button
                type="button"
                class="professor-botao-secundario"
                @click="alternarConteudo(cenario, 'acao')"
              >
                + Investigação
              </button>

              <button
                type="button"
                class="professor-botao-secundario"
                @click="alternarConteudo(cenario, 'dica')"
              >
                + Dica
              </button>

              <button
                type="button"
                class="professor-botao-secundario"
                @click="alternarConteudo(cenario, 'diagnostico')"
              >
                + Diagnóstico
              </button>

              <button
                v-if="!cenario.ativo"
                type="button"
                class="professor-botao-principal"
                :disabled="
                  salvandoConteudo ||
                  ativandoCenarioId === cenario.id
                "
                @click="ativarCenarioRascunho(cenario)"
              >
                {{
                  ativandoCenarioId === cenario.id
                    ? 'Ativando...'
                    : 'Ativar cenário'
                }}
              </button>

            </div>

            <!-- Mensagens das operações do card -->
            <p
              v-if="mensagensConteudo[cenario.id]?.sucesso"
              class="professor-mensagem professor-mensagem-sucesso"
              role="status"
            >
              {{ mensagensConteudo[cenario.id].sucesso }}
            </p>

            <p
              v-if="mensagensConteudo[cenario.id]?.erro"
              class="professor-mensagem professor-mensagem-erro"
              role="alert"
            >
              {{ mensagensConteudo[cenario.id].erro }}
            </p>

            <!-- Formulário de investigação -->
            <form
              v-if="conteudoAberto(cenario, 'acao')"
              class="professor-conteudo-formulario"
              @submit.prevent="adicionarAcao(cenario)"
            >

              <h4>Nova investigação</h4>

              <div class="professor-campo">
                <label :for="`acao-descricao-${cenario.id}`">
                  Descrição
                </label>

                <input
                  :id="`acao-descricao-${cenario.id}`"
                  v-model="formulariosConteudo[cenario.id].acao.descricao"
                  type="text"
                  maxlength="255"
                  placeholder="Ex.: Verificar a fonte de alimentação"
                  required
                >
              </div>

              <div class="professor-campo">
                <label :for="`acao-resultado-${cenario.id}`">
                  Resultado apresentado ao aluno
                </label>

                <textarea
                  :id="`acao-resultado-${cenario.id}`"
                  v-model="formulariosConteudo[cenario.id].acao.resultado"
                  rows="3"
                  placeholder="O que o aluno descobre ao investigar..."
                  required
                ></textarea>
              </div>

              <div class="professor-formulario-grade">

                <label class="professor-campo-checkbox">
                  <input
                    v-model="formulariosConteudo[cenario.id].acao.relevante"
                    type="checkbox"
                  >
                  Pista relevante
                </label>

                <div class="professor-campo">
                  <label :for="`acao-pontos-${cenario.id}`">
                    Pontos
                  </label>

                  <input
                    :id="`acao-pontos-${cenario.id}`"
                    v-model.number="formulariosConteudo[cenario.id].acao.pontos"
                    type="number"
                    min="0"
                    :disabled="!formulariosConteudo[cenario.id].acao.relevante"
                    required
                  >
                </div>

              </div>

              <p class="professor-campo-ajuda">
                Investigações irrelevantes não concedem pontos.
              </p>

              <div class="professor-formulario-acoes">
                <button
                  type="submit"
                  class="professor-botao-principal"
                  :disabled="salvandoConteudo"
                >
                  {{ salvandoConteudo ? 'Salvando...' : 'Adicionar investigação' }}
                </button>
              </div>

            </form>

            <!-- Formulário de dica -->
            <form
              v-if="conteudoAberto(cenario, 'dica')"
              class="professor-conteudo-formulario"
              @submit.prevent="adicionarDica(cenario)"
            >

              <h4>Nova dica</h4>

              <div class="professor-formulario-grade">

                <div class="professor-campo">
                  <label :for="`dica-nivel-${cenario.id}`">
                    Nível
                  </label>

                  <input
                    :id="`dica-nivel-${cenario.id}`"
                    v-model.number="formulariosConteudo[cenario.id].dica.nivel"
                    type="number"
                    min="1"
                    readonly
                    required
                  >
                </div>

              </div>

              <p class="professor-campo-ajuda">
                As dicas são progressivas: o nível é o próximo da
                sequência do cenário.
              </p>

              <div class="professor-campo">
                <label :for="`dica-texto-${cenario.id}`">
                  Texto da dica
                </label>

                <textarea
                  :id="`dica-texto-${cenario.id}`"
                  v-model="formulariosConteudo[cenario.id].dica.texto"
                  rows="3"
                  placeholder="Orientação apresentada ao aluno..."
                  required
                ></textarea>
              </div>

              <div class="professor-formulario-acoes">
                <button
                  type="submit"
                  class="professor-botao-principal"
                  :disabled="salvandoConteudo"
                >
                  {{ salvandoConteudo ? 'Salvando...' : 'Adicionar dica' }}
                </button>
              </div>

            </form>

            <!-- Formulário de diagnóstico -->
            <form
              v-if="conteudoAberto(cenario, 'diagnostico')"
              class="professor-conteudo-formulario"
              @submit.prevent="adicionarDiagnostico(cenario)"
            >

              <h4>Novo diagnóstico</h4>

              <div class="professor-campo">
                <label :for="`diagnostico-descricao-${cenario.id}`">
                  Descrição da alternativa
                </label>

                <input
                  :id="`diagnostico-descricao-${cenario.id}`"
                  v-model="formulariosConteudo[cenario.id].diagnostico.descricao"
                  type="text"
                  maxlength="255"
                  placeholder="Ex.: Fonte de alimentação queimada"
                  required
                >
              </div>

              <label class="professor-campo-checkbox">
                <input
                  v-model="formulariosConteudo[cenario.id].diagnostico.correto"
                  type="checkbox"
                >
                É o diagnóstico correto
              </label>

              <p class="professor-campo-ajuda">
                Cada cenário pode ter somente um diagnóstico correto.
              </p>

              <div class="professor-campo">
                <label :for="`diagnostico-explicacao-${cenario.id}`">
                  Explicação
                </label>

                <textarea
                  :id="`diagnostico-explicacao-${cenario.id}`"
                  v-model="formulariosConteudo[cenario.id].diagnostico.explicacao"
                  rows="3"
                  placeholder="Explicação apresentada após a resposta..."
                  required
                ></textarea>
              </div>

              <div class="professor-formulario-acoes">
                <button
                  type="submit"
                  class="professor-botao-principal"
                  :disabled="salvandoConteudo"
                >
                  {{ salvandoConteudo ? 'Salvando...' : 'Adicionar diagnóstico' }}
                </button>
              </div>

            </form>

          </article>

        </div>

      </section>

    </main>

    <AppFooter />

  </div>
</template>

<style scoped>
.pagina-professor {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.conteudo-professor {
  width: min(1100px, 92%);
  margin: 0 auto;
  padding: 40px 0;
  flex: 1;
}

/* Apresentação */
.professor-apresentacao {
  margin-bottom: 30px;
}

.professor-etiqueta {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 1px;
  color: #64748b;
}

.professor-apresentacao h1 {
  margin: 10px 0;
  color: #1e293b;
  font-size: 30px;
}

.professor-apresentacao p {
  color: #64748b;
  margin: 0;
}

/* Indicadores */
.professor-indicadores {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 40px;
}

.professor-indicador {
  display: flex;
  align-items: center;
  gap: 15px;
  padding: 22px;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
}

.professor-indicador > span {
  font-size: 25px;
}

.professor-indicador p {
  margin: 0 0 7px;
  color: #64748b;
  font-size: 13px;
}

.professor-indicador strong {
  color: #1e293b;
  font-size: 25px;
}

/* Cabeçalho da listagem */
.professor-cenarios-cabecalho {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 22px;
}

.professor-cenarios-cabecalho h2 {
  margin: 0 0 7px;
  color: #1e293b;
  font-size: 22px;
}

.professor-cenarios-cabecalho p {
  margin: 0;
  color: #64748b;
  font-size: 14px;
}

.professor-atualizar,
.professor-estado button {
  padding: 10px 16px;
  border: 1px solid #dbe2ea;
  border-radius: 8px;
  background-color: #ffffff;
  color: #334155;
  cursor: pointer;
}

.professor-atualizar:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Estados */
.professor-estado {
  padding: 35px 20px;
  text-align: center;
  color: #64748b;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
}

.professor-estado button {
  margin-top: 10px;
}

.professor-vazio > span {
  font-size: 35px;
}

.professor-vazio h3 {
  color: #334155;
}

/* Lista e cards */
.professor-lista {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.professor-cenario-card {
  padding: 22px;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 14px;
}

.professor-cenario-topo {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.professor-categoria {
  color: #64748b;
  font-size: 12px;
}

.professor-cenario-topo h3 {
  margin: 7px 0;
  color: #1e293b;
  font-size: 17px;
}

.professor-status-ativo,
.professor-status-inativo {
  font-size: 12px;
  white-space: nowrap;
}

.professor-status-ativo {
  color: #15803d;
}

.professor-status-inativo {
  color: #b45309;
}

.professor-cenario-descricao {
  min-height: 55px;
  margin: 12px 0;
  color: #64748b;
  font-size: 13px;
  line-height: 1.5;
}

.professor-cenario-dificuldade {
  color: #64748b;
  font-size: 13px;
}

.professor-cenario-dificuldade strong {
  color: #334155;
  text-transform: capitalize;
}

/* Quantidade de conteúdos */
.professor-conteudos {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin-top: 20px;
  padding-top: 17px;
  border-top: 1px solid #e5e7eb;
}

.professor-conteudos div {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.professor-conteudos strong {
  color: #1e293b;
  font-size: 19px;
}

.professor-conteudos span {
  color: #64748b;
  font-size: 11px;
}

/* Ações do cabeçalho da listagem */
.professor-acoes-cabecalho {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.professor-novo-cenario,
.professor-botao-principal {
  padding: 10px 16px;
  border: 1px solid #1e293b;
  border-radius: 8px;
  background-color: #1e293b;
  color: #ffffff;
  cursor: pointer;
}

.professor-botao-secundario {
  padding: 10px 16px;
  border: 1px solid #dbe2ea;
  border-radius: 8px;
  background-color: #ffffff;
  color: #334155;
  cursor: pointer;
}

.professor-botao-principal:disabled,
.professor-botao-secundario:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Mensagens de sucesso e erro */
.professor-mensagem {
  margin: 16px 0;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
}

.professor-mensagem-sucesso {
  background-color: #f0fdf4;
  border: 1px solid #bbf7d0;
  color: #15803d;
}

.professor-mensagem-erro {
  background-color: #fef2f2;
  border: 1px solid #fecaca;
  color: #b91c1c;
}

/* Formulário de cadastro de cenário */
.professor-formulario {
  margin-bottom: 40px;
  padding: 22px;
  background-color: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 14px;
}

.professor-formulario h2 {
  margin: 0 0 7px;
  color: #1e293b;
  font-size: 20px;
}

.professor-formulario-descricao {
  margin: 0 0 20px;
  color: #64748b;
  font-size: 14px;
  line-height: 1.5;
}

.professor-formulario-grade {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.professor-campo {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 14px;
}

.professor-campo label {
  color: #334155;
  font-size: 13px;
  font-weight: 600;
}

.professor-campo input,
.professor-campo select,
.professor-campo textarea {
  padding: 10px 12px;
  border: 1px solid #dbe2ea;
  border-radius: 8px;
  background-color: #ffffff;
  color: #1e293b;
  font: inherit;
  font-size: 14px;
}

.professor-campo input:disabled {
  background-color: #f8fafc;
  color: #94a3b8;
}

.professor-campo-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  color: #334155;
  font-size: 14px;
  cursor: pointer;
}

.professor-campo-ajuda {
  margin: 0 0 14px;
  color: #64748b;
  font-size: 12px;
}

.professor-formulario-acoes {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

/* Conteúdo e ativação dentro do card */
.professor-rascunho-orientacao {
  margin: 16px 0 0;
  color: #b45309;
  font-size: 13px;
  line-height: 1.5;
}

.professor-cenario-acoes {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 18px;
}

.professor-conteudo-formulario {
  margin-top: 18px;
  padding-top: 17px;
  border-top: 1px solid #e5e7eb;
}

.professor-conteudo-formulario h4 {
  margin: 0 0 14px;
  color: #1e293b;
  font-size: 15px;
}

.professor-conteudo-formulario .professor-formulario-grade {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

@media (max-width: 750px) {
  .professor-indicadores {
    grid-template-columns: 1fr;
  }

  .professor-formulario-grade,
  .professor-conteudo-formulario .professor-formulario-grade {
    grid-template-columns: 1fr;
  }

  .professor-lista {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 500px) {
  .professor-apresentacao h1 {
    font-size: 24px;
  }

  .professor-cenarios-cabecalho {
    align-items: flex-start;
    flex-direction: column;
  }

  .professor-cenario-topo {
    flex-direction: column;
  }
}
</style>
