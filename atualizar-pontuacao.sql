-- ============================================================================
-- TechFix AI — atualização da escala de pontuação (28/12/2026)
-- Escala escolhida: fácil vale no máximo 30, médio 40 e difícil 50
-- (soma dos pontos das ações relevantes de cada cenário do seed).
--
-- Como usar: execute este arquivo UMA vez no banco `techfixai` já existente
-- (ex.: no MySQL Workbench ou com: mysql -u root -p techfixai < atualizar-pontuacao.sql).
-- Ele é idempotente: rodar de novo não muda nada, só reaplica os mesmos valores.
-- Cada UPDATE casa pelo título do cenário + descrição da ação e só mexe em
-- cenários do seed (criado_por IS NULL) — cenários criados por professor
-- não são alterados. Ações irrelevantes continuam valendo 0.
-- Atenção: pontuações de tentativas antigas já registradas continuam na
-- escala anterior; este script só muda os pontos das ações daqui pra frente.
-- No fim há uma consulta de conferência com os máximos por cenário.
-- ============================================================================

USE techfixai;


-- Computador desliga sozinho

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'Computador desliga sozinho'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o cabo de alimentação e a tomada';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'Computador desliga sozinho'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar as temperaturas e as ventoinhas';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 24
WHERE c.titulo = 'Computador desliga sozinho'
  AND c.criado_por IS NULL
  AND a.descricao = 'Testar com uma fonte compatível e funcional';


-- Computador lento

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 20
WHERE c.titulo = 'Computador lento'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o uso de CPU e memória no Gerenciador de Tarefas';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 7
WHERE c.titulo = 'Computador lento'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o espaço disponível no armazenamento';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 13
WHERE c.titulo = 'Computador lento'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar os programas iniciados com o sistema';


-- Superaquecimento do computador

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 20
WHERE c.titulo = 'Superaquecimento do computador'
  AND c.criado_por IS NULL
  AND a.descricao = 'Inspecionar as entradas de ar e o dissipador';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 7
WHERE c.titulo = 'Superaquecimento do computador'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o funcionamento das ventoinhas';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 13
WHERE c.titulo = 'Superaquecimento do computador'
  AND c.criado_por IS NULL
  AND a.descricao = 'Monitorar a temperatura do processador';


-- Computador não liga

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 7
WHERE c.titulo = 'Computador não liga'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o cabo de alimentação e a tomada';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 20
WHERE c.titulo = 'Computador não liga'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar a conexão do botão de ligar na placa-mãe';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 13
WHERE c.titulo = 'Computador não liga'
  AND c.criado_por IS NULL
  AND a.descricao = 'Testar a fonte de alimentação com equipamento adequado';


-- Conecta no Wi-Fi, mas não abre nenhum site

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 3
WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site'
  AND c.criado_por IS NULL
  AND a.descricao = 'Testar outro site e outro navegador';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 6
WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site'
  AND c.criado_por IS NULL
  AND a.descricao = 'Fazer ping no roteador';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 6
WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site'
  AND c.criado_por IS NULL
  AND a.descricao = 'Fazer ping em um endereço IP externo (8.8.8.8)';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 7
WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site'
  AND c.criado_por IS NULL
  AND a.descricao = 'Fazer ping em um nome de site';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar a configuração de rede com ipconfig /all';


-- A atualização sempre trava em 73% e desfaz tudo

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 4
WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o espaço livre em disco';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 9
WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo'
  AND c.criado_por IS NULL
  AND a.descricao = 'Abrir o histórico de atualizações';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 4
WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo'
  AND c.criado_por IS NULL
  AND a.descricao = 'Rodar a solução de problemas do Windows Update';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 9
WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar arquivos do sistema com sfc /scannow';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 14
WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo'
  AND c.criado_por IS NULL
  AND a.descricao = 'Inspecionar a pasta de cache do Windows Update';


-- O antivírus desligou sozinho e o navegador abre sites estranhos

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos'
  AND c.criado_por IS NULL
  AND a.descricao = 'Tentar reativar o antivírus';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar as extensões do navegador';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 8
WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar os programas instalados';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 13
WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar as tarefas agendadas';

UPDATE acao a
JOIN cenario c ON c.id = a.cenario_id
SET a.pontos = 13
WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos'
  AND c.criado_por IS NULL
  AND a.descricao = 'Verificar o arquivo hosts';


-- ============================================================================
-- Conferência: máximo (soma das ações relevantes) por cenário do seed.
-- Esperado: fácil = 30, cada médio = 40, difícil = 50.
-- ============================================================================
SELECT c.titulo, c.dificuldade, SUM(a.pontos) AS maximo
FROM cenario c
JOIN acao a ON a.cenario_id = c.id AND a.relevante = 1
WHERE c.criado_por IS NULL
GROUP BY c.id, c.titulo, c.dificuldade
ORDER BY FIELD(c.dificuldade, 'facil', 'medio', 'dificil'), c.titulo;
