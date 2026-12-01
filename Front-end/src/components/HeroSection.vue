<!--
  Componente responsável pela apresentação inicial do TECHFIX AI.

  Apresenta a proposta educacional da aplicação e disponibiliza
  o botão que permite ao usuário explorar os estudos de caso.

  Principais responsabilidades:
  - Apresentar a mensagem principal do sistema.
  - Exibir a descrição da aplicação.
  - Indicar o estado de carregamento dos cenários.
  - Emitir um evento para iniciar a exploração dos cenários.
  - Apresentar elementos visuais relacionados ao aprendizado prático.
-->
<script setup>
/**
 * Propriedades recebidas pelo componente.
 *
 * @property {string} descricao
 * Texto utilizado para apresentar a proposta da aplicação.
 * Valor padrão: string vazia.
 *
 * @property {boolean} carregando
 * Indica se os cenários estão sendo carregados.
 * Quando verdadeiro, desabilita o botão de exploração.
 * Valor padrão: false.
 */
defineProps({
  descricao: {
    type: String,
    default: ''
  },
  carregando: {
    type: Boolean,
    default: false
  }
})
/**
 * Evento emitido pelo componente quando o usuário solicita
 * a exploração dos estudos de caso.
 *
 * O componente pai recebe esse evento e executa a ação
 * correspondente ao início do aprendizado.
 *
 * @event explorar
 */
const emit = defineEmits(['explorar'])
</script>

<template>
  <!--
  Estrutura visual da apresentação inicial.

  Organiza o conteúdo textual, o botão de exploração
  e a ilustração decorativa do sistema.
-->
  <section class="hero">
    <div class="hero-texto">
      <span class="etiqueta">
        <span aria-hidden="true">✦</span>
        APRENDA FAZENDO
      </span>

      <h1>
        Diagnostique.
        <span>Aprenda.</span>
        Evolua.
      </h1>

      <p>{{ descricao }}</p>

      <button
        type="button"
        class="botao-principal"
        :disabled="carregando"
        @click="emit('explorar')"
      >
        {{ carregando ? 'Carregando cenários...' : 'Explorar cenários' }}
        <span aria-hidden="true">→</span>
      </button>

      <div class="texto-apoio">
        <span aria-hidden="true">✓</span>
        Aprendizado prático para estudantes e professores
      </div>
    </div>

    <div class="hero-visual" aria-hidden="true">
      <div class="circulo circulo-grande"></div>
      <div class="circulo circulo-pequeno"></div>

      <div class="monitor">
        <div class="monitor-topo">
          <span></span>
          <span></span>
          <span></span>
        </div>

        <div class="monitor-conteudo">
          <div class="monitor-icone">PC</div>

          <div class="linha linha-longa"></div>
          <div class="linha linha-media"></div>

          <div class="monitor-blocos">
            <div></div>
            <div></div>
            <div></div>
          </div>
        </div>

        <div class="monitor-base"></div>
      </div>

      <div class="flutuante">
        <span class="flutuante-icone">✓</span>

        <div>
          <strong>Mão na massa!</strong>
          <small>Aprenda na prática</small>
        </div>
      </div>
    </div>
  </section>
</template>
