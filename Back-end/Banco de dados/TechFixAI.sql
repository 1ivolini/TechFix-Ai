-- ============================================================================
-- TECHFIX AI - BANCO DE DADOS COMPLETO (REVISADO)
-- Compatível com MySQL 8+ e MariaDB com suporte a InnoDB.
--
-- IMPORTANTE:
-- 1. Este script NÃO apaga o banco, tabelas ou registros existentes.
-- 2. CREATE TABLE IF NOT EXISTS não altera tabelas que já existem.
-- 3. As migrações guardadas abaixo adicionam, quando necessário e quando
--    os dados existentes permitem: dicas_usadas, penalidade da dica, as
--    restrições de unicidade (ação/resposta por tentativa e e-mail do
--    usuário) e os CHECKs de pontos da ação (0 a 100) e nível da dica
--    (1 a 10). Se já existirem dados fora da regra (ex.: e-mails
--    duplicados), a migração correspondente é pulada sem erro e a
--    conferência final do script mostra o problema.
-- 4. Execute no phpMyAdmin com um usuário que tenha permissões para criar
--    banco, tabelas, índices e chaves estrangeiras.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS techfixai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE techfixai;

SET NAMES utf8mb4;

-- ============================================================================
-- 1. USUÁRIOS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: usuario
--
-- Armazena os dados dos usuários cadastrados no TECHFIX AI.
--
-- CAMPOS:
-- id: identificador único do usuário, gerado automaticamente.
-- nome: nome completo do usuário.
-- nome_usuario: nome utilizado para identificação e login.
--              Possui restrição UNIQUE para impedir duplicidades.
-- email: endereço de e-mail do usuário. Possui restrição UNIQUE
--        (uq_usuario_email): com a collation utf8mb4_unicode_ci, a
--        unicidade não diferencia maiúsculas/minúsculas.
-- senha_hash: armazenamento da senha em formato de hash,
--             evitando guardar a senha original.
-- Tipo: define o perfil do usuário, podendo ser aluno ou professor.
--       O valor padrão é aluno.
-- criado_em: data e horário em que o cadastro foi realizado.
--
-- RELACIONAMENTOS:
-- Esta tabela é referenciada por registros de aceite de documentos,
-- cenários cadastrados por usuários e tentativas realizadas.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS usuario (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    nome_usuario VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL,
    senha_hash VARCHAR(255) NOT NULL,
    Tipo ENUM('aluno', 'professor') NOT NULL DEFAULT 'aluno',
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_usuario_email
        UNIQUE (email)
) ENGINE=InnoDB;

-- Para uma tabela usuario preexistente (sem a UNIQUE do e-mail),
-- adiciona a restrição somente se ela ainda não existir e não houver
-- e-mails duplicados, comparando sem diferenciar maiúsculas e
-- minúsculas. Se houver duplicados, a migração é pulada sem erro:
-- corrija os e-mails repetidos (a conferência final lista os casos)
-- e execute o script de novo para a UNIQUE ser criada.
SET @techfixai_indice_email_existe = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'usuario'
      AND INDEX_NAME = 'uq_usuario_email'
);

SET @techfixai_duplicidades_email = (
    SELECT COUNT(*)
    FROM (
        SELECT LOWER(email) AS email_normalizado
        FROM usuario
        GROUP BY LOWER(email)
        HAVING COUNT(*) > 1
    ) AS duplicados_email
);

SET @techfixai_add_unique_email = IF(
    @techfixai_indice_email_existe = 0
    AND @techfixai_duplicidades_email = 0,
    'ALTER TABLE usuario ADD CONSTRAINT uq_usuario_email UNIQUE (email)',
    'SELECT 1'
);

PREPARE stmt_unique_email FROM @techfixai_add_unique_email;
EXECUTE stmt_unique_email;
DEALLOCATE PREPARE stmt_unique_email;

