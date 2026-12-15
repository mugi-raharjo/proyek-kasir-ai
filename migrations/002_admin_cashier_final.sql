-- FINAL MANUAL MIGRATION for db_kasir_auth_test.
-- This file supersedes 001_auth_role_migration.sql, which is an unexecuted draft.
-- Do not run this file as one batch. Follow each stage and inspect every
-- preflight result before running any DDL. Keep all application writers stopped
-- through post-migration verification.
--
-- This migration:
--   * changes app_users.role from ENUM('admin','customer') to
--     ENUM('admin','cashier');
--   * preserves admin rows and admin sessions;
--   * converts existing customer rows to inactive cashier rows and revokes
--     only their unexpired, unrevoked sessions;
--   * adds nullable signed INT transaksi.user_id and its FK only if missing;
--   * does not delete users or modify transaction/detail rows.
--
-- MySQL DDL implicitly commits. If a stage fails, stop and inspect the actual
-- schema/data before proceeding. Never blindly rerun this migration.
--
-- Every DDL/DML reference is schema-qualified to db_kasir_auth_test. No
-- CREATE/DROP/GRANT/REVOKE/CALL is performed by this file.

USE `db_kasir_auth_test`;

-- ============================================================================
-- STAGE 0: READ-ONLY PREFLIGHT
-- Execute only this stage first. Stop unless DATABASE() is exactly
-- db_kasir_auth_test, the source role ENUM is exactly admin/customer, the
-- app_users.id/app_sessions.user_id types are signed INT, all required tables
-- are InnoDB, and there are no unreviewed triggers or conflicting constraints.
-- ============================================================================

SELECT DATABASE() AS active_database, VERSION() AS mysql_version;

SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN (
      'app_users', 'app_sessions', 'transaksi', 'detail_transaksi'
  )
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       CHARACTER_SET_NAME, COLLATION_NAME, EXTRA, GENERATION_EXPRESSION
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND (
      (TABLE_NAME = 'app_users'
       AND COLUMN_NAME IN (
           'id', 'email', 'password_hash', 'role', 'is_active',
           'created_at', 'updated_at'
       ))
      OR (TABLE_NAME = 'app_sessions'
          AND COLUMN_NAME IN (
              'token_hash', 'user_id', 'csrf_token_hash', 'created_at',
              'expires_at', 'last_seen_at', 'revoked_at'
          ))
      OR (TABLE_NAME = 'transaksi'
          AND COLUMN_NAME IN (
              'id', 'user_id', 'tanggal', 'total', 'uang_diterima', 'kembalian'
          ))
      OR TABLE_NAME = 'detail_transaksi'
  )
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT role, is_active, COUNT(*) AS account_count
FROM `db_kasir_auth_test`.`app_users`
GROUP BY role, is_active
ORDER BY role, is_active;

SELECT
    SUM(role = 'admin') AS admin_accounts_before,
    SUM(role = 'customer') AS customer_accounts_before,
    SUM(role = 'cashier') AS cashier_accounts_before
FROM `db_kasir_auth_test`.`app_users`;

