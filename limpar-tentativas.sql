-- TechFix AI — limpar todas as tentativas (2026-12-28)
--
-- Uso: rodar uma vez no banco techfixai, depois do
-- atualizar-pontuacao.sql, para começar do zero na nova escala
-- (fácil 30 / médio 40 / difícil 50).
--
-- O que apaga: todas as tentativas de todos os usuários, junto com
-- as investigações feitas, dicas usadas e respostas de diagnóstico
-- ligadas a elas (apagadas em cascata pelas chaves estrangeiras).
-- O que NÃO apaga: usuários, cenários, ações, dicas e diagnósticos.
--
-- Atenção: não tem volta. Pontuações e histórico zeram para todo mundo.

USE techfixai;

-- Quantas tentativas existem antes da limpeza:
SELECT COUNT(*) AS tentativas_antes FROM tentativa;

DELETE FROM tentativa;

-- Conferência: tudo tem que voltar 0.
SELECT
    (SELECT COUNT(*) FROM tentativa) AS tentativas,
    (SELECT COUNT(*) FROM acao_tentativa) AS investigacoes,
    (SELECT COUNT(*) FROM dica_tentativa) AS dicas_usadas,
    (SELECT COUNT(*) FROM resposta_diagnostico) AS respostas;
