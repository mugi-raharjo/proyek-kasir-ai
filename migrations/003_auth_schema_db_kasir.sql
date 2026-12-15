-- MANUAL MIGRATION DESIGN for db_kasir; NOT APPLIED.
--
-- Safety: the only executable statements in this file are read-only SELECTs
-- and session-local SET assignments. Every CREATE/ALTER statement is commented
-- and must be copied and executed one block at a time after review.
-- Do not uncomment or execute the entire file.
--
-- Scope:
--   * create empty app_users and app_sessions tables if preflight confirms
--     that neither exists;
--   * add nullable signed INT transaksi.user_id with DEFAULT NULL;
--   * add exact indexes and foreign keys;
--   * never copy accounts from db_kasir_auth_test;
--   * never update/delete product, stock, transaction, or detail rows.
--
-- MySQL DDL implicitly commits. ROLLBACK cannot undo DDL that succeeded.
-- Keep all application/database writers stopped from backup through postflight.

-- ============================================================================
-- STAGE 0: READ-ONLY PREFLIGHT
-- Run in one connection to db_kasir. Keep that connection open because the
-- baseline below is stored only in session variables.
-- Stop if DATABASE() is not db_kasir, any business table is missing or not
-- InnoDB, an auth table already exists, transaksi.user_id already exists, or
-- the structure/constraints/triggers are unexpected or ambiguous.
-- ============================================================================

SELECT DATABASE() AS active_database, VERSION() AS mysql_version;

SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN (
      'produk', 'transaksi', 'detail_transaksi', 'app_users', 'app_sessions'
  )
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       EXTRA, GENERATION_EXPRESSION
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN ('produk', 'transaksi', 'detail_transaksi')
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT TABLE_NAME, TRIGGER_NAME, EVENT_MANIPULATION, ACTION_TIMING
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'db_kasir'
  AND EVENT_OBJECT_TABLE IN (
      'produk', 'transaksi', 'detail_transaksi', 'app_users', 'app_sessions'
  )
ORDER BY EVENT_OBJECT_TABLE, TRIGGER_NAME;

SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME,
       SUB_PART, INDEX_TYPE, COLLATION
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN ('produk', 'transaksi', 'detail_transaksi')
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

SELECT kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.COLUMN_NAME,
       kcu.ORDINAL_POSITION, kcu.REFERENCED_TABLE_SCHEMA,
       kcu.REFERENCED_TABLE_NAME, kcu.REFERENCED_COLUMN_NAME,
       rc.DELETE_RULE, rc.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS kcu
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
  ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
 AND rc.TABLE_NAME = kcu.TABLE_NAME
 AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir'
  AND kcu.TABLE_NAME IN ('transaksi', 'detail_transaksi')
  AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.ORDINAL_POSITION;

-- Aggregate baselines only; no account, token, hash, customer, or transaction
-- detail values are selected.
SELECT
    (SELECT COUNT(*) FROM `db_kasir`.`produk`) AS product_rows_before,
    (SELECT COALESCE(SUM(stok), 0) FROM `db_kasir`.`produk`)
        AS total_stock_before,
    (SELECT COUNT(*) FROM `db_kasir`.`transaksi`) AS transactions_before,
    (SELECT COUNT(*) FROM `db_kasir`.`detail_transaksi`)
        AS transaction_details_before,
    (SELECT COUNT(*)
     FROM information_schema.TABLES
     WHERE TABLE_SCHEMA = 'db_kasir'
       AND TABLE_NAME IN ('app_users', 'app_sessions'))
        AS existing_auth_tables;

SET @kasir_auth_product_rows_before = (
    SELECT COUNT(*) FROM `db_kasir`.`produk`
);
SET @kasir_auth_total_stock_before = (
    SELECT COALESCE(SUM(stok), 0) FROM `db_kasir`.`produk`
);
SET @kasir_auth_transactions_before = (
    SELECT COUNT(*) FROM `db_kasir`.`transaksi`
);
SET @kasir_auth_details_before = (
    SELECT COUNT(*) FROM `db_kasir`.`detail_transaksi`
);
SET @kasir_auth_user_id_column_before = (
    SELECT COUNT(*)
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir'
      AND TABLE_NAME = 'transaksi'
      AND COLUMN_NAME = 'user_id'
);

SELECT
    @kasir_auth_product_rows_before AS product_rows_baseline,
    @kasir_auth_total_stock_before AS total_stock_baseline,
    @kasir_auth_transactions_before AS transaction_rows_baseline,
    @kasir_auth_details_before AS transaction_detail_rows_baseline,
    @kasir_auth_user_id_column_before AS transaction_user_id_column_exists;