SET @authmig_cashier_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users` WHERE role = 'cashier'
);

SELECT TABLE_NAME, TRIGGER_NAME, EVENT_MANIPULATION, ACTION_TIMING
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'db_kasir_auth_test'
  AND EVENT_OBJECT_TABLE IN (
      'app_users', 'app_sessions', 'transaksi', 'detail_transaksi'
  );

SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME,
       SUB_PART, INDEX_TYPE, COLLATION, IS_VISIBLE, EXPRESSION
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN (
      'app_users', 'app_sessions', 'transaksi', 'detail_transaksi'
  )
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

SELECT kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.COLUMN_NAME,
       kcu.ORDINAL_POSITION, kcu.REFERENCED_TABLE_SCHEMA,
       kcu.REFERENCED_TABLE_NAME, kcu.REFERENCED_COLUMN_NAME,
       (SELECT COUNT(*)
        FROM information_schema.KEY_COLUMN_USAGE AS fk_columns
        WHERE fk_columns.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
          AND fk_columns.TABLE_NAME = kcu.TABLE_NAME
          AND fk_columns.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME)
           AS foreign_key_column_count,
       rc.DELETE_RULE, rc.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS kcu
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
  ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
 AND rc.TABLE_NAME = kcu.TABLE_NAME
 AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
  AND kcu.TABLE_NAME IN (
      'app_sessions', 'transaksi', 'detail_transaksi'
  )
  AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME;

-- A zero exact index count means the index is missing and may be added after
-- checking that the proposed index name is unused. More than one is ambiguous.
SELECT 'app_sessions' AS table_name,
       (SELECT COUNT(*) FROM (
            SELECT INDEX_NAME
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
              AND TABLE_NAME = 'app_sessions'
            GROUP BY INDEX_NAME
            HAVING COUNT(*) = 1
               AND MAX(SEQ_IN_INDEX) = 1
               AND MAX(COLUMN_NAME) = 'user_id'
               AND MAX(NON_UNIQUE) = 1
               AND MAX(SUB_PART) IS NULL
               AND MAX(INDEX_TYPE) = 'BTREE'
               AND MAX(COLLATION) = 'A'
               AND MAX(IS_VISIBLE) = 'YES'
               AND MAX(EXPRESSION) IS NULL
       ) AS exact_indexes) AS exact_user_id_index_count
UNION ALL
SELECT 'transaksi',
       (SELECT COUNT(*) FROM (
            SELECT INDEX_NAME
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
              AND TABLE_NAME = 'transaksi'
            GROUP BY INDEX_NAME
            HAVING COUNT(*) = 1
               AND MAX(SEQ_IN_INDEX) = 1
               AND MAX(COLUMN_NAME) = 'user_id'
               AND MAX(NON_UNIQUE) = 1
               AND MAX(SUB_PART) IS NULL
               AND MAX(INDEX_TYPE) = 'BTREE'
               AND MAX(COLLATION) = 'A'
               AND MAX(IS_VISIBLE) = 'YES'
               AND MAX(EXPRESSION) IS NULL
       ) AS exact_indexes);

-- For each FK, exact count=1 and existing count=1 means valid; exact=0 and
-- existing=0 means missing and may be added after orphan checks. All other
-- combinations are conflicting/ambiguous and must stop the migration.
SELECT 'app_sessions.user_id' AS relation_name,
       (SELECT COUNT(*) FROM (
            SELECT kcu.CONSTRAINT_NAME
            FROM information_schema.KEY_COLUMN_USAGE AS kcu
            JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
              ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
             AND rc.TABLE_NAME = kcu.TABLE_NAME
             AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
              AND kcu.TABLE_NAME = 'app_sessions'
              AND kcu.COLUMN_NAME = 'user_id'
              AND kcu.ORDINAL_POSITION = 1
              AND kcu.REFERENCED_TABLE_SCHEMA = 'db_kasir_auth_test'
              AND kcu.REFERENCED_TABLE_NAME = 'app_users'
              AND kcu.REFERENCED_COLUMN_NAME = 'id'
              AND rc.DELETE_RULE = 'CASCADE'
              AND rc.UPDATE_RULE = 'RESTRICT'
            GROUP BY kcu.CONSTRAINT_NAME
            HAVING COUNT(*) = 1
               AND (SELECT COUNT(*)
                    FROM information_schema.KEY_COLUMN_USAGE AS parts
                    WHERE parts.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
                      AND parts.TABLE_NAME = 'app_sessions'
                      AND parts.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME) = 1
       ) AS exact_fks) AS exact_fk_count,
       (SELECT COUNT(DISTINCT CONSTRAINT_NAME)
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND TABLE_NAME = 'app_sessions'
          AND COLUMN_NAME = 'user_id'
          AND REFERENCED_TABLE_NAME IS NOT NULL) AS existing_user_id_fk_count
UNION ALL
SELECT 'transaksi.user_id',
       (SELECT COUNT(*) FROM (
            SELECT kcu.CONSTRAINT_NAME
            FROM information_schema.KEY_COLUMN_USAGE AS kcu
            JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
              ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
             AND rc.TABLE_NAME = kcu.TABLE_NAME
             AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
              AND kcu.TABLE_NAME = 'transaksi'
              AND kcu.COLUMN_NAME = 'user_id'
              AND kcu.ORDINAL_POSITION = 1
              AND kcu.REFERENCED_TABLE_SCHEMA = 'db_kasir_auth_test'
              AND kcu.REFERENCED_TABLE_NAME = 'app_users'
              AND kcu.REFERENCED_COLUMN_NAME = 'id'
              AND rc.DELETE_RULE = 'RESTRICT'
              AND rc.UPDATE_RULE = 'RESTRICT'
            GROUP BY kcu.CONSTRAINT_NAME
            HAVING COUNT(*) = 1
               AND (SELECT COUNT(*)
                    FROM information_schema.KEY_COLUMN_USAGE AS parts
                    WHERE parts.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
                      AND parts.TABLE_NAME = 'transaksi'
                      AND parts.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME) = 1
       ) AS exact_fks),
       (SELECT COUNT(DISTINCT CONSTRAINT_NAME)
        FROM information_schema.KEY_COLUMN_USAGE
        WHERE CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND TABLE_NAME = 'transaksi'
          AND COLUMN_NAME = 'user_id'
          AND REFERENCED_TABLE_NAME IS NOT NULL);

-- Review all metadata against the expected schema, not just the object names:
-- app_users.id is signed INT NOT NULL AUTO_INCREMENT and the primary key;
-- email is VARCHAR(254) UNIQUE; password_hash is VARCHAR(255) ASCII/BINARY;
-- role is ENUM('admin','customer') NOT NULL DEFAULT 'customer';
-- is_active is TINYINT(1) NOT NULL DEFAULT 1; account timestamps are DATETIME(6).
-- app_sessions.token_hash and csrf_token_hash are BINARY(32), token_hash is
-- the single-column primary key, user_id is signed INT NOT NULL, session times
-- are DATETIME(6), and revoked_at is nullable.
-- transaksi.user_id, if present, must be signed INT NULL. Reject missing,
-- extra, composite, prefixed, invisible, or otherwise ambiguous key/FK
-- definitions unless an operator has reviewed and documented the exact shape.

-- If transaksi.user_id already exists, this must return zero before adding or
-- validating its FK. Do not execute this query if the preflight showed that the
-- column is absent.
-- SELECT COUNT(*) AS orphan_transaction_user_ids
-- FROM `db_kasir_auth_test`.`transaksi` AS t
-- LEFT JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = t.user_id
-- WHERE t.user_id IS NOT NULL AND u.id IS NULL;

-- If app_sessions.user_id has no FK, this must return zero before adding it:
-- SELECT COUNT(*) AS orphan_session_user_ids
-- FROM `db_kasir_auth_test`.`app_sessions` AS s
-- LEFT JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
-- WHERE u.id IS NULL;

-- Record these safe baselines in the same dedicated session for comparison
-- after migration. No email, password/hash, session token, or CSRF value is read.
SET @authmig_admin_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users` WHERE role = 'admin'
);
SET @authmig_customer_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users` WHERE role = 'customer'
);
SET @authmig_admin_sessions_before = (
    SELECT COUNT(*)
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'admin'
);
SET @authmig_transactions_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`
);
SET @authmig_transaction_details_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`detail_transaksi`
);
SET @authmig_transaction_user_column_added = (
    SELECT COUNT(*) = 0
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'transaksi'
      AND COLUMN_NAME = 'user_id'
);