-- ============================================================================
-- 2. REGISTRO DE ACEITE DOS DOCUMENTOS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: registro_aceite_documento
--
-- Armazena o histórico de confirmação dos documentos
-- apresentados aos usuários durante o cadastro.
--
-- CAMPOS:
-- id: identificador único do registro de aceite.
-- usuario_id: identificador do usuário que confirmou o documento.
-- tipo_documento: identifica o documento confirmado, podendo ser
--                 termos de uso ou aviso de privacidade.
-- versao_documento: versão do documento que foi apresentada
--                   e confirmada pelo usuário.
-- confirmado_em: data e horário em que a confirmação foi registrada.
--
-- RESTRIÇÕES:
-- uq_aceite_usuario_documento_versao:
-- impede que o mesmo usuário registre mais de uma confirmação
-- para o mesmo tipo e versão de documento.
--
-- RELACIONAMENTOS:
-- usuario_id referencia a coluna id da tabela usuario.
--
-- Ao excluir um usuário, seus registros de aceite também são
-- excluídos (ON DELETE CASCADE).
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS registro_aceite_documento (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    tipo_documento ENUM(
        'termos_uso',
        'aviso_privacidade'
    ) NOT NULL,
    versao_documento VARCHAR(20) NOT NULL,
    confirmado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_aceite_usuario_documento_versao
        UNIQUE (usuario_id, tipo_documento, versao_documento),

    CONSTRAINT fk_aceite_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- 3. CENÁRIOS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: cenario
--
-- Armazena os estudos de caso utilizados nas atividades
-- de montagem e manutenção de microcomputadores.
--
-- CAMPOS:
-- id: identificador único do cenário, gerado automaticamente.
-- titulo: título utilizado para identificar o estudo de caso.
-- descricao: descrição do problema apresentado ao aluno.
-- categoria: classificação do cenário de acordo com o assunto
--            ou tipo de problema abordado.
-- dificuldade: nível de dificuldade do estudo de caso,
--              podendo ser facil, medio ou dificil.
-- ativo: indica se o cenário está disponível para utilização.
--        O valor padrão é TRUE.
-- criado_por: identificador do usuário responsável pela criação
--             do cenário. Pode ser NULL nos cenários do seed (dados
--             iniciais deste script): professor pode editar um
--             cenário do seed e, na primeira edição, a API grava o
--             professor como criado_por (adoção).
-- criado_em: data e horário em que o cenário foi cadastrado.
--
-- RESTRIÇÕES:
-- fk_cenario_usuario:
-- relaciona o campo criado_por ao identificador da tabela usuario.
--
-- Caso o usuário responsável seja excluído, o campo criado_por
-- recebe NULL (ON DELETE SET NULL).
--
-- RELACIONAMENTOS:
-- usuario: identifica o usuário que cadastrou o cenário.
-- acao: armazena as investigações disponíveis para o cenário.
-- dica: armazena as dicas progressivas do cenário.
-- diagnostico: armazena as alternativas e explicações.
-- tentativa: registra as atividades realizadas pelos alunos.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cenario (
    id INT AUTO_INCREMENT PRIMARY KEY,
    titulo VARCHAR(150) NOT NULL,
    descricao TEXT NOT NULL,
    categoria VARCHAR(100) NOT NULL,
    dificuldade ENUM('facil', 'medio', 'dificil') NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,
    criado_por INT NULL,
    criado_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cenario_usuario
        FOREIGN KEY (criado_por)
        REFERENCES usuario(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- 4. AÇÕES DISPONÍVEIS EM CADA CENÁRIO
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: acao
--
-- Armazena as ações de investigação disponíveis em cada
-- estudo de caso do TECHFIX AI.
--
-- Cada ação representa um teste ou procedimento que o aluno
-- pode selecionar durante a investigação de um problema.
--
-- CAMPOS:
-- id: identificador único da ação, gerado automaticamente.
-- cenario_id: identificador do cenário ao qual a ação pertence.
-- descricao: descrição da investigação apresentada ao aluno.
-- resultado: texto contendo o resultado apresentado após
--            a realização da investigação.
-- relevante: indica se a ação contribui diretamente para
--            a identificação do problema.
-- pontos: quantidade de pontos atribuídos pela realização
--         da ação, entre 0 e 100 (CHECK chk_acao_pontos).
--         O valor padrão é 0.
--
-- RESTRIÇÕES:
-- fk_acao_cenario:
-- relaciona o campo cenario_id ao identificador da tabela cenario.
--
-- Ao excluir um cenário, suas ações vinculadas também são
-- excluídas (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- cenario: identifica o estudo de caso ao qual a ação pertence.
-- acao_tentativa: registra as ações realizadas pelos alunos
--                 durante suas tentativas.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS acao (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cenario_id INT NOT NULL,
    descricao VARCHAR(255) NOT NULL,
    resultado TEXT NOT NULL,
    relevante BOOLEAN NOT NULL DEFAULT FALSE,
    pontos INT NOT NULL DEFAULT 0,

    CONSTRAINT chk_acao_pontos
        CHECK (pontos BETWEEN 0 AND 100),

    CONSTRAINT fk_acao_cenario
        FOREIGN KEY (cenario_id)
        REFERENCES cenario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Para uma tabela acao preexistente, adiciona o CHECK de pontos
-- somente se ele ainda não existir e nenhuma ação estiver fora da
-- faixa de 0 a 100. Se houver ação fora da faixa, a migração é
-- pulada sem erro (a API já recusa pontos fora de 0 a 100).
SET @techfixai_check_pontos_existe = (
    SELECT COUNT(*)
    FROM information_schema.TABLE_CONSTRAINTS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'acao'
      AND CONSTRAINT_NAME = 'chk_acao_pontos'
      AND CONSTRAINT_TYPE = 'CHECK'
);

SET @techfixai_acoes_fora_da_faixa = (
    SELECT COUNT(*)
    FROM acao
    WHERE pontos < 0 OR pontos > 100
);

SET @techfixai_add_check_pontos = IF(
    @techfixai_check_pontos_existe = 0
    AND @techfixai_acoes_fora_da_faixa = 0,
    'ALTER TABLE acao ADD CONSTRAINT chk_acao_pontos CHECK (pontos BETWEEN 0 AND 100)',
    'SELECT 1'
);

PREPARE stmt_check_pontos FROM @techfixai_add_check_pontos;
EXECUTE stmt_check_pontos;
DEALLOCATE PREPARE stmt_check_pontos;

-- ============================================================================
-- 5. DICAS PROGRESSIVAS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: dica
--
-- Armazena as dicas progressivas disponibilizadas durante
-- os estudos de caso do TECHFIX AI.
--
-- Cada cenário pode possuir diferentes níveis de dicas,
-- apresentados gradualmente conforme o aluno solicita ajuda.
--
-- CAMPOS:
-- id: identificador único da dica, gerado automaticamente.
-- cenario_id: identificador do cenário ao qual a dica pertence.
-- nivel: nível de detalhamento da dica dentro do cenário, entre
--        1 e 10 (CHECK chk_dica_nivel; os seeds usam 1 a 4).
-- texto: conteúdo da orientação apresentada ao aluno.
--
-- RESTRIÇÕES:
-- uq_dica_nivel:
-- impede que um mesmo cenário possua duas dicas com o mesmo nível.
--
-- fk_dica_cenario:
-- relaciona o campo cenario_id ao identificador da tabela cenario.
--
-- Ao excluir um cenário, suas dicas também são excluídas
-- (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- cenario: identifica o estudo de caso ao qual a dica pertence.
-- dica_tentativa: registra as dicas utilizadas pelos alunos
--                 durante suas tentativas.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dica (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cenario_id INT NOT NULL,
    nivel TINYINT UNSIGNED NOT NULL,
    texto TEXT NOT NULL,

    CONSTRAINT uq_dica_nivel
        UNIQUE (cenario_id, nivel),

    CONSTRAINT chk_dica_nivel
        CHECK (nivel BETWEEN 1 AND 10),

    CONSTRAINT fk_dica_cenario
        FOREIGN KEY (cenario_id)
        REFERENCES cenario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Para uma tabela dica preexistente, adiciona o CHECK de nível
-- somente se ele ainda não existir e nenhuma dica estiver fora da
-- faixa de 1 a 10. Se houver dica fora da faixa, a migração é
-- pulada sem erro (a API já recusa nível fora de 1 a 10).
SET @techfixai_check_nivel_existe = (
    SELECT COUNT(*)
    FROM information_schema.TABLE_CONSTRAINTS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'dica'
      AND CONSTRAINT_NAME = 'chk_dica_nivel'
      AND CONSTRAINT_TYPE = 'CHECK'
);

SET @techfixai_dicas_fora_da_faixa = (
    SELECT COUNT(*)
    FROM dica
    WHERE nivel < 1 OR nivel > 10
);

SET @techfixai_add_check_nivel = IF(
    @techfixai_check_nivel_existe = 0
    AND @techfixai_dicas_fora_da_faixa = 0,
    'ALTER TABLE dica ADD CONSTRAINT chk_dica_nivel CHECK (nivel BETWEEN 1 AND 10)',
    'SELECT 1'
);

PREPARE stmt_check_nivel FROM @techfixai_add_check_nivel;
EXECUTE stmt_check_nivel;
DEALLOCATE PREPARE stmt_check_nivel;

-- ============================================================================
-- 6. DIAGNÓSTICOS E EXPLICAÇÕES
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: diagnostico
--
-- Armazena as alternativas de diagnóstico disponíveis em cada
-- estudo de caso do TECHFIX AI.
--
-- Cada cenário possui diferentes possibilidades de diagnóstico,
-- permitindo que o aluno escolha aquela que considera correta
-- com base nos resultados das investigações realizadas.
--
-- CAMPOS:
-- id: identificador único do diagnóstico, gerado automaticamente.
-- cenario_id: identificador do cenário ao qual o diagnóstico pertence.
-- descricao: descrição da alternativa apresentada ao aluno.
-- correto: indica se a alternativa corresponde à solução esperada.
--          O valor padrão é FALSE.
-- explicacao: texto que explica o diagnóstico e apresenta
--             os motivos pelos quais ele está correto ou incorreto.
--
-- RESTRIÇÕES:
-- fk_diagnostico_cenario:
-- relaciona o campo cenario_id ao identificador da tabela cenario.
--
-- Ao excluir um cenário, seus diagnósticos também são excluídos
-- (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- cenario: identifica o estudo de caso ao qual o diagnóstico pertence.
-- tentativa: permite registrar o diagnóstico final da atividade.
-- resposta_diagnostico: registra as alternativas escolhidas
--                       pelos alunos durante suas tentativas.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS diagnostico (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cenario_id INT NOT NULL,
    descricao VARCHAR(255) NOT NULL,
    correto BOOLEAN NOT NULL DEFAULT FALSE,
    explicacao TEXT NOT NULL,

    CONSTRAINT fk_diagnostico_cenario
        FOREIGN KEY (cenario_id)
        REFERENCES cenario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- ============================================================================
-- 7. TENTATIVAS DOS ALUNOS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: tentativa
--
-- Armazena as tentativas realizadas pelos usuários durante
-- os estudos de caso do TECHFIX AI.
--
-- Cada registro representa uma atividade iniciada por um aluno,
-- permitindo acompanhar seu progresso, investigações, utilização
-- de dicas, diagnóstico e pontuação.
--
-- CAMPOS:
-- id: identificador único da tentativa, gerado automaticamente.
-- usuario_id: identificador do usuário responsável pela tentativa.
-- cenario_id: identificador do estudo de caso realizado.
-- diagnostico_id: identificador do diagnóstico final registrado.
--                 Permite valor NULL enquanto não houver conclusão.
-- inicio: data e horário em que a tentativa foi iniciada.
-- fim: data e horário da conclusão da tentativa. Permite valor NULL.
-- pontuacao: pontuação acumulada durante a tentativa,
--            considerando os pontos das investigações e as penalidades.
-- dicas_usadas: quantidade de dicas solicitadas durante a atividade.
-- concluida: indica se a tentativa foi finalizada.
--           O valor padrão é FALSE.
--
-- RESTRIÇÕES:
-- fk_tentativa_usuario:
-- relaciona usuario_id à tabela usuario.
--
-- fk_tentativa_cenario:
-- relaciona cenario_id à tabela cenario.
--
-- fk_tentativa_diagnostico:
-- relaciona diagnostico_id à tabela diagnostico.
--
-- Ao excluir um usuário ou cenário, suas tentativas relacionadas
-- também são excluídas (ON DELETE CASCADE).
--
-- Ao excluir um diagnóstico, o campo diagnostico_id da tentativa
-- recebe NULL (ON DELETE SET NULL).
--
-- RELACIONAMENTOS:
-- usuario: identifica o responsável pela tentativa.
-- cenario: identifica o estudo de caso realizado.
-- diagnostico: identifica o diagnóstico final associado.
-- acao_tentativa: registra as investigações realizadas.
-- dica_tentativa: registra as dicas utilizadas.
-- resposta_diagnostico: registra as alternativas respondidas.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tentativa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    cenario_id INT NOT NULL,
    diagnostico_id INT NULL,
    inicio DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fim DATETIME NULL,
    pontuacao DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    dicas_usadas INT NOT NULL DEFAULT 0,
    concluida BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT fk_tentativa_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES usuario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_tentativa_cenario
        FOREIGN KEY (cenario_id)
        REFERENCES cenario(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_tentativa_diagnostico
        FOREIGN KEY (diagnostico_id)
        REFERENCES diagnostico(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Compatibilidade com bancos existentes: adiciona dicas_usadas se faltar.
SET @techfixai_add_dicas_usadas = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE tentativa ADD COLUMN dicas_usadas INT NOT NULL DEFAULT 0',
        'SELECT 1'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'tentativa'
      AND COLUMN_NAME = 'dicas_usadas'
);

PREPARE stmt_dicas_usadas FROM @techfixai_add_dicas_usadas;
EXECUTE stmt_dicas_usadas;
DEALLOCATE PREPARE stmt_dicas_usadas;

-- ============================================================================
-- 8. AÇÕES REALIZADAS EM CADA TENTATIVA
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: acao_tentativa
--
-- Armazena o histórico das ações de investigação realizadas
-- pelos alunos durante cada tentativa de estudo de caso.
--
-- Cada registro representa uma ação executada pelo aluno,
-- permitindo acompanhar as investigações e os pontos obtidos.
--
-- CAMPOS:
-- id: identificador único do registro, gerado automaticamente.
-- tentativa_id: identificador da tentativa em que a ação foi realizada.
-- acao_id: identificador da ação de investigação executada.
-- realizada_em: data e horário em que a ação foi registrada.
-- pontos_obtidos: quantidade de pontos atribuída à ação realizada.
--
-- RESTRIÇÕES:
-- uq_acao_por_tentativa:
-- impede que a mesma ação seja registrada mais de uma vez
-- dentro da mesma tentativa.
--
-- fk_acao_tentativa_tentativa:
-- relaciona tentativa_id à tabela tentativa.
--
-- fk_acao_tentativa_acao:
-- relaciona acao_id à tabela acao.
--
-- Ao excluir uma tentativa ou uma ação relacionada,
-- os registros correspondentes também são excluídos
-- (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- tentativa: identifica a atividade em que a investigação ocorreu.
-- acao: identifica a investigação executada pelo aluno.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS acao_tentativa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tentativa_id INT NOT NULL,
    acao_id INT NOT NULL,
    realizada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    pontos_obtidos INT NOT NULL DEFAULT 0,

    CONSTRAINT uq_acao_por_tentativa
        UNIQUE (tentativa_id, acao_id),

    CONSTRAINT fk_acao_tentativa_tentativa
        FOREIGN KEY (tentativa_id)
        REFERENCES tentativa(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_acao_tentativa_acao
        FOREIGN KEY (acao_id)
        REFERENCES acao(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Para uma tabela acao_tentativa preexistente, adiciona a restrição UNIQUE
-- somente se ela ainda não existir e não houver registros duplicados.
SET @techfixai_indice_acao_existe = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'acao_tentativa'
      AND INDEX_NAME = 'uq_acao_por_tentativa'
);

SET @techfixai_duplicidades_acao = (
    SELECT COUNT(*)
    FROM (
        SELECT tentativa_id, acao_id
        FROM acao_tentativa
        GROUP BY tentativa_id, acao_id
        HAVING COUNT(*) > 1
    ) AS duplicadas_acao
);

SET @techfixai_add_unique_acao = IF(
    @techfixai_indice_acao_existe = 0
    AND @techfixai_duplicidades_acao = 0,
    'ALTER TABLE acao_tentativa ADD CONSTRAINT uq_acao_por_tentativa UNIQUE (tentativa_id, acao_id)',
    'SELECT 1'
);

PREPARE stmt_unique_acao FROM @techfixai_add_unique_acao;
EXECUTE stmt_unique_acao;
DEALLOCATE PREPARE stmt_unique_acao;

-- ============================================================================
-- 9. DICAS UTILIZADAS EM CADA TENTATIVA
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: dica_tentativa
--
-- Armazena o histórico das dicas solicitadas pelos alunos
-- durante cada tentativa de estudo de caso.
--
-- Cada registro representa uma dica disponibilizada ao aluno,
-- permitindo acompanhar quais orientações foram utilizadas
-- durante o processo de investigação.
--
-- CAMPOS:
-- id: identificador único do registro, gerado automaticamente.
-- tentativa_id: identificador da tentativa em que a dica foi solicitada.
-- dica_id: identificador da dica disponibilizada ao aluno.
-- penalidade: pontos descontados pelo uso da dica (2.00 por dica),
--             somados às penalidades de diagnóstico na pontuação final.
-- solicitada_em: data e horário em que a dica foi solicitada.
--
-- RESTRIÇÕES:
-- uq_dica_tentativa:
-- impede que a mesma dica seja registrada mais de uma vez
-- na mesma tentativa.
--
-- fk_dica_tentativa_tentativa:
-- relaciona tentativa_id à tabela tentativa.
--
-- fk_dica_tentativa_dica:
-- relaciona dica_id à tabela dica.
--
-- Ao excluir uma tentativa ou uma dica relacionada,
-- os registros correspondentes também são excluídos
-- (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- tentativa: identifica a atividade em que a dica foi utilizada.
-- dica: identifica a orientação disponibilizada ao aluno.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dica_tentativa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tentativa_id INT NOT NULL,
    dica_id INT NOT NULL,
    penalidade DECIMAL(5,2) NOT NULL DEFAULT 2.00,
    solicitada_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_dica_tentativa
        UNIQUE (tentativa_id, dica_id),

    CONSTRAINT fk_dica_tentativa_tentativa
        FOREIGN KEY (tentativa_id)
        REFERENCES tentativa(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_dica_tentativa_dica
        FOREIGN KEY (dica_id)
        REFERENCES dica(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Compatibilidade com bancos existentes: adiciona penalidade se faltar.
-- Dicas já registradas antes desta coluna passam a valer 2.00 (DEFAULT).
SET @techfixai_add_penalidade_dica = (
    SELECT IF(
        COUNT(*) = 0,
        'ALTER TABLE dica_tentativa ADD COLUMN penalidade DECIMAL(5,2) NOT NULL DEFAULT 2.00',
        'SELECT 1'
    )
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'dica_tentativa'
      AND COLUMN_NAME = 'penalidade'
);

PREPARE stmt_penalidade_dica FROM @techfixai_add_penalidade_dica;
EXECUTE stmt_penalidade_dica;
DEALLOCATE PREPARE stmt_penalidade_dica;

-- ============================================================================
-- 10. RESPOSTAS AOS DIAGNÓSTICOS
-- ============================================================================
-- ----------------------------------------------------------------------------
-- TABELA: resposta_diagnostico
--
-- Armazena o histórico das alternativas de diagnóstico escolhidas
-- pelos alunos durante cada tentativa de estudo de caso.
--
-- Registra se a resposta selecionada estava correta e a penalidade
-- aplicada quando o aluno escolhe uma alternativa incorreta.
--
-- CAMPOS:
-- id: identificador único da resposta, gerado automaticamente.
-- tentativa_id: identificador da tentativa em que a resposta foi realizada.
-- diagnostico_id: identificador da alternativa de diagnóstico escolhida.
-- correto: indica se a alternativa selecionada corresponde ao diagnóstico
--          correto. O valor padrão é FALSE.
-- penalidade: quantidade de pontos descontada pela resposta incorreta.
--             O valor padrão é 0.00.
-- respondida_em: data e horário em que a resposta foi registrada.
--
-- RESTRIÇÕES:
-- uq_resposta_diagnostico:
-- impede que a mesma alternativa seja respondida mais de uma vez
-- dentro da mesma tentativa.
--
-- fk_resposta_tentativa:
-- relaciona tentativa_id à tabela tentativa.
--
-- fk_resposta_diagnostico:
-- relaciona diagnostico_id à tabela diagnostico.
--
-- Ao excluir uma tentativa ou um diagnóstico relacionado,
-- os registros correspondentes também são excluídos
-- (ON DELETE CASCADE).
--
-- RELACIONAMENTOS:
-- tentativa: identifica a atividade em que a resposta foi realizada.
-- diagnostico: identifica a alternativa escolhida pelo aluno.
--
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS resposta_diagnostico (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tentativa_id INT NOT NULL,
    diagnostico_id INT NOT NULL,
    correto BOOLEAN NOT NULL DEFAULT FALSE,
    penalidade DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    respondida_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_resposta_diagnostico
        UNIQUE (tentativa_id, diagnostico_id),

    CONSTRAINT fk_resposta_tentativa
        FOREIGN KEY (tentativa_id)
        REFERENCES tentativa(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,

    CONSTRAINT fk_resposta_diagnostico
        FOREIGN KEY (diagnostico_id)
        REFERENCES diagnostico(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB;

-- Para uma tabela resposta_diagnostico preexistente, garante a unicidade
-- somente se o índice ainda não existir e não houver respostas duplicadas.
SET @techfixai_indice_resposta_existe = (
    SELECT COUNT(*)
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE()
      AND TABLE_NAME = 'resposta_diagnostico'
      AND INDEX_NAME = 'uq_resposta_diagnostico'
);

SET @techfixai_duplicidades_resposta = (
    SELECT COUNT(*)
    FROM (
        SELECT tentativa_id, diagnostico_id
        FROM resposta_diagnostico
        GROUP BY tentativa_id, diagnostico_id
        HAVING COUNT(*) > 1
    ) AS duplicadas_resposta
);

SET @techfixai_add_unique_resposta = IF(
    @techfixai_indice_resposta_existe = 0
    AND @techfixai_duplicidades_resposta = 0,
    'ALTER TABLE resposta_diagnostico ADD CONSTRAINT uq_resposta_diagnostico UNIQUE (tentativa_id, diagnostico_id)',
    'SELECT 1'
);

PREPARE stmt_unique_resposta FROM @techfixai_add_unique_resposta;
EXECUTE stmt_unique_resposta;
DEALLOCATE PREPARE stmt_unique_resposta;

-- ============================================================================
-- DADOS INICIAIS: CENÁRIOS
-- Insere somente quando ainda não existe um cenário do seed
-- (criado_por IS NULL) com o mesmo título. Cenário de professor
-- com o mesmo título não bloqueia nem recebe os dados do seed.
-- ============================================================================

INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'Computador desliga sozinho',
    'O computador desliga repentinamente durante o uso, principalmente ao executar tarefas mais exigentes. Após alguns instantes, é possível ligá-lo novamente. As conexões externas aparentam estar corretas.',
    'Hardware', 'medio', 1
FROM DUAL
WHERE NOT EXISTS (
    SELECT 1 FROM cenario WHERE titulo = 'Computador desliga sozinho' AND criado_por IS NULL
);

INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'Computador lento',
    'O computador demora para iniciar, apresenta lentidão ao abrir programas e responde lentamente aos comandos do usuário. O problema pode estar relacionado ao uso excessivo de recursos, armazenamento, inicialização ou outros componentes.',
    'Hardware', 'medio', 1
FROM DUAL
WHERE NOT EXISTS (
    SELECT 1 FROM cenario WHERE titulo = 'Computador lento' AND criado_por IS NULL
);

INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'Superaquecimento do computador',
    'O computador apresenta temperaturas elevadas durante o uso. As ventoinhas podem funcionar em alta velocidade, o desempenho pode diminuir e, em situações mais graves, o equipamento pode desligar para evitar danos aos componentes.',
    'Hardware', 'medio', 1
FROM DUAL
WHERE NOT EXISTS (
    SELECT 1 FROM cenario WHERE titulo = 'Superaquecimento do computador' AND criado_por IS NULL
);

INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'Computador não liga',
    'Ao pressionar o botão de ligar, o computador não apresenta sinais de inicialização. As conexões externas estão corretas, mas o equipamento não responde ao comando de ligar. O aluno deverá investigar as possíveis causas antes de indicar um diagnóstico.',
    'Hardware', 'medio', 1
FROM DUAL
WHERE NOT EXISTS (
    SELECT 1 FROM cenario WHERE titulo = 'Computador não liga' AND criado_por IS NULL
);

-- ============================================================================
-- DADOS INICIAIS: AÇÕES
-- Cada ação é associada pelo título do cenário e pela descrição da ação.
-- ============================================================================

-- Computador desliga sozinho
INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o cabo de alimentação e a tomada',
       'O cabo está conectado corretamente e a tomada funciona, mas o computador continua desligando durante o uso.', 1, 8
FROM cenario c
WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o cabo de alimentação e a tomada');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar as temperaturas e as ventoinhas',
       'As temperaturas observadas estão dentro dos parâmetros esperados e as ventoinhas estão funcionando normalmente.', 1, 8
FROM cenario c
WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar as temperaturas e as ventoinhas');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Testar com uma fonte compatível e funcional',
       'Após o teste com uma fonte compatível e funcional, o computador deixa de desligar repentinamente durante as tarefas exigentes.', 1, 24
FROM cenario c
WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Testar com uma fonte compatível e funcional');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Alterar o tema da área de trabalho',
       'A alteração visual não interfere no desligamento repentino do computador.', 0, 0
FROM cenario c
WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Alterar o tema da área de trabalho');

-- Computador lento
INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o uso de CPU e memória no Gerenciador de Tarefas',
       'Alguns processos em segundo plano estão consumindo uma quantidade significativa de memória e CPU.', 1, 20
FROM cenario c
WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o uso de CPU e memória no Gerenciador de Tarefas');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o espaço disponível no armazenamento',
       'O armazenamento possui espaço livre suficiente para o funcionamento normal do sistema.', 1, 7
FROM cenario c
WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o espaço disponível no armazenamento');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar os programas iniciados com o sistema',
       'Há vários programas desnecessários iniciando junto com o sistema. Após desativar os que não são necessários, a inicialização fica mais rápida.', 1, 13
FROM cenario c
WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar os programas iniciados com o sistema');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Alterar o papel de parede da área de trabalho',
       'A alteração do papel de parede não resolve a causa da lentidão apresentada.', 0, 0
FROM cenario c
WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Alterar o papel de parede da área de trabalho');

-- Superaquecimento do computador
INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Inspecionar as entradas de ar e o dissipador',
       'Foi observado acúmulo de poeira nas entradas de ar e no dissipador, prejudicando a circulação do ar.', 1, 20
FROM cenario c
WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Inspecionar as entradas de ar e o dissipador');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o funcionamento das ventoinhas',
       'As ventoinhas estão girando e não apresentam sinais evidentes de falha mecânica.', 1, 7
FROM cenario c
WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o funcionamento das ventoinhas');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Monitorar a temperatura do processador',
       'A temperatura do processador aumenta significativamente durante tarefas exigentes.', 1, 13
FROM cenario c
WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Monitorar a temperatura do processador');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Alterar o papel de parede da área de trabalho',
       'A alteração visual não interfere na temperatura dos componentes.', 0, 0
FROM cenario c
WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Alterar o papel de parede da área de trabalho');

-- Computador não liga
INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o cabo de alimentação e a tomada',
       'O cabo está conectado corretamente e a tomada funciona, mas o computador continua sem ligar.', 1, 7
FROM cenario c
WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o cabo de alimentação e a tomada');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar a conexão do botão de ligar na placa-mãe',
       'Com o computador desconectado da tomada, foi identificado que o conector PWR_SW está desconectado. Após reconectá-lo corretamente, seguindo o manual da placa-mãe e com orientação técnica, o botão volta a funcionar.', 1, 20
FROM cenario c
WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar a conexão do botão de ligar na placa-mãe');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Testar a fonte de alimentação com equipamento adequado',
       'O teste realizado com equipamento apropriado indica que a fonte está funcionando dentro dos parâmetros esperados.', 1, 13
FROM cenario c
WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Testar a fonte de alimentação com equipamento adequado');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Alterar o papel de parede da área de trabalho',
       'A alteração visual não interfere no funcionamento do botão de ligar nem na inicialização do computador.', 0, 0
FROM cenario c
WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Alterar o papel de parede da área de trabalho');

-- ============================================================================
-- DADOS INICIAIS: DICAS (NÍVEIS 1 A 4)
-- ============================================================================

-- Computador desliga sozinho
INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Comece observando em quais situações o computador desliga e se as conexões externas estão firmes.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Verifique se o problema acontece durante tarefas exigentes e observe se há sinais de aquecimento excessivo.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Confira as temperaturas e o funcionamento das ventoinhas antes de investigar outros componentes.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'Os testes apontam para a alimentação elétrica. A fonte deve ser avaliada com equipamento adequado por um professor ou técnico. Nunca abra a fonte de alimentação.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

-- Computador lento
INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Observe quando a lentidão acontece: durante a inicialização, ao abrir programas ou durante todo o uso.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Use o Gerenciador de Tarefas para verificar se algum processo consome recursos excessivos de CPU ou memória.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Verifique quais programas são iniciados automaticamente junto com o sistema operacional.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'A investigação indica excesso de processos em segundo plano. Desative apenas os programas de inicialização que você reconhece e sabe que não são necessários.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

-- Superaquecimento do computador
INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Observe os sinais do problema, como ventoinhas muito barulhentas, perda de desempenho ou desligamentos durante o uso.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Confira se as entradas e saídas de ar do gabinete estão desobstruídas e se existe espaço para circulação de ar.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Inspecione visualmente a presença de poeira nas entradas de ar e no dissipador, com o computador desligado e desconectado da tomada.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'O acúmulo de poeira está prejudicando a refrigeração. A limpeza interna deve ser feita com orientação de um professor ou técnico e com o equipamento desconectado da energia.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

-- Computador não liga
INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Comece verificando as conexões externas: confira se o cabo de alimentação está conectado corretamente e se a tomada está funcionando.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Se as conexões externas estiverem corretas, investigue a alimentação elétrica do computador. Observe se há algum sinal de energia, como LEDs acesos ou ventoinhas girando.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Com o computador desconectado da tomada, verifique se o conector do botão de ligar, identificado como PWR_SW, está conectado corretamente aos pinos indicados no manual da placa-mãe.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'A investigação indica que o conector PWR_SW está desconectado. Com orientação de um professor ou técnico e o computador fora da tomada, reconecte-o conforme o manual da placa-mãe e teste novamente o botão de ligar.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

-- ============================================================================
-- DADOS INICIAIS: DIAGNÓSTICOS
-- Cada cenário recebe quatro alternativas, com exatamente uma correta.
-- ============================================================================

-- Computador desliga sozinho
INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha na fonte de alimentação', 1,
       'O teste com uma fonte compatível e funcional eliminou o desligamento repentino, indicando que a fonte original é a causa mais provável neste cenário.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha na fonte de alimentação');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Superaquecimento do processador', 0,
       'As temperaturas verificadas estão dentro dos parâmetros esperados, portanto os dados deste cenário não sustentam esse diagnóstico.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Superaquecimento do processador');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Mau contato no cabo de alimentação ou na tomada', 0,
       'O cabo está conectado e a tomada foi verificada. O problema continuou mesmo com essas conexões corretas.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Mau contato no cabo de alimentação ou na tomada');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha na memória RAM', 0,
       'As verificações realizadas neste cenário apontam para a fonte de alimentação, e não há evidências específicas de falha na memória RAM.'
FROM cenario c WHERE c.titulo = 'Computador desliga sozinho' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha na memória RAM');

-- Computador lento
INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Consumo excessivo de recursos por processos em segundo plano', 1,
       'O Gerenciador de Tarefas mostra processos consumindo uma quantidade significativa de memória e CPU, compatível com a lentidão observada.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Consumo excessivo de recursos por processos em segundo plano');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falta de espaço livre no armazenamento', 0,
       'A verificação mostrou espaço livre suficiente no armazenamento, então não há evidência de que essa seja a causa principal.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falta de espaço livre no armazenamento');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Superaquecimento do processador', 0,
       'Não foram observadas evidências de temperaturas elevadas neste cenário.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Superaquecimento do processador');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha física na memória RAM', 0,
       'Os dados obtidos apontam para o consumo de recursos por processos em segundo plano, sem evidência suficiente de defeito físico na memória RAM.'
FROM cenario c WHERE c.titulo = 'Computador lento' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha física na memória RAM');

-- Superaquecimento do computador
INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Acúmulo de poeira prejudicando a refrigeração', 1,
       'Foi observado acúmulo de poeira nas entradas de ar e no dissipador, restringindo o fluxo de ar e contribuindo para o aumento da temperatura.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Acúmulo de poeira prejudicando a refrigeração');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha mecânica nas ventoinhas', 0,
       'As ventoinhas foram verificadas e estão funcionando normalmente, sem sinais evidentes de falha mecânica.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha mecânica nas ventoinhas');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Pasta térmica do processador ressecada', 0,
       'Embora possa causar temperaturas elevadas, não há evidência específica neste cenário que confirme pasta térmica ressecada.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Pasta térmica do processador ressecada');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha na fonte de alimentação', 0,
       'Os dados deste cenário apontam para a refrigeração comprometida pelo acúmulo de poeira, e não para uma falha da fonte.'
FROM cenario c WHERE c.titulo = 'Superaquecimento do computador' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha na fonte de alimentação');

-- Computador não liga
INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Conector PWR_SW desconectado da placa-mãe', 1,
       'O conector do botão de ligar estava desconectado dos pinos corretos da placa-mãe. Com o computador fora da tomada, ele deve ser reconectado conforme o manual da placa-mãe.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Conector PWR_SW desconectado da placa-mãe');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Falha na fonte de alimentação', 0,
       'Uma fonte defeituosa pode impedir a inicialização, mas, neste cenário, os testes indicam que ela está funcionando corretamente.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Falha na fonte de alimentação');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Defeito no botão de ligar', 0,
       'O botão não acionava a inicialização porque seu conector estava desconectado. Isso não significa que o botão esteja defeituoso.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Defeito no botão de ligar');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Defeito na placa-mãe', 0,
       'Não há evidências suficientes para indicar defeito na placa-mãe. A causa identificada neste cenário é o conector PWR_SW desconectado.'
FROM cenario c WHERE c.titulo = 'Computador não liga' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Defeito na placa-mãe');

-- ============================================================================
-- DADOS INICIAIS: CENÁRIOS NOVOS (rede, sistema operacional e segurança)
-- Adicionados em 27/12/2026, no mesmo padrão idempotente dos demais.
-- ============================================================================

-- Conecta no Wi-Fi, mas não abre nenhum site
INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'Conecta no Wi-Fi, mas não abre nenhum site',
    'O notebook conecta no Wi-Fi de casa com sinal cheio e o ícone mostra conectado, mas nenhum site abre. No celular, a mesma rede funciona normalmente. O aluno deverá investigar se o problema está na rede local, na internet ou na resolução de nomes.',
    'Rede', 'facil', 1
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM cenario WHERE titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND criado_por IS NULL);

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Testar outro site e outro navegador',
       'Nenhum site abre em nenhum navegador; aparece erro de não foi possível encontrar o endereço.', 1, 3
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Testar outro site e outro navegador');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Fazer ping no roteador',
       'O roteador responde normalmente, com latência baixa. A rede local está funcionando.', 1, 6
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Fazer ping no roteador');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Fazer ping em um endereço IP externo (8.8.8.8)',
       'O endereço IP externo responde normalmente. Há acesso à internet; o problema não é a conexão.', 1, 6
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Fazer ping em um endereço IP externo (8.8.8.8)');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Fazer ping em um nome de site',
       'Falha: não foi possível encontrar o host. Números respondem, mas nomes de site não são resolvidos.', 1, 7
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Fazer ping em um nome de site');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar a configuração de rede com ipconfig /all',
       'IP e gateway estão corretos via DHCP, mas o DNS está fixo manual em um endereço antigo, que não responde.', 1, 8
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar a configuração de rede com ipconfig /all');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Reiniciar o roteador',
       'Nada muda, e o celular continua navegando normalmente na mesma rede.', 0, 0
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Reiniciar o roteador');

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Se o celular navega na mesma rede, o problema está neste notebook, não no roteador.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Repare: endereços IP respondem, nomes de site não. O que traduz nome em número?'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Compare o servidor DNS configurado com o restante da configuração de rede.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'O DNS manual antigo não responde. Voltar o DNS para automático resolve o problema.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Servidor DNS configurado manualmente com endereço inválido', 1,
       'IP e gateway estão corretos e há internet, mas o DNS manual antigo não responde, impedindo a resolução de nomes de sites.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Servidor DNS configurado manualmente com endereço inválido');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Placa de rede queimada', 0,
       'A placa comunica normalmente com a rede local e com endereços IP externos, então não há evidência de defeito nela.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Placa de rede queimada');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Roteador sem acesso à internet', 0,
       'O celular navega na mesma rede e o ping para IP externo responde, mostrando que há internet.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Roteador sem acesso à internet');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Senha do Wi-Fi incorreta', 0,
       'O notebook está conectado à rede com sinal cheio; senha incorreta impediria a própria conexão.'
FROM cenario c WHERE c.titulo = 'Conecta no Wi-Fi, mas não abre nenhum site' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Senha do Wi-Fi incorreta');

-- A atualização sempre trava em 73% e desfaz tudo
INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'A atualização sempre trava em 73% e desfaz tudo',
    'Um computador de escritório tenta atualizar há duas semanas. Toda vez a atualização chega a 73%, reinicia, mostra desfazendo alterações e volta como estava. O usuário já tentou várias vezes, sempre com o mesmo resultado.',
    'Sistema operacional', 'medio', 1
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM cenario WHERE titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND criado_por IS NULL);

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o espaço livre em disco',
       'Há 86 GB livres. Espaço em disco não é o problema.', 1, 4
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o espaço livre em disco');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Abrir o histórico de atualizações',
       'A mesma atualização falha repetidamente com erro genérico de instalação, sempre no mesmo ponto.', 1, 9
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Abrir o histórico de atualizações');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Rodar a solução de problemas do Windows Update',
       'Ela diz que corrigiu algo, mas a atualização falha de novo nos mesmos 73%.', 1, 4
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Rodar a solução de problemas do Windows Update');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar arquivos do sistema com sfc /scannow',
       'Nenhuma violação de integridade foi encontrada nos arquivos do sistema.', 1, 9
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar arquivos do sistema com sfc /scannow');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Inspecionar a pasta de cache do Windows Update',
       'Há arquivos de download incompletos e corrompidos, de uma tentativa interrompida por queda de energia.', 1, 14
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Inspecionar a pasta de cache do Windows Update');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Formatar o computador',
       'Resolveria, mas é desproporcional: apaga o ambiente de trabalho do usuário por causa de um cache corrompido.', 0, 0
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Formatar o computador');

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Falhar sempre no mesmo ponto sugere um arquivo problemático, não falta de espaço.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'O que aconteceu de diferente na primeira tentativa, duas semanas atrás?'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Onde o sistema guarda os arquivos baixados antes de instalar a atualização?'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'Limpar o cache de downloads do Windows Update faz o sistema baixar tudo de novo, íntegro, e a atualização conclui.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Cache de download do Windows Update corrompido por interrupção', 1,
       'Os arquivos de download incompletos da tentativa interrompida fazem a instalação falhar sempre no mesmo ponto.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Cache de download do Windows Update corrompido por interrupção');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Disco sem espaço para a atualização', 0,
       'A verificação mostrou 86 GB livres, espaço mais que suficiente.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Disco sem espaço para a atualização');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Arquivos do sistema corrompidos', 0,
       'A verificação de integridade não encontrou violações nos arquivos do sistema.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Arquivos do sistema corrompidos');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Processador incompatível com a atualização', 0,
       'Não há evidência de incompatibilidade; a falha repetida no mesmo ponto aponta para o cache corrompido.'
