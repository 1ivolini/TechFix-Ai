
<script setup>
import { onMounted, computed, ref } from 'vue'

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
  cadastrarCenario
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

    mensagemSucesso.value = 'Cenário cadastrado com sucesso!'

    limparFormulario()

    mostrarFormulario.value = false

  } catch (error) {
    console.error('Erro ao cadastrar cenário:', error)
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
            <p>Cenários desativados</p>
            <strong>{{ cenariosInativos }}</strong>
          </div>
        </article>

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

          <button
            type="button"
            class="professor-atualizar"
            :disabled="carregandoCenarios"
            @click="atualizarCenarios"
          >
            {{ carregandoCenarios ? 'Atualizando...' : '↻ Atualizar' }}
          </button>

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
                {{ cenario.ativo ? 'Ativo' : 'Desativado' }}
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

@media (max-width: 750px) {
  .professor-indicadores {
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