-- Session-local SHA-256 fingerprints allow exact set comparisons without
-- creating snapshot tables or displaying identifiers, emails, password hashes,
-- tokens, or CSRF values. The row-hash list is never selected for display.
-- Stop if any *_complete flag below is false (GROUP_CONCAT truncation).
SET SESSION group_concat_max_len = LEAST(@@max_allowed_packet, 67108864);
SET @authmig_cutoff = UTC_TIMESTAMP(6);

SET @authmig_customer_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'customer'
);
SET @authmig_customer_fingerprint_before =
    SHA2(COALESCE(@authmig_customer_rows_before, ''), 256);
SET @authmig_customer_fingerprint_complete_before =
    IF(
        @authmig_customer_before = 0,
        @authmig_customer_rows_before IS NULL,
        OCTET_LENGTH(@authmig_customer_rows_before)
            = @authmig_customer_before * 64
    );

SET @authmig_admin_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash, role, is_active,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin'
);
SET @authmig_admin_fingerprint_before =
    SHA2(COALESCE(@authmig_admin_rows_before, ''), 256);
SET @authmig_admin_fingerprint_complete_before =
    IF(
        @authmig_admin_before = 0,
        @authmig_admin_rows_before IS NULL,
        OCTET_LENGTH(@authmig_admin_rows_before)
            = @authmig_admin_before * 64
    );

SET @authmig_admin_session_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'admin'
);
SET @authmig_admin_session_fingerprint_before =
    SHA2(COALESCE(@authmig_admin_session_rows_before, ''), 256);
SET @authmig_admin_session_fingerprint_complete_before =
    IF(
        @authmig_admin_sessions_before = 0,
        @authmig_admin_session_rows_before IS NULL,
        OCTET_LENGTH(@authmig_admin_session_rows_before)
            = @authmig_admin_sessions_before * 64
    );

SET @authmig_customer_sessions_before = (
    SELECT COUNT(*)
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND s.revoked_at IS NULL
      AND s.expires_at > @authmig_cutoff
);
SET @authmig_customer_session_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND s.revoked_at IS NULL
      AND s.expires_at > @authmig_cutoff
);
SET @authmig_customer_session_fingerprint_before =
    SHA2(COALESCE(@authmig_customer_session_rows_before, ''), 256);
SET @authmig_customer_session_fingerprint_complete_before =
    IF(
        @authmig_customer_sessions_before = 0,
        @authmig_customer_session_rows_before IS NULL,
        OCTET_LENGTH(@authmig_customer_session_rows_before)
            = @authmig_customer_sessions_before * 64
    );

SET @authmig_customer_other_sessions_before = (
    SELECT COUNT(*)
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND NOT (
          s.revoked_at IS NULL
          AND s.expires_at > @authmig_cutoff
      )
);
SET @authmig_customer_other_session_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND NOT (
          s.revoked_at IS NULL
          AND s.expires_at > @authmig_cutoff
      )
);
SET @authmig_customer_other_session_fingerprint_before =
    SHA2(COALESCE(@authmig_customer_other_session_rows_before, ''), 256);
SET @authmig_customer_other_session_fingerprint_complete_before =
    IF(
        @authmig_customer_other_sessions_before = 0,
        @authmig_customer_other_session_rows_before IS NULL,
        OCTET_LENGTH(@authmig_customer_other_session_rows_before)
            = @authmig_customer_other_sessions_before * 64
    );