FROM cenario c WHERE c.titulo = 'A atualização sempre trava em 73% e desfaz tudo' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Processador incompatível com a atualização');

-- O antivírus desligou sozinho e o navegador abre sites estranhos
INSERT INTO cenario (titulo, descricao, categoria, dificuldade, ativo)
SELECT
    'O antivírus desligou sozinho e o navegador abre sites estranhos',
    'Depois de instalar um otimizador de PC gratuito baixado de um anúncio, o antivírus aparece desativado, a página inicial do navegador mudou e as buscas são redirecionadas para sites desconhecidos. O problema volta mesmo depois de corrigir o navegador.',
    'Segurança', 'dificil', 1
FROM DUAL
WHERE NOT EXISTS (SELECT 1 FROM cenario WHERE titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND criado_por IS NULL);

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Tentar reativar o antivírus',
       'Ele reativa, mas minutos depois aparece desativado de novo. Algo está desligando o antivírus.', 1, 8
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Tentar reativar o antivírus');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar as extensões do navegador',
       'Há uma extensão desconhecida, instalada no mesmo dia do otimizador, com permissão para ler e alterar todos os sites.', 1, 8
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar as extensões do navegador');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar os programas instalados',
       'O otimizador instalou junto dois programas extras que o usuário não reconhece.', 1, 8
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar os programas instalados');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar as tarefas agendadas',
       'Existe uma tarefa nova, criada no mesmo dia, que executa um programa de uma pasta temporária a cada logon.', 1, 13
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar as tarefas agendadas');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Verificar o arquivo hosts',
       'Há linhas redirecionando sites de bancos e do antivírus para endereços estranhos.', 1, 13
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Verificar o arquivo hosts');

