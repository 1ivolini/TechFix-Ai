<script setup>
import {
  ref,
  computed,
  watch
} from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  consultarCenario,
  listarCenarios
} from '../services/cenarioService.js'

import { useTentativas } from '../composables/useTentativas.js'

const route = useRoute()
const router = useRouter()

const tentativaId = computed(() => route.params.tentativaId)
const cenarioId = computed(() => route.params.cenarioId)

// Gerenciamento das tentativas.
const {
  tentativa,
  iniciarTentativa,
  restaurarTentativa,
  registrarAcao,
  registrandoAcao,
  acoesRegistradas,

  solicitarDica,
  dicasSolicitadas,
  carregandoDica,
  erroDica,

  diagnosticosRespondidos,
  resultadoDiagnostico,
  avaliandoDiagnostico,
  erroDiagnostico,
  avaliarDiagnostico

} = useTentativas()
// Estados da navegação entre os casos.
const carregandoProximoCaso = ref(false)
const mensagemNavegacao = ref('')
// Verificar se existe um caso anterior no histórico.
const temCasoAnterior = ref(false)
// Dados do cenário.
const cenario = ref(null)
const acoes = ref([])
// Alternativas de diagnóstico do cenário.
const diagnosticos = ref([])


// Lista de cenários disponíveis.
const cenariosDisponiveis = ref([])

// Identificar a posição do cenário atual.
const indiceCasoAtual = computed(() => {
  return cenariosDisponiveis.value.findIndex(
    item => Number(item.id) === Number(cenarioId.value)
  )
})

// Número do caso atual.
const numeroCasoAtual = computed(() => {
  return indiceCasoAtual.value >= 0
    ? indiceCasoAtual.value + 1
    : 1
})

// Quantidade de casos disponíveis.
const totalCenarios = computed(() => {
  return cenariosDisponiveis.value.length || 4
})

// Porcentagem da posição na sequência.
const progressoCaso = computed(() => {
  return Math.round(
    (numeroCasoAtual.value / totalCenarios.value) * 100
  )
})
// Estados da consulta.
const carregando = ref(false)
const erro = ref('')