SELECT
    @authmig_admin_before AS admin_accounts_before,
    @authmig_customer_before AS customer_accounts_before,
    @authmig_cashier_before AS cashier_accounts_before,
    @authmig_transaction_user_column_added AS transaction_user_column_absent_before,
    @authmig_admin_sessions_before AS admin_sessions_before,
    @authmig_customer_sessions_before AS customer_sessions_to_revoke,
    @authmig_customer_other_sessions_before AS other_customer_sessions,
    @authmig_customer_fingerprint_complete_before
        AS customer_fingerprint_complete,
    @authmig_admin_fingerprint_complete_before
        AS admin_fingerprint_complete,
    @authmig_admin_session_fingerprint_complete_before
        AS admin_session_fingerprint_complete,
    @authmig_customer_session_fingerprint_complete_before
        AS target_customer_session_fingerprint_complete,
    @authmig_customer_other_session_fingerprint_complete_before
        AS other_customer_session_fingerprint_complete;

-- ============================================================================
-- STAGE 1: ADD TRANSACTION OWNERSHIP COLUMN/CONSTRAINTS WHEN NEEDED
-- Use preflight metadata to select exactly one applicable path. Do not run an
-- ADD for an object that already exists. Stop if an existing object conflicts.
-- All paths use signed INT, matching app_users.id.
-- ============================================================================

-- PATH A (only when transaksi.user_id is absent):
-- ALTER TABLE `db_kasir_auth_test`.`transaksi`
--     ADD COLUMN `user_id` INT NULL,
--     ADD INDEX `idx_transaksi_user_id` (`user_id`),
--     ADD CONSTRAINT `fk_transaksi_user_id_app_users`
--         FOREIGN KEY (`user_id`)
--         REFERENCES `db_kasir_auth_test`.`app_users` (`id`)
--         ON DELETE RESTRICT ON UPDATE RESTRICT;

-- PATH B (when transaksi.user_id exists, is signed INT NULL, has no suitable
-- single-column user_id index, and the proposed index name is unused):
-- ALTER TABLE `db_kasir_auth_test`.`transaksi`
--     ADD INDEX `idx_transaksi_user_id` (`user_id`);

-- PATH C (when transaksi.user_id exists and has no FK, and the proposed
-- constraint name is unused; preflight must show zero orphan IDs):
-- ALTER TABLE `db_kasir_auth_test`.`transaksi`
--     ADD CONSTRAINT `fk_transaksi_user_id_app_users`
--         FOREIGN KEY (`user_id`)
--         REFERENCES `db_kasir_auth_test`.`app_users` (`id`)
--         ON DELETE RESTRICT ON UPDATE RESTRICT;

-- app_sessions.user_id must remain signed INT NOT NULL and reference
-- app_users.id with ON DELETE CASCADE / ON UPDATE RESTRICT. If its FK is
-- absent, first verify there are no orphan session user IDs, then apply the
-- following only if the matching single-column index/FK is missing:
-- ALTER TABLE `db_kasir_auth_test`.`app_sessions`
--     ADD INDEX `idx_app_sessions_user_id` (`user_id`);
-- ALTER TABLE `db_kasir_auth_test`.`app_sessions`
--     ADD CONSTRAINT `fk_app_sessions_user_id_app_users`
--         FOREIGN KEY (`user_id`)
--         REFERENCES `db_kasir_auth_test`.`app_users` (`id`)
--         ON DELETE CASCADE ON UPDATE RESTRICT;