INSERT INTO acao (cenario_id, descricao, resultado, relevante, pontos)
SELECT c.id, 'Trocar apenas a página inicial do navegador',
       'A página volta a mudar sozinha no próximo logon: a causa continua ativa.', 0, 0
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM acao a WHERE a.cenario_id = c.id AND a.descricao = 'Trocar apenas a página inicial do navegador');

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 1, 'Se o problema volta sozinho, existe um mecanismo de persistência. Procure o que roda a cada logon.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 1);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 2, 'Junte as datas: extensão, programas extras e tarefa agendada nasceram no mesmo dia. Qual foi o evento comum?'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 2);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 3, 'Não confie só no antivírus que foi desligado: verifique navegador, inicialização, tarefas agendadas e o arquivo hosts.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 3);

INSERT INTO dica (cenario_id, nivel, texto)
SELECT c.id, 4, 'Remova o pacote inteiro: desinstale o otimizador e os extras, apague a extensão e a tarefa agendada, limpe o hosts e só então reative o antivírus e varra o sistema.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM dica d WHERE d.cenario_id = c.id AND d.nivel = 4);

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Software malicioso com persistência no sistema', 1,
       'Extensão desconhecida, tarefa agendada a cada logon e arquivo hosts alterado mantêm o problema ativo e desligam o antivírus.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Software malicioso com persistência no sistema');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Navegador desatualizado', 0,
       'A versão do navegador não explica o antivírus desligando nem as alterações que voltam a cada logon.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Navegador desatualizado');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Roteador invadido redirecionando o tráfego', 0,
       'As alterações encontradas estão no próprio computador: extensão, tarefa agendada e arquivo hosts.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Roteador invadido redirecionando o tráfego');