// Estados das ações.
const resultadoAcao = ref(null)
const erroAcao = ref('')
// Identificar a imagem correspondente ao cenário.
const imagemCenario = computed(() => {
  if (!cenario.value?.titulo) return null

  const titulo = cenario.value.titulo
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

  // 1. Computador desliga sozinho.
  if (titulo.includes('desliga sozinho')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  // 2. Computador lento.
  if (titulo.includes('computador lento')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  // 3. Superaquecimento do computador.
  if (titulo.includes('superaquecimento')) {
    return '/images/casos/caso-superaquecimento.png'
  }

  // 4. Computador não liga.
  if (titulo.includes('nao liga')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  // Cenários anteriores, caso ainda sejam utilizados.
  if (titulo.includes('reinicia')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  if (titulo.includes('video')) {
    return '/images/casos/caso-computador-reinicia-sozinho.png'
  }

  return null
})

// Consultar os dados do cenário no Flask.
async function carregarCenario() {
  carregando.value = true
  erro.value = ''

  try {
    const resultado = await consultarCenario(cenarioId.value)

    cenario.value = resultado.cenario
    acoes.value = resultado.acoes
    diagnosticos.value = resultado.diagnosticos || []
    // Consultar a lista para atualizar o indicador de progresso.
try {
  const respostaCenarios = await listarCenarios()

  cenariosDisponiveis.value = Array.isArray(respostaCenarios)
    ? respostaCenarios
    : respostaCenarios.cenarios || []

} catch (erroLista) {
  console.warn(
    'Não foi possível atualizar a lista de cenários:',
    erroLista
  )
}
  } catch (error) {
    console.error('Erro ao carregar cenário:', error)

    erro.value =
      error.message || 'Não foi possível carregar o cenário.'

  } finally {
    carregando.value = false
  }
}

// Registrar uma ação realizada pelo aluno.
async function investigarAcao(acao) {
  erroAcao.value = ''
  resultadoAcao.value = null

  try {
    const resultado = await registrarAcao(
      tentativaId.value,
      acao.id
    )

    resultadoAcao.value = resultado

  } catch (error) {
    console.error('Erro ao registrar ação:', error)

    erroAcao.value =
      error.message || 'Não foi possível registrar a ação.'
  }
}

// Solicitar a próxima dica do cenário.
async function solicitarProximaDica() {
  if (carregandoDica.value || registrandoAcao.value) return

  erroDica.value = ''

  try {
    await solicitarDica(tentativaId.value)

  } catch (error) {
    console.error('Erro ao solicitar dica:', error)
  }
}
// Avaliar o diagnóstico escolhido pelo aluno.
// Avaliar o diagnóstico escolhido pelo aluno.
async function responderDiagnostico(diagnostico) {
  if (
    avaliandoDiagnostico.value ||
    tentativa.value?.concluida ||
    diagnosticosRespondidos.value.includes(Number(diagnostico.id))
  ) {
    return
  }

  mensagemNavegacao.value = ''

  try {
    const resultado = await avaliarDiagnostico(
      tentativaId.value,
      Number(diagnostico.id)
    )

    // Se o diagnóstico estiver correto, concluir o desafio.
    if (resultado.tentativa_concluida) {
      const ultimoCaso =
        indiceCasoAtual.value >= totalCenarios.value - 1

      mensagemNavegacao.value = ultimoCaso
        ? 'Parabéns! Você concluiu todos os estudos de caso!'
        : 'Diagnóstico correto! Seu desafio foi concluído. Clique em "Próximo caso" quando estiver pronto.'
    }

  } catch (error) {
    console.error('Erro ao avaliar diagnóstico:', error)
  }
}
// Carregar os dados quando a tela for aberta.
// Atualizar a tela quando o cenário ou a tentativa mudar.
// Verificar se a rota anterior corresponde a outro estudo de caso.
function atualizarDisponibilidadeCasoAnterior() {
  const rotaAnterior = router.options.history.state.back

  temCasoAnterior.value = Boolean(
    typeof rotaAnterior === 'string' &&
    router.resolve(rotaAnterior).name === 'simulacao'
  )
}

// Recuperar os dados da tentativa atual.
async function restaurarTentativaAtual() {
  try {
    await restaurarTentativa(tentativaId.value)

  } catch (error) {
    console.error(
      'Erro ao recuperar a tentativa:',
      error
    )
  }
}

// Voltar para o estudo de caso anterior.
function irParaCasoAnterior() {
  if (
    !temCasoAnterior.value ||
    registrandoAcao.value ||
    carregandoDica.value ||
    carregandoProximoCaso.value
  ) {
    return
  }

  router.back()
}
watch(
  () => [
    route.params.tentativaId,
    route.params.cenarioId
  ],
  async () => {

  

    // Limpar os resultados da tela.
    resultadoAcao.value = null
    erroAcao.value = ''
    mensagemNavegacao.value = ''

    // Limpar as alternativas do cenário anterior.
    diagnosticos.value = []

    // Atualizar a disponibilidade do botão anterior.
    atualizarDisponibilidadeCasoAnterior()

    // Carregar o cenário e restaurar sua tentativa.
    await Promise.all([
      carregarCenario(),
      restaurarTentativaAtual()
    ])

  },
  { immediate: true }
)
// Abrir o próximo estudo de caso.

async function irParaProximoCaso() {
  if (carregandoProximoCaso.value) return

  // Verificar se o diagnóstico foi concluído.
  if (!tentativa.value?.concluida) {
    mensagemNavegacao.value =
      'Conclua o diagnóstico corretamente antes de avançar.'
    return
  }

  

  carregandoProximoCaso.value = true
  mensagemNavegacao.value = ''

  try {
    // Consultar os cenários disponíveis.
    const resposta = await listarCenarios()

    const listaCenarios = Array.isArray(resposta)
      ? resposta
      : resposta.cenarios || []

    // Identificar a posição do cenário atual.
    const indiceAtual = listaCenarios.findIndex(
      item => Number(item.id) === Number(cenarioId.value)
    )

    if (indiceAtual === -1) {
      throw new Error(
        'Não foi possível identificar o estudo de caso atual.'
      )
    }

    // Selecionar o próximo cenário.
    const proximoCenario = listaCenarios[indiceAtual + 1]

    if (!proximoCenario) {
      mensagemNavegacao.value =
        'Você chegou ao último estudo de caso disponível!'
      return
    }

    // Criar uma nova tentativa para o próximo caso.
    const novaTentativa = await iniciarTentativa(
      proximoCenario.id
    )

    // Abrir o próximo estudo de caso.
    await router.push({
      name: 'simulacao',
      params: {
        tentativaId: novaTentativa.tentativa_id,
        cenarioId: proximoCenario.id
      }
    })

  } catch (error) {
    console.error(
      'Erro ao avançar para o próximo caso:',
      error
    )

    mensagemNavegacao.value =
      error.message || 'Não foi possível abrir o próximo caso.'

  } finally {
    carregandoProximoCaso.value = false
  }
}


</script>

<template>
  <main class="simulacao-pagina">

    <div class="simulacao-conteudo">
      <!-- Navegação entre os estudos de caso -->
<!-- Navegação principal -->
<nav class="simulacao-navegacao">

  <div class="nav-esquerda">
    <RouterLink to="/" class="botao-voltar-menu">
      ← Voltar ao menu
    </RouterLink>
  </div>

 <div class="nav-identidade">

  <span class="nav-logo">TECHFIX AI</span>

  <span class="nav-descricao">
    Área de aprendizado
  </span>

  <div class="nav-progresso-info">
    <span>
      Caso {{ numeroCasoAtual }} de {{ totalCenarios }}
    </span>

    <strong>{{ progressoCaso }}%</strong>
  </div>

  <div
    class="nav-progresso-trilho"
    role="progressbar"
    :aria-valuenow="progressoCaso"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-label="`Caso ${numeroCasoAtual} de ${totalCenarios}`"
  >
    <span
      class="nav-progresso-preenchimento"
      :style="{ width: `${progressoCaso}%` }"
    ></span>
  </div>

</div>

  <div class="nav-direita">

  <button
    type="button"
    class="botao-caso-anterior"
   :disabled="
  !temCasoAnterior ||
  !tentativa?.concluida ||
  carregandoProximoCaso ||
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico
"
    @click="irParaCasoAnterior"
  >
    ← Caso anterior
  </button>

  <button
    type="button"
    class="botao-proximo-caso"
   :disabled="
  !tentativa?.concluida ||
  carregandoProximoCaso ||
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico ||
  indiceCasoAtual < 0 ||
  indiceCasoAtual >= totalCenarios - 1
"
    @click="irParaProximoCaso"
  >
    {{
      carregandoProximoCaso
        ? 'Abrindo...'
        : 'Próximo caso →'
    }}
  </button>

</div>

</nav>

<p
  v-if="mensagemNavegacao"
  class="mensagem-navegacao"
  role="status"
>
  {{ mensagemNavegacao }}
</p>
      <!-- Identificação do sistema -->
      

      <!-- Carregamento -->
      <div v-if="carregando" class="estado-pagina">
        <h1>Preparando seu desafio...</h1>
        <p>Estamos organizando as informações do estudo de caso.</p>
      </div>

      <!-- Erro ao carregar -->
      <div v-else-if="erro" class="estado-pagina">
        <h1>Não foi possível carregar o desafio.</h1>
        <p>{{ erro }}</p>

        <button
          type="button"
          class="botao-investigar"
          @click="carregarCenario"
        >
          Tentar novamente
        </button>
      </div>

      <!-- Conteúdo do cenário -->
      <template v-else-if="cenario">

        <!-- Apresentação do estudo de caso -->
        <section class="caso-apresentacao">

          <div class="caso-texto">

            <span class="caso-selo">
              Estudo de caso
            </span>

            <span
              v-if="cenario.categoria"
              class="caso-categoria"
            >
              {{ cenario.categoria }}
            </span>

            <h1>{{ cenario.titulo }}</h1>

            <p class="caso-descricao">
              {{ cenario.descricao }}
            </p>

            <div class="caso-missao">
              <strong>Sua missão</strong>

              <p>
                Investigue as opções disponíveis e descubra
                o que pode estar causando esse problema.
              </p>
            </div>

            <span
              v-if="cenario.dificuldade"
              class="caso-dificuldade"
            >
              Nível do desafio: {{ cenario.dificuldade }}
            </span>

          </div>

          <!-- Imagem ilustrativa -->
          <div class="caso-imagem">

            <img
              v-if="imagemCenario"
              :src="imagemCenario"
              :alt="`Ilustração: ${cenario.titulo}`"
            />

            <div v-else class="caso-imagem-indisponivel">
              <span>Ilustração do desafio</span>
              <p>
                Uma imagem para este estudo de caso será adicionada em breve.
              </p>
            </div>

          </div>

        </section>

        <!-- Investigação -->
        <section class="simulacao-secao investigacao-secao">

          <div class="secao-titulo investigacao-titulo">
            <h2>Vamos investigar?</h2>

            <p>
              Escolha uma opção para começar a descobrir o que aconteceu.
            </p>
          </div>

<!-- Ajuda durante a investigação -->
<div class="investigacao-ajuda">

  <div class="investigacao-ajuda-texto">
    <strong>Precisa de uma orientação?</strong>

    <p>
      Solicite uma dica para encontrar pistas sobre o problema.
    </p>
  </div>

  <button
    type="button"
    class="botao-dica"
   :disabled="
  carregandoDica ||
  registrandoAcao ||
  avaliandoDiagnostico ||
  tentativa?.concluida ||
  dicasSolicitadas.length >= 4
"
    @click="solicitarProximaDica"
  >
    <span aria-hidden="true">💡</span>

    {{
  carregandoDica
    ? 'Buscando dica...'
    : tentativa?.concluida
      ? 'Desafio concluído'
      : dicasSolicitadas.length >= 4
        ? 'Todas as dicas foram exibidas'
        : dicasSolicitadas.length
          ? 'Solicitar próxima dica'
          : 'Solicitar dica'
}}
  </button>

</div>

<!-- Erro ao solicitar dica -->
<div
  v-if="erroDica"
  class="resultado-acao resultado-erro"
  role="alert"
>
  {{ erroDica }}
</div>

<!-- Dicas recebidas -->
<div
  v-if="dicasSolicitadas.length"
  class="dicas-lista"
  aria-live="polite"
>

  <article
    v-for="dica in dicasSolicitadas"
    :key="dica.nivel"
    class="dica-card"
  >

    <div class="dica-cabecalho">
      <strong>💡 Dica {{ dica.nivel }}</strong>
    </div>

    <p>{{ dica.texto }}</p>

  </article>

</div>


          <div
            v-if="acoes.length"
            class="investigacao-lista"
          >

            <article
              v-for="acao in acoes"
              :key="acao.id"
              class="investigacao-card"
            >

              <div class="investigacao-texto">
                <h3>{{ acao.descricao }}</h3>
              </div>

              <button
                type="button"
                class="botao-investigar"
                :disabled="
  registrandoAcao ||
  carregandoDica ||
  avaliandoDiagnostico ||
  carregandoProximoCaso ||
  tentativa?.concluida ||
  acoesRegistradas.some(
    registro => Number(registro.acao_id) === Number(acao.id)
  )
"
                @click="investigarAcao(acao)"
              >
                {{
  registrandoAcao
    ? 'Investigando...'
    : tentativa?.concluida
      ? 'Desafio concluído'
      : acoesRegistradas.some(
          registro => Number(registro.acao_id) === Number(acao.id)
        )
        ? 'Já investigada'
        : 'Investigar'
}}
              </button>

            </article>

          </div>

          <p v-else class="mensagem-vazia">
            Nenhuma opção de investigação está disponível neste momento.
          </p>

          <!-- Erro ao investigar -->
          <div
            v-if="erroAcao"
            class="resultado-acao resultado-erro"
            role="alert"
          >
            {{ erroAcao }}
          </div>

          <!-- Resultado da investigação -->
          <div
            v-if="resultadoAcao"
            class="resultado-acao"
            role="status"
          >

            <h3>O que você descobriu?</h3>

            <p>{{ resultadoAcao.resultado }}</p>

            <p>
              {{
                resultadoAcao.relevante
                  ? 'Essa investigação trouxe uma pista importante!'
                  : 'Essa investigação não ajudou diretamente a identificar o problema. Continue tentando!'
              }}
            </p>

            <div class="resultado-pontos">
              <span>Pontos conquistados</span>

              <strong>
                +{{ resultadoAcao.pontos_obtidos }} pontos
              </strong>
            </div>

          </div>

        </section>

<!-- Seleção do diagnóstico -->
<section
  v-if="diagnosticos.length"
  class="simulacao-secao diagnostico-secao"
>
  <div class="secao-titulo diagnostico-titulo">
    <h2>Qual é o diagnóstico?</h2>

    <p>
      Com base nas suas investigações, escolha a alternativa que
      melhor explica o problema apresentado.
    </p>
  </div>

  <div class="diagnostico-lista">

    <article
      v-for="diagnostico in diagnosticos"
      :key="diagnostico.id"
      class="diagnostico-card"
    >
      <div class="diagnostico-texto">
        <h3>{{ diagnostico.descricao }}</h3>
      </div>

      <button
        type="button"
        class="botao-diagnostico"
        :disabled="
  avaliandoDiagnostico ||
  tentativa?.concluida ||
  diagnosticosRespondidos.includes(Number(diagnostico.id))
"
        @click="responderDiagnostico(diagnostico)"
      >
        {{
          avaliandoDiagnostico
            ? 'Avaliando...'
            : diagnosticosRespondidos.includes(Number(diagnostico.id))
              ? 'Já respondida'
              : 'Escolher diagnóstico'
        }}
      </button>
    </article>

  </div>
</section>

<!-- Erro na avaliação -->
<div
  v-if="erroDiagnostico"
  class="resultado-acao resultado-erro"
  role="alert"
>
  {{ erroDiagnostico }}
</div>

<!-- Feedback da resposta -->
<div
  v-if="resultadoDiagnostico"
  class="feedback-diagnostico"
  :class="resultadoDiagnostico.diagnostico_correto
    ? 'feedback-correto'
    : 'feedback-incorreto'"
  aria-live="polite"
>
  <h3>
    {{
      resultadoDiagnostico.diagnostico_correto
        ? 'Parabéns! Diagnóstico correto!'
        : 'Não foi dessa vez! Tente novamente.'
    }}
  </h3>

  <p>
    <strong>Diagnóstico escolhido:</strong>
    {{ resultadoDiagnostico.diagnostico }}
  </p>

  <p>
    {{ resultadoDiagnostico.explicacao }}
  </p>

  <div class="feedback-pontuacao">
    <span>
      Pontuação atual:
    </span>

    <strong>
      {{ resultadoDiagnostico.pontuacao }} pontos
    </strong>
  </div>

  <p v-if="resultadoDiagnostico.penalidade > 0">
    Foram descontados
    {{ resultadoDiagnostico.penalidade }} pontos
    por esta resposta incorreta.
  </p>

 <p v-if="resultadoDiagnostico.tentativa_concluida">
  Seu desafio foi concluído! As investigações e as dicas foram
  bloqueadas. Clique em "Próximo caso" quando estiver pronto.
</p>

  <p v-else>
    Analise a explicação e escolha outra alternativa.
    Sua investigação continua aberta!
  </p>
</div>

        <!-- Histórico da investigação -->
        <section
          v-if="acoesRegistradas.length"
          class="simulacao-secao historico-secao"
        >

          <h2>Suas investigações</h2>

          <div class="historico-lista">

            <article
              v-for="(registro, indice) in acoesRegistradas"
              :key="registro.registro_id || indice"
              class="historico-item"
            >

              <span>
                {{ registro.acao }}
              </span>

              <strong>
                +{{ registro.pontos_obtidos }} pontos
              </strong>

            </article>

          </div>

        </section>

      </template>

   
    </div>

  </main>
</template>