-- Preflight acceptance:
-- 1. The target must be exactly db_kasir.
-- 2. produk, transaksi, detail_transaksi must exist and use InnoDB.
-- 3. app_users/app_sessions and transaksi.user_id must be absent. If present,
--    stop and review actual definitions; do not create duplicates or guess.
-- 4. Review the full column/index/FK metadata above. In particular preserve
--    the existing detail_transaksi FKs and their ON DELETE/ON UPDATE rules.
-- 5. If any triggers or ambiguous definitions exist, stop for DBA review.
-- 6. Make and verify a restorable full backup before any DDL.

-- ============================================================================
-- STAGE 1: CREATE EMPTY AUTH TABLES
-- Only after Stage 0 is accepted and a verified backup exists.
-- Execute each complete block manually. Do not insert or copy account rows.
-- ============================================================================

-- BEGIN MIGRATION BLOCK: create_app_users
-- CREATE TABLE `db_kasir`.`app_users` (
--     `id` INT NOT NULL AUTO_INCREMENT,
--     `full_name` VARCHAR(150) NULL DEFAULT NULL,
--     `email` VARCHAR(254) NOT NULL,
--     `password_hash` VARCHAR(512) NOT NULL,
--     `role` ENUM('admin', 'cashier') NOT NULL,
--     `is_active` TINYINT(1) NOT NULL DEFAULT 1,
--     `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
--     `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
--         ON UPDATE CURRENT_TIMESTAMP(6),
--     PRIMARY KEY (`id`),
--     UNIQUE KEY `uq_app_users_email` (`email`)
-- ) ENGINE=InnoDB DEFAULT CHARACTER SET=utf8mb4;
-- END MIGRATION BLOCK: create_app_users

-- BEGIN MIGRATION BLOCK: create_app_sessions
-- CREATE TABLE `db_kasir`.`app_sessions` (
--     `token_hash` BINARY(32) NOT NULL,
--     `user_id` INT NOT NULL,
--     `csrf_token_hash` BINARY(32) NOT NULL,
--     `created_at` DATETIME(6) NOT NULL,
--     `expires_at` DATETIME(6) NOT NULL,
--     `last_seen_at` DATETIME(6) NOT NULL,
--     `revoked_at` DATETIME(6) NULL DEFAULT NULL,
--     PRIMARY KEY (`token_hash`),
--     KEY `idx_app_sessions_user_id` (`user_id`),
--     CONSTRAINT `fk_app_sessions_user_id_app_users`
--         FOREIGN KEY (`user_id`)
--         REFERENCES `db_kasir`.`app_users` (`id`)
--         ON DELETE CASCADE ON UPDATE RESTRICT
-- ) ENGINE=InnoDB DEFAULT CHARACTER SET=utf8mb4;
-- END MIGRATION BLOCK: create_app_sessions

-- Verify Stage 1 metadata before continuing:
-- app_users.id is signed INT NOT NULL AUTO_INCREMENT PRIMARY KEY;
-- email is unique; role is exactly ENUM('admin','cashier');
-- full_name is nullable VARCHAR(150) for compatibility with the secure CLI
-- provisioners; created_at/updated_at are DATETIME(6);
-- session hashes are BINARY(32); app_sessions.user_id is signed INT NOT NULL;
-- its FK targets app_users.id with ON DELETE CASCADE / ON UPDATE RESTRICT.
-- All three tables must use InnoDB.

-- ============================================================================
-- STAGE 2: ADD TRANSACTION OWNER COLUMN
-- Run only when the preflight confirmed transaksi.user_id is absent.
-- Adding a nullable column must leave every existing transaction unowned.
-- ============================================================================

-- BEGIN MIGRATION BLOCK: add_transaction_user_id
-- ALTER TABLE `db_kasir`.`transaksi`
--     ADD COLUMN `user_id` INT NULL DEFAULT NULL,
--     ADD INDEX `idx_transaksi_user_id` (`user_id`);
-- END MIGRATION BLOCK: add_transaction_user_id

-- Verify signed INT, NULL, DEFAULT NULL and the exact single-column BTREE
-- index before adding the FK. Do not alter existing transaction/detail rows.
SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, EXTRA
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME = 'transaksi'
  AND COLUMN_NAME = 'user_id';

SELECT INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME, SUB_PART,
       INDEX_TYPE, COLLATION
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME = 'transaksi'
  AND COLUMN_NAME = 'user_id'
ORDER BY INDEX_NAME, SEQ_IN_INDEX;

-- ============================================================================
-- STAGE 3: CHECK ORPHANS, THEN ADD TRANSACTION FK
-- Stop unless the orphan count is zero and index/column definitions match.
-- ============================================================================