INSERT INTO diagnostico (cenario_id, descricao, correto, explicacao)
SELECT c.id, 'Antivírus com licença vencida', 0,
       'Licença vencida não reativa e desativa sozinha nem altera o navegador e o arquivo hosts.'
FROM cenario c WHERE c.titulo = 'O antivírus desligou sozinho e o navegador abre sites estranhos' AND c.criado_por IS NULL
  AND NOT EXISTS (SELECT 1 FROM diagnostico d WHERE d.cenario_id = c.id AND d.descricao = 'Antivírus com licença vencida');

-- ============================================================================
-- CONFERÊNCIAS FINAIS
-- ============================================================================

-- Lista os cenários ativos.
SELECT id, titulo, categoria, dificuldade, ativo
FROM cenario
ORDER BY id;

-- Quantidade de ações, dicas e diagnósticos por cenário.
SELECT
    c.id,
    c.titulo,
    (SELECT COUNT(*) FROM acao a WHERE a.cenario_id = c.id) AS total_acoes,
    (SELECT COUNT(*) FROM dica d WHERE d.cenario_id = c.id) AS total_dicas,
    (SELECT COUNT(*) FROM diagnostico g WHERE g.cenario_id = c.id) AS total_diagnosticos,
    (SELECT COUNT(*) FROM diagnostico g WHERE g.cenario_id = c.id AND g.correto = TRUE) AS diagnosticos_corretos
FROM cenario c
ORDER BY c.id;

-- Lista as tabelas presentes no banco.
SHOW TABLES;

-- Verifica ações duplicadas por tentativa. O resultado esperado é vazio.
SELECT tentativa_id, acao_id, COUNT(*) AS quantidade
FROM acao_tentativa
GROUP BY tentativa_id, acao_id
HAVING COUNT(*) > 1;

-- Verifica respostas duplicadas por tentativa. O resultado esperado é vazio.
SELECT tentativa_id, diagnostico_id, COUNT(*) AS quantidade
FROM resposta_diagnostico
GROUP BY tentativa_id, diagnostico_id
HAVING COUNT(*) > 1;

-- Verifica e-mails duplicados entre usuários (sem diferenciar
-- maiúsculas/minúsculas). O resultado esperado é vazio; se aparecer
-- algum e-mail aqui, a UNIQUE uq_usuario_email NÃO foi criada:
-- corrija os cadastros repetidos e execute o script de novo.
SELECT LOWER(email) AS email, COUNT(*) AS quantidade
FROM usuario
GROUP BY LOWER(email)
HAVING COUNT(*) > 1;