-- After any selected PATH, rerun the metadata/orphan preflight queries and
-- confirm matching indexes/FKs, signed INT types, nullable transaction user_id,
-- non-null session user_id, and zero orphan references before continuing.
-- Record the post-Stage-1 baseline for existing or newly added transaction
-- ownership values:
SET @authmig_null_transaction_users_before = (
    SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`
    WHERE user_id IS NULL
);
SET @authmig_transaction_user_rows_before = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(id, user_id) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`transaksi`
);
SET @authmig_transaction_user_fingerprint_before =
    SHA2(COALESCE(@authmig_transaction_user_rows_before, ''), 256);
SET @authmig_transaction_user_fingerprint_complete_before =
    IF(
        @authmig_transactions_before = 0,
        @authmig_transaction_user_rows_before IS NULL,
        OCTET_LENGTH(@authmig_transaction_user_rows_before)
            = @authmig_transactions_before * 64
    );

SELECT
    @authmig_transactions_before AS transaction_rows_before,
    @authmig_transaction_details_before AS transaction_detail_rows_before,
    @authmig_null_transaction_users_before AS null_user_rows_before,
    @authmig_transaction_user_fingerprint_complete_before
        AS transaction_user_fingerprint_complete;

-- ============================================================================
-- STAGE 2: EXPAND ROLE ENUM
-- Run only after Stage 0 and Stage 1 pass. The source role column must be
-- ENUM('admin','customer') NOT NULL DEFAULT 'customer', with ordinary visible
-- column attributes and no generated expression. Charset/collation are read
-- from the column and preserved rather than assumed. Execute this block
-- separately after reviewing the preflight; it is commented to prevent an
-- accidental whole-file execution.
-- ============================================================================

-- SELECT CHARACTER_SET_NAME, COLLATION_NAME
-- INTO @authmig_role_charset, @authmig_role_collation
-- FROM information_schema.COLUMNS
-- WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
--   AND TABLE_NAME = 'app_users'
--   AND COLUMN_NAME = 'role';
--
-- SET @authmig_role_expand = CONCAT(
--     'ALTER TABLE `db_kasir_auth_test`.`app_users` ',
--     'MODIFY COLUMN `role` ENUM(''admin'',''customer'',''cashier'') ',
--     'CHARACTER SET `', @authmig_role_charset, '` ',
--     'COLLATE `', @authmig_role_collation, '` ',
--     'NOT NULL DEFAULT ''customer'''
-- );
-- PREPARE authmig_role_expand_stmt FROM @authmig_role_expand;
-- EXECUTE authmig_role_expand_stmt;
-- DEALLOCATE PREPARE authmig_role_expand_stmt;
-- SET @authmig_role_expand = NULL;

-- Verify Stage 2 before DML.
SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME = 'app_users'
  AND COLUMN_NAME = 'role';

-- ============================================================================
-- STAGE 3: CONVERT LEGACY CUSTOMER ACCOUNTS
-- Run this DML block on the same dedicated connection. Inspect the validation
-- result before COMMIT. If any count/postcondition is unexpected, ROLLBACK and
-- stop. DDL from earlier stages is already committed and must be inspected.
-- The mutating statements are commented out; execute them individually only
-- after reviewing the preflight and expanding the ENUM in Stage 2.
-- ============================================================================

-- START TRANSACTION;
--
-- UPDATE `db_kasir_auth_test`.`app_sessions` AS s
-- JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
-- SET s.revoked_at = @authmig_cutoff
-- WHERE u.role = 'customer'
--   AND s.revoked_at IS NULL
--   AND s.expires_at > @authmig_cutoff;
-- SET @authmig_customer_sessions_revoked = ROW_COUNT();
--
-- UPDATE `db_kasir_auth_test`.`app_users`
-- SET role = 'cashier', is_active = 0
-- WHERE role = 'customer';
-- SET @authmig_customers_converted = ROW_COUNT();

-- After running the DML, these fingerprints compare the exact customer account
-- set, all admin account data, all admin session records, and both customer
-- session cohorts. They stay in session variables; only pass/fail flags are
-- selected below. A false *_complete flag means truncation and requires
-- ROLLBACK.
SET @authmig_customer_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'cashier' AND is_active = 0
);
SET @authmig_customer_fingerprint_after =
    SHA2(COALESCE(@authmig_customer_rows_after, ''), 256);
SET @authmig_customer_fingerprint_complete_after =
    IF(
        @authmig_customers_converted = 0,
        @authmig_customer_rows_after IS NULL,
        OCTET_LENGTH(@authmig_customer_rows_after)
            = @authmig_customers_converted * 64
    );

SET @authmig_admin_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash, role, is_active,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin'
);
SET @authmig_admin_fingerprint_after =
    SHA2(COALESCE(@authmig_admin_rows_after, ''), 256);
SET @authmig_admin_fingerprint_complete_after =
    IF(
        @authmig_admin_before = 0,
        @authmig_admin_rows_after IS NULL,
        OCTET_LENGTH(@authmig_admin_rows_after)
            = @authmig_admin_before * 64
    );

SET @authmig_admin_session_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'admin'
);
SET @authmig_admin_session_fingerprint_after =
    SHA2(COALESCE(@authmig_admin_session_rows_after, ''), 256);
SET @authmig_admin_session_fingerprint_complete_after =
    IF(
        @authmig_admin_sessions_before = 0,
        @authmig_admin_session_rows_after IS NULL,
        OCTET_LENGTH(@authmig_admin_session_rows_after)
            = @authmig_admin_sessions_before * 64
    );

SET @authmig_customer_session_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'cashier'
      AND u.is_active = 0
      AND s.revoked_at = @authmig_cutoff
      AND s.expires_at > @authmig_cutoff
);
SET @authmig_customer_session_fingerprint_after =
    SHA2(COALESCE(@authmig_customer_session_rows_after, ''), 256);
SET @authmig_customer_session_fingerprint_complete_after =
    IF(
        @authmig_customer_sessions_revoked = 0,
        @authmig_customer_session_rows_after IS NULL,
        OCTET_LENGTH(@authmig_customer_session_rows_after)
            = @authmig_customer_sessions_revoked * 64
    );

SET @authmig_customer_other_session_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'cashier'
      AND u.is_active = 0
      AND NOT (
          s.revoked_at = @authmig_cutoff
          AND s.expires_at > @authmig_cutoff
      )
);
SET @authmig_customer_other_session_fingerprint_after =
    SHA2(COALESCE(@authmig_customer_other_session_rows_after, ''), 256);
SET @authmig_customer_other_session_fingerprint_complete_after =
    IF(
        @authmig_customer_other_sessions_before = 0,
        @authmig_customer_other_session_rows_after IS NULL,
        OCTET_LENGTH(@authmig_customer_other_session_rows_after)
            = @authmig_customer_other_sessions_before * 64
    );

SET @authmig_transaction_user_rows_before_commit = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(id, user_id) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`transaksi`
);
SET @authmig_transaction_user_fingerprint_before_commit =
    SHA2(COALESCE(@authmig_transaction_user_rows_before_commit, ''), 256);
SET @authmig_transaction_user_fingerprint_complete_before_commit =
    IF(
        @authmig_transactions_before = 0,
        @authmig_transaction_user_rows_before_commit IS NULL,
        OCTET_LENGTH(@authmig_transaction_user_rows_before_commit)
            = @authmig_transactions_before * 64
    );

SELECT
    @authmig_customer_before AS customers_expected_to_convert,
    @authmig_customers_converted AS customers_converted,
    @authmig_customer_sessions_before AS active_customer_sessions_expected,
    @authmig_customer_sessions_revoked AS active_customer_sessions_revoked,
    @authmig_admin_before AS admin_accounts_before,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role = 'admin') AS admin_accounts_after,
    @authmig_admin_sessions_before AS admin_sessions_before,
    (SELECT COUNT(*)
     FROM `db_kasir_auth_test`.`app_sessions` AS s
     JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
     WHERE u.role = 'admin') AS admin_sessions_after,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role = 'customer') AS customers_remaining,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role = 'cashier' AND is_active = 0)
       AS inactive_cashiers_after,
    (
        @authmig_customer_fingerprint_complete_before = 1
        AND @authmig_customer_fingerprint_complete_after = 1
        AND @authmig_customer_fingerprint_before
            = @authmig_customer_fingerprint_after
    ) AS exact_customer_rows_converted,
    (
        @authmig_admin_fingerprint_complete_before = 1
        AND @authmig_admin_fingerprint_complete_after = 1
        AND @authmig_admin_fingerprint_before
            = @authmig_admin_fingerprint_after
    ) AS admin_rows_unchanged,
    (
        @authmig_admin_session_fingerprint_complete_before = 1
        AND @authmig_admin_session_fingerprint_complete_after = 1
        AND @authmig_admin_session_fingerprint_before
            = @authmig_admin_session_fingerprint_after
    ) AS admin_sessions_unchanged,
    (
        @authmig_customer_session_fingerprint_complete_before = 1
        AND @authmig_customer_session_fingerprint_complete_after = 1
        AND @authmig_customer_session_fingerprint_before
            = @authmig_customer_session_fingerprint_after
        AND @authmig_customer_sessions_before
            = @authmig_customer_sessions_revoked
    ) AS only_expected_customer_sessions_revoked,
    (
        @authmig_customer_other_session_fingerprint_complete_before = 1
        AND @authmig_customer_other_session_fingerprint_complete_after = 1
        AND @authmig_customer_other_session_fingerprint_before
            = @authmig_customer_other_session_fingerprint_after
    ) AS other_customer_sessions_unchanged,
    (
        @authmig_cashier_before = 0
        AND @authmig_cashier_before + @authmig_customers_converted
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_users`
               WHERE role = 'cashier')
        AND @authmig_customers_converted
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_users`
               WHERE role = 'cashier' AND is_active = 0)
    ) AS cashier_role_postconditions_pass,
    (
        (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`)
            = @authmig_transactions_before
        AND (SELECT COUNT(*) FROM `db_kasir_auth_test`.`detail_transaksi`)
            = @authmig_transaction_details_before
        AND @authmig_transaction_user_fingerprint_complete_before = 1
        AND @authmig_transaction_user_fingerprint_complete_before_commit = 1
        AND @authmig_transaction_user_fingerprint_before
            = @authmig_transaction_user_fingerprint_before_commit
        AND (
            @authmig_transaction_user_column_added = 0
            OR (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`
                WHERE user_id IS NULL)
                = @authmig_transactions_before
        )
    ) AS transaction_history_unchanged_before_commit;

-- COMMIT only when converted count equals @authmig_customer_before, revoked
-- count equals @authmig_customer_sessions_before, admin account/session counts
-- equal their before values, customers_remaining is zero, and all converted
-- customer accounts are the exact fingerprinted rows and are inactive cashiers.
-- All *_pass/unchanged flags above must equal 1 and all fingerprint-complete
-- checks must be true. Otherwise issue ROLLBACK and stop.
-- COMMIT;
-- ROLLBACK;

-- ============================================================================
-- STAGE 4: NARROW ENUM TO THE FINAL ROLE SET
-- Run only after Stage 3 has been verified and committed. Ensure no customer
-- role remains. This DDL is a separate implicit commit. Execute separately;
-- this block is commented to prevent an accidental whole-file execution.
-- ============================================================================

-- SET @authmig_role_narrow = CONCAT(
--     'ALTER TABLE `db_kasir_auth_test`.`app_users` ',
--     'MODIFY COLUMN `role` ENUM(''admin'',''cashier'') ',
--     'CHARACTER SET `', @authmig_role_charset, '` ',
--     'COLLATE `', @authmig_role_collation, '` ',
--     'NOT NULL DEFAULT ''cashier'''
-- );
-- PREPARE authmig_role_narrow_stmt FROM @authmig_role_narrow;
-- EXECUTE authmig_role_narrow_stmt;
-- DEALLOCATE PREPARE authmig_role_narrow_stmt;
-- SET @authmig_role_narrow = NULL;

-- ============================================================================
-- STAGE 5: POST-MIGRATION VERIFICATION (READ-ONLY)
-- Keep writers stopped until all checks pass. Compare counts against the
-- same-session baselines and verify final metadata/FKs/indexes.
-- ============================================================================

SELECT DATABASE() AS active_database;

SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN (
      'app_users', 'app_sessions', 'transaksi', 'detail_transaksi'
  )
ORDER BY TABLE_NAME;

SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME = 'app_users'
  AND COLUMN_NAME = 'role';

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
       CHARACTER_SET_NAME, COLLATION_NAME, EXTRA, GENERATION_EXPRESSION
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND (
      (TABLE_NAME = 'app_users'
       AND COLUMN_NAME IN (
           'id', 'email', 'password_hash', 'role', 'is_active',
           'created_at', 'updated_at'
       ))
      OR (TABLE_NAME = 'app_sessions'
          AND COLUMN_NAME IN (
              'token_hash', 'user_id', 'csrf_token_hash', 'created_at',
              'expires_at', 'last_seen_at', 'revoked_at'
          ))
      OR (TABLE_NAME = 'transaksi'
          AND COLUMN_NAME IN (
              'id', 'user_id', 'tanggal', 'total', 'uang_diterima', 'kembalian'
          ))
      OR TABLE_NAME = 'detail_transaksi'
  )
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT role, is_active, COUNT(*) AS account_count
FROM `db_kasir_auth_test`.`app_users`
GROUP BY role, is_active
ORDER BY role, is_active;

SELECT
    @authmig_admin_before AS admin_accounts_before,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role = 'admin') AS admin_accounts_after,
    @authmig_customer_before AS customers_converted,
    @authmig_admin_sessions_before AS admin_sessions_before,
    (SELECT COUNT(*)
     FROM `db_kasir_auth_test`.`app_sessions` AS s
     JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
     WHERE u.role = 'admin') AS admin_sessions_after,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role = 'customer') AS customers_remaining,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`app_users`
     WHERE role NOT IN ('admin', 'cashier')) AS unsupported_roles;

SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME,
       SUB_PART, INDEX_TYPE, COLLATION, IS_VISIBLE, EXPRESSION
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN (
      'app_users', 'app_sessions', 'transaksi', 'detail_transaksi'
  )
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

SELECT kcu.TABLE_NAME, kcu.CONSTRAINT_NAME, kcu.COLUMN_NAME,
       kcu.ORDINAL_POSITION, kcu.REFERENCED_TABLE_SCHEMA,
       kcu.REFERENCED_TABLE_NAME, kcu.REFERENCED_COLUMN_NAME,
       (SELECT COUNT(*)
        FROM information_schema.KEY_COLUMN_USAGE AS fk_columns
        WHERE fk_columns.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
          AND fk_columns.TABLE_NAME = kcu.TABLE_NAME
          AND fk_columns.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME)
           AS foreign_key_column_count,
       rc.DELETE_RULE, rc.UPDATE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS kcu
JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
  ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
 AND rc.TABLE_NAME = kcu.TABLE_NAME
 AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
  AND kcu.TABLE_NAME IN (
      'app_sessions', 'transaksi', 'detail_transaksi'
  )
  AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME;

SELECT COUNT(*) AS orphan_transaction_user_ids_after
FROM `db_kasir_auth_test`.`transaksi` AS t
LEFT JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = t.user_id
WHERE t.user_id IS NOT NULL AND u.id IS NULL;

SELECT COUNT(*) AS orphan_session_user_ids_after
FROM `db_kasir_auth_test`.`app_sessions` AS s
LEFT JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
WHERE u.id IS NULL;

SET @authmig_customer_rows_final = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'cashier' AND is_active = 0
);
SET @authmig_admin_rows_final = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            id, email, password_hash, role, is_active,
            DATE_FORMAT(created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(updated_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin'
);
SET @authmig_admin_session_rows_final = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'admin'
);
SET @authmig_customer_session_rows_final = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'cashier'
      AND u.is_active = 0
      AND s.revoked_at = @authmig_cutoff
      AND s.expires_at > @authmig_cutoff
);
SET @authmig_customer_other_session_rows_final = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(
            HEX(s.token_hash), s.user_id, HEX(s.csrf_token_hash),
            DATE_FORMAT(s.created_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.expires_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.last_seen_at, '%Y-%m-%d %H:%i:%s.%f'),
            DATE_FORMAT(s.revoked_at, '%Y-%m-%d %H:%i:%s.%f')
        ) AS CHAR), 256)
        ORDER BY HEX(s.token_hash) SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
    WHERE u.role = 'cashier'
      AND u.is_active = 0
      AND NOT (
          s.revoked_at = @authmig_cutoff
          AND s.expires_at > @authmig_cutoff
      )
);

SET @authmig_transaction_user_rows_after = (
    SELECT GROUP_CONCAT(
        SHA2(CAST(JSON_ARRAY(id, user_id) AS CHAR), 256)
        ORDER BY id SEPARATOR ''
    )
    FROM `db_kasir_auth_test`.`transaksi`
);
SET @authmig_transaction_user_fingerprint_after =
    SHA2(COALESCE(@authmig_transaction_user_rows_after, ''), 256);
SET @authmig_transaction_user_fingerprint_complete_after =
    IF(
        @authmig_transactions_before = 0,
        @authmig_transaction_user_rows_after IS NULL,
        OCTET_LENGTH(@authmig_transaction_user_rows_after)
            = @authmig_transactions_before * 64
    );

SELECT
    @authmig_transactions_before AS transaction_rows_before,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`)
       AS transaction_rows_after,
    @authmig_transaction_details_before AS transaction_detail_rows_before,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`detail_transaksi`)
       AS transaction_detail_rows_after,
    @authmig_null_transaction_users_before AS null_transaction_users_before,
    (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`
     WHERE user_id IS NULL) AS null_transaction_users_after,
    (
        @authmig_customer_fingerprint_complete_before = 1
        AND @authmig_customer_before * 64
            = COALESCE(OCTET_LENGTH(@authmig_customer_rows_final), 0)
        AND @authmig_customer_fingerprint_before
            = SHA2(COALESCE(@authmig_customer_rows_final, ''), 256)
        AND @authmig_customer_before
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_users`
               WHERE role = 'cashier' AND is_active = 0)
    ) AS exact_customer_accounts_preserved,
    (
        @authmig_admin_fingerprint_complete_before = 1
        AND @authmig_admin_before * 64
            = COALESCE(OCTET_LENGTH(@authmig_admin_rows_final), 0)
        AND @authmig_admin_fingerprint_before
            = SHA2(COALESCE(@authmig_admin_rows_final, ''), 256)
    ) AS admin_accounts_and_hashes_unchanged,
    (
        @authmig_admin_session_fingerprint_complete_before = 1
        AND @authmig_admin_sessions_before * 64
            = COALESCE(OCTET_LENGTH(@authmig_admin_session_rows_final), 0)
        AND @authmig_admin_sessions_before
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_sessions` AS s
               JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
               WHERE u.role = 'admin')
        AND @authmig_admin_session_fingerprint_before
            = SHA2(COALESCE(@authmig_admin_session_rows_final, ''), 256)
    ) AS admin_sessions_unchanged,
    (
        @authmig_customer_sessions_before * 64
            = COALESCE(OCTET_LENGTH(@authmig_customer_session_rows_final), 0)
        AND @authmig_customer_sessions_before
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_sessions` AS s
               JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
               WHERE u.role = 'cashier'
                 AND u.is_active = 0
                 AND s.revoked_at = @authmig_cutoff
                 AND s.expires_at > @authmig_cutoff)
        AND @authmig_customer_session_fingerprint_before
            = SHA2(COALESCE(@authmig_customer_session_rows_final, ''), 256)
    ) AS exactly_expected_customer_sessions_revoked,
    (
        @authmig_customer_other_sessions_before * 64
            = COALESCE(
                OCTET_LENGTH(@authmig_customer_other_session_rows_final), 0
            )
        AND @authmig_customer_other_sessions_before
            = (SELECT COUNT(*)
               FROM `db_kasir_auth_test`.`app_sessions` AS s
               JOIN `db_kasir_auth_test`.`app_users` AS u ON u.id = s.user_id
               WHERE u.role = 'cashier'
                 AND u.is_active = 0
                 AND NOT (
                     s.revoked_at = @authmig_cutoff
                     AND s.expires_at > @authmig_cutoff
                 ))
        AND @authmig_customer_other_session_fingerprint_before
            = SHA2(
                COALESCE(@authmig_customer_other_session_rows_final, ''), 256
            )
    ) AS other_customer_sessions_unchanged,
    (
        @authmig_transaction_user_fingerprint_complete_before = 1
        AND @authmig_transaction_user_fingerprint_complete_after = 1
        AND @authmig_transaction_user_fingerprint_before
            = @authmig_transaction_user_fingerprint_after
    ) AS transaction_user_ids_unchanged,
    (
        @authmig_transaction_user_column_added = 0
        OR (
            (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`
             WHERE user_id IS NULL)
            = (SELECT COUNT(*) FROM `db_kasir_auth_test`.`transaksi`)
        )
    ) AS new_column_left_old_transactions_null,
    @authmig_cutoff AS migration_cutoff_utc;

-- Transaction and detail row counts must match the independent pre-migration
-- baseline. Existing transaction.user_id values must also match that baseline;
-- this migration never updates transaksi or detail_transaksi rows. If the
-- column was newly added, old transactions must have NULL user_id.
-- Confirm zero transaction/session orphan IDs and exact FK rules above before
-- restarting any application writer.