SELECT COUNT(*) AS orphan_transaction_user_ids
FROM `db_kasir`.`transaksi` AS t
LEFT JOIN `db_kasir`.`app_users` AS u ON u.id = t.user_id
WHERE t.user_id IS NOT NULL
  AND u.id IS NULL;

-- BEGIN MIGRATION BLOCK: add_transaction_user_fk
-- ALTER TABLE `db_kasir`.`transaksi`
--     ADD CONSTRAINT `fk_transaksi_user_id_app_users`
--         FOREIGN KEY (`user_id`)
--         REFERENCES `db_kasir`.`app_users` (`id`)
--         ON DELETE SET NULL ON UPDATE RESTRICT;
-- END MIGRATION BLOCK: add_transaction_user_fk

-- ============================================================================
-- STAGE 4: READ-ONLY POSTFLIGHT
-- Run in the same connection as Stage 0. Require every *_unchanged result to
-- be 1, every orphan count to be 0, and every new transaction.user_id to be
-- NULL. Run before provisioning any account or restarting writers.
-- ============================================================================

SELECT
    @kasir_auth_product_rows_before =
        (SELECT COUNT(*) FROM `db_kasir`.`produk`)
        AS product_row_count_unchanged,
    @kasir_auth_total_stock_before =
        (SELECT COALESCE(SUM(stok), 0) FROM `db_kasir`.`produk`)
        AS stock_total_unchanged,
    @kasir_auth_transactions_before =
        (SELECT COUNT(*) FROM `db_kasir`.`transaksi`)
        AS transaction_row_count_unchanged,
    @kasir_auth_details_before =
        (SELECT COUNT(*) FROM `db_kasir`.`detail_transaksi`)
        AS detail_row_count_unchanged,
    (SELECT COUNT(*) FROM `db_kasir`.`transaksi`
     WHERE user_id IS NULL) = @kasir_auth_transactions_before
        AS all_legacy_transactions_unowned,
    (SELECT COUNT(*)
     FROM `db_kasir`.`app_users`) = 0 AS no_accounts_copied,
    (SELECT COUNT(*)
     FROM `db_kasir`.`app_sessions`) = 0 AS no_sessions_created;

SELECT COUNT(*) AS orphan_transaction_user_ids
FROM `db_kasir`.`transaksi` AS t
LEFT JOIN `db_kasir`.`app_users` AS u ON u.id = t.user_id
WHERE t.user_id IS NOT NULL
  AND u.id IS NULL;

SELECT COUNT(*) AS orphan_session_user_ids
FROM `db_kasir`.`app_sessions` AS s
LEFT JOIN `db_kasir`.`app_users` AS u ON u.id = s.user_id
WHERE u.id IS NULL;

SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN (
      'produk', 'transaksi', 'detail_transaksi', 'app_users', 'app_sessions'
  )
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       EXTRA
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN ('app_users', 'app_sessions', 'transaksi')
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME,
       SUB_PART, INDEX_TYPE, COLLATION
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'db_kasir'
  AND TABLE_NAME IN ('app_users', 'app_sessions', 'transaksi')
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

SELECT kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.COLUMN_NAME,
       kcu.ORDINAL_POSITION, kcu.REFERENCED_TABLE_SCHEMA,
       kcu.REFERENCED_TABLE_NAME, kcu.REFERENCED_COLUMN_NAME,
       rc.DELETE_RULE, rc.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS kcu
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
  ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
 AND rc.TABLE_NAME = kcu.TABLE_NAME
 AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir'
  AND kcu.TABLE_NAME IN ('app_sessions', 'transaksi')
  AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.ORDINAL_POSITION;

-- ============================================================================
-- PROVISIONING AND RECOVERY
-- ============================================================================
-- No account is copied from db_kasir_auth_test. After DBA approval, successful
-- postflight, and while writers remain stopped, provision the first admin
-- interactively (password via getpass, Argon2id hash):
--     python provision_admin.py create --email admin@example.com
-- Only after that admin can log in, provision cashiers through the admin UI or
-- the interactive CLI:
--     python provision_cashier.py create --email cashier@example.com
--
-- If any stage fails: stop immediately, keep writers stopped, capture only
-- non-sensitive error/metadata, and have a DBA inspect the actual schema.
-- Do not rerun blindly, issue DROP/TRUNCATE, or assume ROLLBACK removes DDL.
-- Recovery is an operator-approved forward repair or restoration from the
-- verified full backup under a separate incident plan. Check for writes made
-- after the backup before any restoration. Restart writers only after every
-- postflight check passes.
