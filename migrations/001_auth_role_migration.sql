-- SUPERSEDED DRAFT ONLY: use 002_admin_cashier_final.sql instead.
-- Do not create or call this draft procedure.
-- Do not run until the full draft and preflight output have been reviewed.
-- Requires a MySQL client that supports DELIMITER and CALL.
-- The invoker needs CREATE ROUTINE and EXECUTE. Manual DROP PROCEDURE cleanup
-- needs the server's routine-drop privilege (ALTER ROUTINE on MySQL); this
-- file grants none.
-- CREATE TEMPORARY TABLES is also needed for session-local metadata snapshots.
-- Because the routine is SQL SECURITY INVOKER, the caller also needs the
-- direct table-level SELECT/UPDATE grants and ALTER on app_users that the
-- routine verifies before DDL, plus schema-level CREATE TEMPORARY TABLES.
-- The invoker must be kasir_auth_test@localhost and hold direct table-level
-- TRIGGER privileges on every affected table; the routine checks these grants
-- before treating an empty INFORMATION_SCHEMA.TRIGGERS result as no triggers.
-- MANUAL TWO-STAGE EXECUTION ONLY:
-- 1. Confirm this helper name is unused, then execute only through CREATE.
-- 2. Confirm CREATE succeeded and inspect SHOW CREATE PROCEDURE before manually
--    calling it. This file intentionally contains no automatic CALL or DROP.
-- Routine-definition visibility depends on ownership/privileges. If SHOW CREATE
-- cannot be reviewed, do not call the helper; have a suitably privileged DBA
-- inspect it first. Run only one reviewed CALL at a time.
-- No account is created/deleted; no direct transaction-table DML is issued.
-- Before CALL, stop all applications, APIs, workers, scheduled jobs, and any
-- other process that can write to the database. Keep them stopped throughout
-- the migration and all post-migration verification. Restart them only after
-- every check succeeds. SQL cannot enforce this maintenance window.
-- Use a fresh, dedicated connection with no active transaction, temporary
-- snapshot tables, prepared statements, or conflicting session variables.
-- SELECT ... FOR UPDATE is not a substitute for a maintenance window.
-- Never use this draft against db_kasir or db_kasir_test.

-- If this name already exists, CREATE PROCEDURE must fail and execution must
-- stop here. Do not continue to a CALL and do not drop the existing routine.

DELIMITER $$

CREATE PROCEDURE db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e(
    IN p_caller_database VARCHAR(64),
    IN p_execution_guard VARCHAR(40)
)
SQL SECURITY INVOKER
MODIFIES SQL DATA
BEGIN
    DECLARE v_missing_tables INT DEFAULT 0;
    DECLARE v_missing_columns INT DEFAULT 0;
    DECLARE v_missing_index_metadata INT DEFAULT 0;
    DECLARE v_existing_triggers INT DEFAULT 0;
    DECLARE v_trigger_privilege_tables INT DEFAULT 0;
    DECLARE v_missing_table_privileges INT DEFAULT 0;
    DECLARE v_has_temporary_tables_privilege INT DEFAULT 0;
    DECLARE v_on_update_columns INT DEFAULT 0;
    DECLARE v_generated_columns INT DEFAULT 0;
    DECLARE v_invalid_roles INT DEFAULT 0;
    DECLARE v_existing_cashiers BIGINT DEFAULT 0;
    DECLARE v_required_indexes INT DEFAULT 0;
    DECLARE v_required_foreign_keys INT DEFAULT 0;
    DECLARE v_invalid_session_columns INT DEFAULT 0;
    DECLARE v_index_differences BIGINT DEFAULT 0;
    DECLARE v_foreign_key_differences BIGINT DEFAULT 0;
    DECLARE v_index_rows_missing BIGINT DEFAULT 0;
    DECLARE v_index_rows_added BIGINT DEFAULT 0;
    DECLARE v_foreign_key_rows_missing BIGINT DEFAULT 0;
    DECLARE v_foreign_key_rows_added BIGINT DEFAULT 0;
    DECLARE v_users_id_primary INT DEFAULT 0;
    DECLARE v_nontransactional_tables INT DEFAULT 0;
    DECLARE v_customer_before BIGINT DEFAULT 0;
    DECLARE v_customer_after BIGINT DEFAULT 0;
    DECLARE v_customers_converted BIGINT DEFAULT 0;
    DECLARE v_admin_before BIGINT DEFAULT 0;
    DECLARE v_admin_after BIGINT DEFAULT 0;
    DECLARE v_active_sessions_before BIGINT DEFAULT 0;
    DECLARE v_sessions_revoked BIGINT DEFAULT 0;
    DECLARE v_inactive_cashier_after BIGINT DEFAULT 0;
    DECLARE v_tx_rows_before BIGINT DEFAULT 0;
    DECLARE v_detail_rows_before BIGINT DEFAULT 0;
    DECLARE v_null_user_rows_before BIGINT DEFAULT 0;
    DECLARE v_tx_rows_after BIGINT DEFAULT 0;
    DECLARE v_detail_rows_after BIGINT DEFAULT 0;
    DECLARE v_null_user_rows_after BIGINT DEFAULT 0;
    DECLARE v_role_data_type VARCHAR(32);
    DECLARE v_role_column_type VARCHAR(2048);
    DECLARE v_active_data_type VARCHAR(32);
    DECLARE v_active_column_type VARCHAR(64);
    DECLARE v_active_nullable VARCHAR(3);
    DECLARE v_active_default VARCHAR(64);
    DECLARE v_users_id_column_type VARCHAR(64);
    DECLARE v_users_id_nullable VARCHAR(3);
    DECLARE v_users_id_extra VARCHAR(128);
    DECLARE v_session_user_column_type VARCHAR(64);
    DECLARE v_session_user_nullable VARCHAR(3);
    DECLARE v_transaction_user_column_type VARCHAR(64);
    DECLARE v_transaction_user_nullable VARCHAR(3);
    DECLARE v_invalid_active_values BIGINT DEFAULT 0;
    DECLARE v_role_nullable VARCHAR(3);
    DECLARE v_role_default VARCHAR(128);
    DECLARE v_role_charset VARCHAR(64);
    DECLARE v_role_collation VARCHAR(64);
    DECLARE v_role_comment VARCHAR(1024);
    DECLARE v_role_extra VARCHAR(128);
    DECLARE v_role_generation_expression VARCHAR(1024);
    DECLARE v_role_column_format VARCHAR(16);
    DECLARE v_role_storage VARCHAR(16);
    DECLARE v_role_charset_after VARCHAR(64);
    DECLARE v_role_collation_after VARCHAR(64);
    DECLARE v_role_comment_after VARCHAR(1024);
    DECLARE v_role_extra_after VARCHAR(128);
    DECLARE v_role_generation_after VARCHAR(1024);
    DECLARE v_role_column_format_after VARCHAR(16);
    DECLARE v_role_storage_after VARCHAR(16);
    DECLARE v_migration_time DATETIME(6);
    DECLARE v_transaction_started BOOLEAN DEFAULT FALSE;

    -- This handler can roll back only the active account/session transaction;
    -- it cannot undo either ALTER TABLE implicit commit.
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        IF v_transaction_started THEN
            ROLLBACK;
        END IF;
        RESIGNAL;
    END;

    -- Require an explicit active database as well as the expected argument.
    -- The procedure itself is schema-qualified so a wrong active database
    -- cannot redirect its DDL/DML.
    IF p_caller_database IS NULL
       OR p_caller_database <> 'db_kasir_auth_test'
       OR DATABASE() IS NULL
       OR DATABASE() <> 'db_kasir_auth_test' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: active database must be db_kasir_auth_test';
    END IF;

    IF p_execution_guard IS NULL
       OR p_execution_guard <> 'a7c91e-role-migration-20261213' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: invalid execution guard';
    END IF;

    IF @@session.in_transaction <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: use a connection with no active transaction';
    END IF;

    IF BINARY CURRENT_USER() <> BINARY 'kasir_auth_test@localhost' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: invoker must be kasir_auth_test@localhost';
    END IF;

    -- Require the expected tables and every column used by the migration or
    -- historical-data checks before any ALTER or UPDATE can run.
    SELECT COUNT(DISTINCT TABLE_NAME)
      INTO v_missing_tables
    FROM information_schema.TABLES
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_TYPE = 'BASE TABLE'
      AND TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      );

    IF v_missing_tables <> 5 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: one or more required tables are missing';
    END IF;

    -- The index comparison below relies on these MySQL 8.0 metadata fields.
    -- Fail clearly before any schema or data changes if the server does not
    -- expose them.
    SELECT COUNT(*)
      INTO v_missing_index_metadata
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'information_schema'
      AND TABLE_NAME = 'STATISTICS'
      AND COLUMN_NAME IN ('IS_VISIBLE', 'EXPRESSION');

    IF v_missing_index_metadata <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: required index metadata IS_VISIBLE/EXPRESSION is unavailable';
    END IF;

    -- Require positive evidence that this exact invoker can see trigger
    -- metadata for each affected table. A filtered empty result is not proof
    -- that no triggers exist.
    SELECT COUNT(DISTINCT TABLE_NAME)
      INTO v_trigger_privilege_tables
    FROM information_schema.TABLE_PRIVILEGES
    WHERE GRANTEE = '''kasir_auth_test''@''localhost'''
      AND TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'transaksi',
          'detail_transaksi'
      )
      AND PRIVILEGE_TYPE = 'TRIGGER';

    IF v_trigger_privilege_tables <> 4 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: direct TRIGGER privilege is required on all affected tables';
    END IF;

    SELECT COUNT(*)
      INTO v_missing_table_privileges
    FROM (
        SELECT 'app_users' AS TABLE_NAME, 'SELECT' AS PRIVILEGE_TYPE
        UNION ALL SELECT 'app_users', 'UPDATE'
        UNION ALL SELECT 'app_users', 'ALTER'
        UNION ALL SELECT 'app_sessions', 'SELECT'
        UNION ALL SELECT 'app_sessions', 'UPDATE'
        UNION ALL SELECT 'transaksi', 'SELECT'
        UNION ALL SELECT 'detail_transaksi', 'SELECT'
        UNION ALL SELECT 'produk', 'SELECT'
    ) AS required_privileges
    WHERE NOT EXISTS (
        SELECT 1
        FROM information_schema.TABLE_PRIVILEGES AS actual_privileges
        WHERE actual_privileges.GRANTEE =
                  '''kasir_auth_test''@''localhost'''
          AND actual_privileges.TABLE_SCHEMA = 'db_kasir_auth_test'
          AND actual_privileges.TABLE_NAME = required_privileges.TABLE_NAME
          AND actual_privileges.PRIVILEGE_TYPE =
                  required_privileges.PRIVILEGE_TYPE
    );

    IF v_missing_table_privileges <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: required direct SELECT/UPDATE/ALTER table privileges are missing';
    END IF;

    SELECT COUNT(*)
      INTO v_has_temporary_tables_privilege
    FROM information_schema.SCHEMA_PRIVILEGES
    WHERE GRANTEE = '''kasir_auth_test''@''localhost'''
      AND TABLE_SCHEMA = 'db_kasir_auth_test'
      AND PRIVILEGE_TYPE = 'CREATE TEMPORARY TABLES';

    IF v_has_temporary_tables_privilege <> 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: CREATE TEMPORARY TABLES is required on db_kasir_auth_test';
    END IF;

    -- DML on app_users/app_sessions can invoke triggers that modify account,
    -- session, or transaction data outside this procedure's direct statements.
    -- Do not infer trigger safety from an export or permit unreviewed triggers.
    SELECT COUNT(*)
      INTO v_existing_triggers
    FROM information_schema.TRIGGERS
    WHERE TRIGGER_SCHEMA = 'db_kasir_auth_test'
      AND EVENT_OBJECT_TABLE IN (
          'app_users',
          'app_sessions',
          'transaksi',
          'detail_transaksi'
      );

    IF v_existing_triggers <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: inspect and resolve triggers on affected tables before migration';
    END IF;

    SELECT COUNT(*)
      INTO v_missing_columns
    FROM (
        SELECT 'app_users' AS table_name, 'id' AS column_name
        UNION ALL SELECT 'app_users', 'role'
        UNION ALL SELECT 'app_users', 'is_active'
        UNION ALL SELECT 'app_sessions', 'user_id'
        UNION ALL SELECT 'app_sessions', 'revoked_at'
        UNION ALL SELECT 'app_sessions', 'expires_at'
        UNION ALL SELECT 'app_sessions', 'created_at'
        UNION ALL SELECT 'app_sessions', 'last_seen_at'
        UNION ALL SELECT 'transaksi', 'user_id'
    ) AS required_columns
    LEFT JOIN information_schema.COLUMNS AS actual_columns
      ON actual_columns.TABLE_SCHEMA = 'db_kasir_auth_test'
     AND actual_columns.TABLE_NAME = required_columns.table_name
     AND actual_columns.COLUMN_NAME = required_columns.column_name
    WHERE actual_columns.COLUMN_NAME IS NULL;

    IF v_missing_columns <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: one or more required columns are missing';
    END IF;

    -- Updating account/session rows may also modify ON UPDATE columns that are
    -- not explicitly named in the statements. Stop for review rather than
    -- silently accepting such side effects.
    SELECT COUNT(*)
      INTO v_on_update_columns
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN ('app_users', 'app_sessions')
      AND LOCATE('on update', LOWER(COALESCE(EXTRA, ''))) > 0;

    IF v_on_update_columns <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: review ON UPDATE columns on app_users/app_sessions before proceeding';
    END IF;

    -- Generated columns can change as a consequence of role/status updates.
    -- Fail closed instead of allowing an unreviewed derived-value change.
    SELECT COUNT(*)
      INTO v_generated_columns
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN ('app_users', 'app_sessions')
      AND COALESCE(GENERATION_EXPRESSION, '') <> '';

    IF v_generated_columns <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: generated columns on app_users/app_sessions require review';
    END IF;

    SELECT COLUMN_TYPE, IS_NULLABLE, COALESCE(EXTRA, '')
      INTO v_users_id_column_type, v_users_id_nullable, v_users_id_extra
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_users'
      AND COLUMN_NAME = 'id';

    IF LOWER(v_users_id_column_type) <> 'int'
       OR v_users_id_nullable <> 'NO'
       OR LOCATE('auto_increment', LOWER(v_users_id_extra)) = 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users.id must be signed INT NOT NULL AUTO_INCREMENT';
    END IF;

    SELECT COLUMN_TYPE, IS_NULLABLE
      INTO v_session_user_column_type, v_session_user_nullable
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_sessions'
      AND COLUMN_NAME = 'user_id';

    IF LOWER(v_session_user_column_type) <> 'int'
       OR v_session_user_nullable <> 'NO' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_sessions.user_id must be signed INT NOT NULL';
    END IF;

    SELECT COLUMN_TYPE, IS_NULLABLE
      INTO v_transaction_user_column_type, v_transaction_user_nullable
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'transaksi'
      AND COLUMN_NAME = 'user_id';

    IF LOWER(v_transaction_user_column_type) <> 'int'
       OR v_transaction_user_nullable <> 'YES' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: transaksi.user_id must be signed INT NULL';
    END IF;

    -- Account/session updates must be transactional.
    SELECT COUNT(*)
      INTO v_nontransactional_tables
    FROM information_schema.TABLES
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN ('app_users', 'app_sessions')
      AND ENGINE = 'InnoDB';

    IF v_nontransactional_tables <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users and app_sessions must use InnoDB';
    END IF;

    -- MySQL BOOLEAN is represented as TINYINT; require NOT NULL and validate
    -- the allowed 0/1 values rather than relying on display width.
    SELECT DATA_TYPE, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
      INTO v_active_data_type, v_active_column_type, v_active_nullable, v_active_default
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_users'
      AND COLUMN_NAME = 'is_active';

    SELECT
        v_active_data_type AS is_active_data_type,
        v_active_column_type AS is_active_column_type,
        v_active_nullable AS is_active_nullable,
        v_active_default AS is_active_default;

    IF v_active_data_type <> 'tinyint'
       OR LOWER(v_active_column_type) <> 'tinyint(1)'
       OR v_active_nullable <> 'NO'
       OR v_active_default IS NULL
       OR v_active_default <> '1' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users.is_active must be TINYINT(1) NOT NULL DEFAULT 1';
    END IF;

    SELECT COUNT(*)
      INTO v_invalid_active_values
    FROM `db_kasir_auth_test`.`app_users`
    WHERE is_active IS NULL
       OR is_active NOT IN (0, 1);

    IF v_invalid_active_values <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users.is_active contains NULL or values other than 0/1';
    END IF;

    -- Read and validate role-column metadata before constructing either MODIFY.
    -- Charset, collation, comment, visibility, format, and storage are preserved.
    SELECT
        DATA_TYPE,
        COLUMN_TYPE,
        IS_NULLABLE,
        COLUMN_DEFAULT,
        CHARACTER_SET_NAME,
        COLLATION_NAME,
        COALESCE(COLUMN_COMMENT, ''),
        COALESCE(EXTRA, ''),
        COALESCE(GENERATION_EXPRESSION, ''),
        COALESCE(`COLUMN_FORMAT`, 'DEFAULT'),
        COALESCE(`STORAGE`, 'DEFAULT')
      INTO
        v_role_data_type,
        v_role_column_type,
        v_role_nullable,
        v_role_default,
        v_role_charset,
        v_role_collation,
        v_role_comment,
        v_role_extra,
        v_role_generation_expression,
        v_role_column_format,
        v_role_storage
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_users'
      AND COLUMN_NAME = 'role';

    SELECT
        v_role_data_type AS role_data_type,
        v_role_column_type AS role_column_type,
        v_role_nullable AS role_is_nullable,
        v_role_default AS role_default,
        v_role_charset AS role_character_set,
        v_role_collation AS role_collation,
        v_role_comment AS role_comment,
        v_role_extra AS role_extra,
        v_role_generation_expression AS role_generation_expression,
        v_role_column_format AS role_column_format,
        v_role_storage AS role_storage;

    IF v_role_data_type <> 'enum'
       OR LOWER(v_role_column_type) <> 'enum(''admin'',''customer'')'
       OR v_role_nullable <> 'NO'
       OR v_role_default IS NULL
       OR v_role_default <> 'customer'
       OR v_role_charset IS NULL
       OR v_role_collation IS NULL
       OR v_role_extra NOT IN ('', 'INVISIBLE')
       OR v_role_generation_expression <> ''
       OR v_role_column_format NOT IN ('DEFAULT', 'FIXED', 'DYNAMIC')
       OR v_role_storage NOT IN ('DEFAULT', 'DISK', 'MEMORY') THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users.role does not match the reviewed ENUM definition';
    END IF;

    SELECT COUNT(*)
      INTO v_invalid_roles
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role IS NULL
       OR role NOT IN ('admin', 'customer');

    IF v_invalid_roles <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: initial role data contains NULL or an unapproved role';
    END IF;

    SELECT COUNT(*)
      INTO v_existing_cashiers
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'cashier';

    IF v_existing_cashiers <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: initial data already contains cashier accounts';
    END IF;

    -- Require one exact, full-length, visible, ascending, non-unique BTREE
    -- index on user_id for each table. Index names are intentionally not assumed.
    -- COUNT(*) = 1 per index prevents a composite index from satisfying this.
    SELECT COUNT(*)
      INTO v_required_indexes
    FROM (
        SELECT candidate.TABLE_NAME
        FROM (
            SELECT s.TABLE_NAME, s.INDEX_NAME
            FROM information_schema.STATISTICS AS s
            WHERE s.TABLE_SCHEMA = 'db_kasir_auth_test'
              AND s.TABLE_NAME IN ('app_sessions', 'transaksi')
            GROUP BY s.TABLE_NAME, s.INDEX_NAME
            HAVING COUNT(*) = 1
               AND MAX(s.SEQ_IN_INDEX) = 1
               AND MAX(s.COLUMN_NAME) = 'user_id'
               AND MAX(s.NON_UNIQUE) = 1
               AND MAX(s.SUB_PART) IS NULL
               AND MAX(s.INDEX_TYPE) = 'BTREE'
               AND MAX(s.COLLATION) = 'A'
               AND MAX(s.IS_VISIBLE) = 'YES'
               AND MAX(s.EXPRESSION) IS NULL
        ) AS candidate
        GROUP BY candidate.TABLE_NAME
        HAVING COUNT(*) = 1
    ) AS valid_tables;

    IF v_required_indexes <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: expected one exact single-column user_id index per table';
    END IF;

    SELECT COUNT(*)
      INTO v_users_id_primary
    FROM (
        SELECT INDEX_NAME
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
          AND TABLE_NAME = 'app_users'
          AND INDEX_NAME = 'PRIMARY'
        GROUP BY INDEX_NAME
        HAVING COUNT(*) = 1
           AND MAX(SEQ_IN_INDEX) = 1
           AND MAX(COLUMN_NAME) = 'id'
    ) AS valid_primary_keys;

    IF v_users_id_primary <> 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_users must have exactly the single-column PRIMARY KEY (id)';
    END IF;

    -- The supplied schema omits ON UPDATE clauses; MySQL reports their rule as
    -- RESTRICT. If the reviewed DDL specifies a different rule, stop and update
    -- this expectation from that DDL before any execution.
    SELECT COUNT(*)
      INTO v_required_foreign_keys
    FROM (
        SELECT 'app_sessions' AS TABLE_NAME,
               'CASCADE' AS DELETE_RULE,
               'RESTRICT' AS UPDATE_RULE
        UNION ALL
        SELECT 'transaksi', 'RESTRICT', 'RESTRICT'
    ) AS expected_fk
    WHERE (
        SELECT COUNT(DISTINCT kcu.CONSTRAINT_NAME)
        FROM information_schema.KEY_COLUMN_USAGE AS kcu
        WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND kcu.TABLE_NAME = expected_fk.TABLE_NAME
          AND kcu.COLUMN_NAME = 'user_id'
    ) = 1
      AND (
        SELECT COUNT(*)
        FROM information_schema.KEY_COLUMN_USAGE AS kcu
        JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
          ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
         AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
         AND rc.TABLE_NAME = kcu.TABLE_NAME
        WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND kcu.TABLE_NAME = expected_fk.TABLE_NAME
          AND kcu.COLUMN_NAME = 'user_id'
          AND kcu.ORDINAL_POSITION = 1
          AND kcu.REFERENCED_TABLE_SCHEMA = 'db_kasir_auth_test'
          AND kcu.REFERENCED_TABLE_NAME = 'app_users'
          AND kcu.REFERENCED_COLUMN_NAME = 'id'
          AND rc.DELETE_RULE = expected_fk.DELETE_RULE
          AND rc.UPDATE_RULE = expected_fk.UPDATE_RULE
          AND (
              SELECT COUNT(*)
              FROM information_schema.KEY_COLUMN_USAGE AS all_fk_columns
              WHERE all_fk_columns.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
                AND all_fk_columns.TABLE_NAME = kcu.TABLE_NAME
                AND all_fk_columns.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
          ) = 1
      ) = 1;

    IF v_required_foreign_keys <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: expected single-column user foreign keys or referential rules differ';
    END IF;

    -- Check the exact reviewed temporal column definitions, including fractional
    -- precision and nullability, before snapshot creation or any ALTER.
    SELECT COUNT(*)
      INTO v_invalid_session_columns
    FROM (
        SELECT 'expires_at' AS COLUMN_NAME, 'datetime(6)' AS COLUMN_TYPE, 'NO' AS IS_NULLABLE
        UNION ALL
        SELECT 'revoked_at', 'datetime(6)', 'YES'
        UNION ALL
        SELECT 'created_at', 'datetime(6)', 'NO'
        UNION ALL
        SELECT 'last_seen_at', 'datetime(6)', 'NO'
    ) AS expected_columns
    LEFT JOIN information_schema.COLUMNS AS actual_columns
      ON actual_columns.TABLE_SCHEMA = 'db_kasir_auth_test'
     AND actual_columns.TABLE_NAME = 'app_sessions'
     AND actual_columns.COLUMN_NAME = expected_columns.COLUMN_NAME
    WHERE actual_columns.COLUMN_NAME IS NULL
       OR LOWER(actual_columns.COLUMN_TYPE) <> expected_columns.COLUMN_TYPE
       OR actual_columns.IS_NULLABLE <> expected_columns.IS_NULLABLE;

    IF v_invalid_session_columns <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: app_sessions timestamp column definitions do not match the reviewed DDL';
    END IF;

    -- Session-local snapshots preserve selected index/FK definition metadata
    -- across ALTER. They do not create or change application indexes/constraints.
    CREATE TEMPORARY TABLE db_kasir_auth_test._auth_role_idx_before_a7c91e
    ENGINE=InnoDB
    AS
    SELECT
        TABLE_NAME,
        INDEX_NAME,
        NON_UNIQUE,
        SEQ_IN_INDEX,
        COLUMN_NAME,
        SUB_PART,
        INDEX_TYPE,
        COLLATION,
        IS_VISIBLE,
        EXPRESSION,
        INDEX_COMMENT
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      );

    CREATE TEMPORARY TABLE db_kasir_auth_test._auth_role_fk_before_a7c91e
    ENGINE=InnoDB
    AS
    SELECT
        kcu.TABLE_NAME,
        kcu.CONSTRAINT_NAME,
        kcu.COLUMN_NAME,
        kcu.ORDINAL_POSITION,
        kcu.REFERENCED_TABLE_SCHEMA,
        kcu.REFERENCED_TABLE_NAME,
        kcu.REFERENCED_COLUMN_NAME,
        rc.DELETE_RULE,
        rc.UPDATE_RULE
    FROM information_schema.KEY_COLUMN_USAGE AS kcu
    JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
      ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
     AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
     AND rc.TABLE_NAME = kcu.TABLE_NAME
    WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
      AND kcu.TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
      AND kcu.REFERENCED_TABLE_NAME IS NOT NULL;

    -- Record existing FK and index definitions for pre/post comparison.
    SELECT
        kcu.TABLE_NAME,
        kcu.CONSTRAINT_NAME,
        kcu.COLUMN_NAME,
        kcu.ORDINAL_POSITION,
        kcu.REFERENCED_TABLE_SCHEMA,
        kcu.REFERENCED_TABLE_NAME,
        kcu.REFERENCED_COLUMN_NAME,
        rc.DELETE_RULE,
        rc.UPDATE_RULE
    FROM information_schema.KEY_COLUMN_USAGE AS kcu
    JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
      ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
     AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
     AND rc.TABLE_NAME = kcu.TABLE_NAME
    WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
      AND kcu.TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
      AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
    ORDER BY kcu.TABLE_NAME, kcu.COLUMN_NAME;

    SELECT
        TABLE_NAME,
        INDEX_NAME,
        NON_UNIQUE,
        SEQ_IN_INDEX,
        COLUMN_NAME,
        SUB_PART,
        INDEX_TYPE,
        COLLATION,
        IS_VISIBLE,
        EXPRESSION,
        INDEX_COMMENT
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
    ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

    -- Preserve row counts and NULL-user count for a limited post-migration
    -- check. These counts do not prove that every historical row is identical.
    SELECT COUNT(*) INTO v_tx_rows_before
    FROM `db_kasir_auth_test`.`transaksi`;
    SELECT COUNT(*) INTO v_detail_rows_before
    FROM `db_kasir_auth_test`.`detail_transaksi`;
    SELECT COUNT(*) INTO v_null_user_rows_before
    FROM `db_kasir_auth_test`.`transaksi`
    WHERE user_id IS NULL;

    -- ALTER TABLE implicitly commits. If this first ALTER succeeds but execution
    -- fails before the account/session transaction begins, the ENUM remains
    -- expanded with DEFAULT cashier and no account/session DML has occurred.
    -- If that transaction begins but fails before COMMIT, its handler rolls back
    -- both account/session updates, but the expanded ENUM remains committed.
    -- Do not retry this whole procedure: inspect schema/data and choose a
    -- reviewed manual recovery or continuation. No automatic rollback or
    -- compensating ALTER is safe here.
    SET @auth_role_migration_ddl_a7c91e = CONCAT(
        'ALTER TABLE `db_kasir_auth_test`.`app_users` ',
        'MODIFY COLUMN `role` ENUM(''admin'',''customer'',''cashier'')',
        ' CHARACTER SET `', v_role_charset, '`',
        ' COLLATE `', v_role_collation, '`',
        ' NOT NULL DEFAULT ''cashier''',
        IF(v_role_extra = 'INVISIBLE', ' INVISIBLE', ''),
        ' COMMENT ', QUOTE(v_role_comment),
        IF(v_role_column_format = 'DEFAULT', '',
           CONCAT(' COLUMN_FORMAT ', v_role_column_format)),
        IF(v_role_storage = 'DEFAULT', '',
           CONCAT(' STORAGE ', v_role_storage))
    );
    PREPARE auth_role_migration_stmt_a7c91e
        FROM @auth_role_migration_ddl_a7c91e;
    EXECUTE auth_role_migration_stmt_a7c91e;
    DEALLOCATE PREPARE auth_role_migration_stmt_a7c91e;
    SET @auth_role_migration_ddl_a7c91e = NULL;

    -- Verify the expanded column before touching account/session rows.
    SELECT
        COLUMN_TYPE,
        COLUMN_DEFAULT,
        IS_NULLABLE,
        CHARACTER_SET_NAME,
        COLLATION_NAME,
        COALESCE(COLUMN_COMMENT, ''),
        COALESCE(EXTRA, ''),
        COALESCE(GENERATION_EXPRESSION, ''),
        COALESCE(`COLUMN_FORMAT`, 'DEFAULT'),
        COALESCE(`STORAGE`, 'DEFAULT')
      INTO
        v_role_column_type,
        v_role_default,
        v_role_nullable,
        v_role_charset_after,
        v_role_collation_after,
        v_role_comment_after,
        v_role_extra_after,
        v_role_generation_after,
        v_role_column_format_after,
        v_role_storage_after
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_users'
      AND COLUMN_NAME = 'role';

    IF LOWER(v_role_column_type) <>
           'enum(''admin'',''customer'',''cashier'')'
       OR v_role_default IS NULL
       OR v_role_default <> 'cashier'
       OR v_role_nullable <> 'NO'
       OR v_role_charset_after <> v_role_charset
       OR v_role_collation_after <> v_role_collation
       OR v_role_comment_after <> v_role_comment
       OR v_role_extra_after <> v_role_extra
       OR v_role_generation_after <> ''
       OR v_role_column_format_after <> v_role_column_format
       OR v_role_storage_after <> v_role_storage THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: expanded role definition did not preserve expected attributes';
    END IF;

    -- FOR UPDATE requests locking for records encountered by the execution plan;
    -- actual records/ranges locked depend on the plan and available indexes.
    -- This migration does not rely on those locks as a complete write freeze.
    -- All applications, APIs, workers, scheduled jobs, and other database
    -- writers must remain stopped from before CALL through every verification.
    -- Restart them only after all checks succeed; SQL cannot enforce this.
    -- The selected values are internal IDs.
    SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
    START TRANSACTION;
    SET v_transaction_started = TRUE;

    -- If account/session work fails before COMMIT, the handler rolls back those
    -- DML changes. The first ENUM expansion remains committed regardless.
    SELECT id
    FROM `db_kasir_auth_test`.`app_users`
    ORDER BY id
    FOR UPDATE;

    SET v_migration_time = CURRENT_TIMESTAMP(6);

    SELECT s.user_id
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u
      ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND s.revoked_at IS NULL
      AND s.expires_at > v_migration_time
    ORDER BY s.user_id
    FOR UPDATE;

    -- Recheck values after acquiring the locks, since they may have changed
    -- after preflight and before the transactional phase.
    SELECT COUNT(*) INTO v_invalid_active_values
    FROM `db_kasir_auth_test`.`app_users`
    WHERE is_active IS NULL
       OR is_active NOT IN (0, 1);
    SELECT COUNT(*) INTO v_invalid_roles
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role IS NULL
       OR role NOT IN ('admin', 'customer', 'cashier');
    SELECT COUNT(*) INTO v_existing_cashiers
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'cashier';

    IF v_invalid_active_values <> 0
       OR v_invalid_roles <> 0
       OR v_existing_cashiers <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: account data changed or is invalid after preflight';
    END IF;

    SELECT COUNT(*) INTO v_customer_before
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'customer';
    SELECT COUNT(*) INTO v_admin_before
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin';
    SELECT COUNT(*) INTO v_active_sessions_before
    FROM `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u
      ON u.id = s.user_id
    WHERE u.role = 'customer'
      AND s.revoked_at IS NULL
      AND s.expires_at > v_migration_time;

    SELECT
        v_customer_before AS customer_accounts_before,
        v_admin_before AS admin_accounts_before,
        v_active_sessions_before AS active_customer_sessions_to_revoke;

    UPDATE `db_kasir_auth_test`.`app_sessions` AS s
    JOIN `db_kasir_auth_test`.`app_users` AS u
      ON u.id = s.user_id
    SET s.revoked_at = v_migration_time
    WHERE u.role = 'customer'
      AND s.revoked_at IS NULL
      AND s.expires_at > v_migration_time;
    SET v_sessions_revoked = ROW_COUNT();

    IF v_sessions_revoked <> v_active_sessions_before THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: session revocation count did not match preflight';
    END IF;

    UPDATE `db_kasir_auth_test`.`app_users`
    SET role = 'cashier',
        is_active = 0
    WHERE role = 'customer';
    SET v_customers_converted = ROW_COUNT();

    IF v_customers_converted <> v_customer_before THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: converted account count did not match preflight';
    END IF;

    SELECT COUNT(*) INTO v_customer_after
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'customer';
    SELECT COUNT(*) INTO v_admin_after
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin';
    SELECT COUNT(*) INTO v_invalid_roles
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role IS NULL
       OR role NOT IN ('admin', 'cashier');

    IF v_customer_after <> 0
       OR v_admin_after <> v_admin_before
       OR v_invalid_roles <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: account postconditions failed before commit';
    END IF;

    SELECT COUNT(*) INTO v_inactive_cashier_after
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'cashier'
      AND is_active = 0;

    IF v_inactive_cashier_after <> v_customers_converted THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: inactive cashier count did not match converted accounts';
    END IF;

    -- Compare only table and NULL-user row counts before COMMIT. This can catch
    -- some unexpected row-count changes, but does not prove history contents
    -- are identical. The migration itself issues no transaction-table DML.
    SELECT COUNT(*) INTO v_tx_rows_after
    FROM `db_kasir_auth_test`.`transaksi`;
    SELECT COUNT(*) INTO v_detail_rows_after
    FROM `db_kasir_auth_test`.`detail_transaksi`;
    SELECT COUNT(*) INTO v_null_user_rows_after
    FROM `db_kasir_auth_test`.`transaksi`
    WHERE user_id IS NULL;

    IF v_tx_rows_after <> v_tx_rows_before
       OR v_detail_rows_after <> v_detail_rows_before
       OR v_null_user_rows_after <> v_null_user_rows_before THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: transaction-history counts changed before commit';
    END IF;

    COMMIT;
    SET v_transaction_started = FALSE;

    -- The account/session transaction is now committed. If the role-data check
    -- below fails before the narrowing ALTER, those DML changes remain committed
    -- and the ENUM remains expanded. Stop writers, inspect the state, and use a
    -- reviewed manual continuation; the handler cannot roll back this stage.
    SELECT COUNT(*) INTO v_invalid_roles
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role IS NULL
       OR role NOT IN ('admin', 'cashier');

    IF v_invalid_roles <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: role data is not valid for ENUM narrowing';
    END IF;

    -- Narrowing is a second implicit-commit DDL, not an atomic extension of
    -- the preceding account/session transaction. If it fails, the account
    -- conversion/session revocation stays committed and the ENUM remains
    -- expanded. Keep writers stopped; inspect roles, sessions, FKs, and history,
    -- then have an operator review a manual continuation. Do not rollback or
    -- issue a compensating ALTER automatically.
    SET @auth_role_migration_ddl_a7c91e = CONCAT(
        'ALTER TABLE `db_kasir_auth_test`.`app_users` ',
        'MODIFY COLUMN `role` ENUM(''admin'',''cashier'')',
        ' CHARACTER SET `', v_role_charset, '`',
        ' COLLATE `', v_role_collation, '`',
        ' NOT NULL DEFAULT ''cashier''',
        IF(v_role_extra = 'INVISIBLE', ' INVISIBLE', ''),
        ' COMMENT ', QUOTE(v_role_comment),
        IF(v_role_column_format = 'DEFAULT', '',
           CONCAT(' COLUMN_FORMAT ', v_role_column_format)),
        IF(v_role_storage = 'DEFAULT', '',
           CONCAT(' STORAGE ', v_role_storage))
    );
    PREPARE auth_role_migration_stmt_a7c91e
        FROM @auth_role_migration_ddl_a7c91e;
    EXECUTE auth_role_migration_stmt_a7c91e;
    DEALLOCATE PREPARE auth_role_migration_stmt_a7c91e;
    SET @auth_role_migration_ddl_a7c91e = NULL;

    -- The final ALTER has now succeeded. If any post-migration assertion below
    -- fails, account/session DML and the narrowed ENUM are already committed.
    -- Keep writers stopped, preserve the original error, inspect the actual
    -- state, and plan manual recovery; this procedure cannot roll them back.
    SELECT
        COLUMN_TYPE,
        COLUMN_DEFAULT,
        IS_NULLABLE,
        CHARACTER_SET_NAME,
        COLLATION_NAME,
        COALESCE(COLUMN_COMMENT, ''),
        COALESCE(EXTRA, ''),
        COALESCE(GENERATION_EXPRESSION, ''),
        COALESCE(`COLUMN_FORMAT`, 'DEFAULT'),
        COALESCE(`STORAGE`, 'DEFAULT')
      INTO
        v_role_column_type,
        v_role_default,
        v_role_nullable,
        v_role_charset_after,
        v_role_collation_after,
        v_role_comment_after,
        v_role_extra_after,
        v_role_generation_after,
        v_role_column_format_after,
        v_role_storage_after
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME = 'app_users'
      AND COLUMN_NAME = 'role';

    IF LOWER(v_role_column_type) <> 'enum(''admin'',''cashier'')'
       OR v_role_default IS NULL
       OR v_role_default <> 'cashier'
       OR v_role_nullable <> 'NO'
       OR v_role_charset_after <> v_role_charset
       OR v_role_collation_after <> v_role_collation
       OR v_role_comment_after <> v_role_comment
       OR v_role_extra_after <> v_role_extra
       OR v_role_generation_after <> ''
       OR v_role_column_format_after <> v_role_column_format
       OR v_role_storage_after <> v_role_storage THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: final role definition is incorrect';
    END IF;

    SELECT COUNT(*) INTO v_invalid_roles
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role IS NULL
       OR role NOT IN ('admin', 'cashier');
    SELECT COUNT(*) INTO v_customer_after
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'customer';
    SELECT COUNT(*) INTO v_admin_after
    FROM `db_kasir_auth_test`.`app_users`
    WHERE role = 'admin';

    IF v_invalid_roles <> 0
       OR v_customer_after <> 0
       OR v_admin_after <> v_admin_before THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: final role/account checks failed';
    END IF;

    -- Recheck transaction-history row counts and NULL-user count only; this
    -- does not establish row-by-row identity. No transaction-table DML is issued.
    SELECT COUNT(*) INTO v_tx_rows_after
    FROM `db_kasir_auth_test`.`transaksi`;
    SELECT COUNT(*) INTO v_detail_rows_after
    FROM `db_kasir_auth_test`.`detail_transaksi`;
    SELECT COUNT(*) INTO v_null_user_rows_after
    FROM `db_kasir_auth_test`.`transaksi`
    WHERE user_id IS NULL;

    IF v_tx_rows_after <> v_tx_rows_before
       OR v_detail_rows_after <> v_detail_rows_before
       OR v_null_user_rows_after <> v_null_user_rows_before THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: transaction-history counts changed';
    END IF;

    -- Repeat the semantic preflight after ALTER; the snapshots below separately
    -- ensure that selected metadata is unchanged from before migration.
    SELECT COUNT(*)
      INTO v_required_indexes
    FROM (
        SELECT candidate.TABLE_NAME
        FROM (
            SELECT s.TABLE_NAME, s.INDEX_NAME
            FROM information_schema.STATISTICS AS s
            WHERE s.TABLE_SCHEMA = 'db_kasir_auth_test'
              AND s.TABLE_NAME IN ('app_sessions', 'transaksi')
            GROUP BY s.TABLE_NAME, s.INDEX_NAME
            HAVING COUNT(*) = 1
               AND MAX(s.SEQ_IN_INDEX) = 1
               AND MAX(s.COLUMN_NAME) = 'user_id'
               AND MAX(s.NON_UNIQUE) = 1
               AND MAX(s.SUB_PART) IS NULL
               AND MAX(s.INDEX_TYPE) = 'BTREE'
               AND MAX(s.COLLATION) = 'A'
               AND MAX(s.IS_VISIBLE) = 'YES'
               AND MAX(s.EXPRESSION) IS NULL
        ) AS candidate
        GROUP BY candidate.TABLE_NAME
        HAVING COUNT(*) = 1
    ) AS valid_tables;

    SELECT COUNT(*)
      INTO v_required_foreign_keys
    FROM (
        SELECT 'app_sessions' AS TABLE_NAME,
               'CASCADE' AS DELETE_RULE,
               'RESTRICT' AS UPDATE_RULE
        UNION ALL
        SELECT 'transaksi', 'RESTRICT', 'RESTRICT'
    ) AS expected_fk
    WHERE (
        SELECT COUNT(DISTINCT kcu.CONSTRAINT_NAME)
        FROM information_schema.KEY_COLUMN_USAGE AS kcu
        WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND kcu.TABLE_NAME = expected_fk.TABLE_NAME
          AND kcu.COLUMN_NAME = 'user_id'
    ) = 1
      AND (
        SELECT COUNT(*)
        FROM information_schema.KEY_COLUMN_USAGE AS kcu
        JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
          ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
         AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
         AND rc.TABLE_NAME = kcu.TABLE_NAME
        WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND kcu.TABLE_NAME = expected_fk.TABLE_NAME
          AND kcu.COLUMN_NAME = 'user_id'
          AND kcu.ORDINAL_POSITION = 1
          AND kcu.REFERENCED_TABLE_SCHEMA = 'db_kasir_auth_test'
          AND kcu.REFERENCED_TABLE_NAME = 'app_users'
          AND kcu.REFERENCED_COLUMN_NAME = 'id'
          AND rc.DELETE_RULE = expected_fk.DELETE_RULE
          AND rc.UPDATE_RULE = expected_fk.UPDATE_RULE
          AND (
              SELECT COUNT(*)
              FROM information_schema.KEY_COLUMN_USAGE AS all_fk_columns
              WHERE all_fk_columns.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
                AND all_fk_columns.TABLE_NAME = kcu.TABLE_NAME
                AND all_fk_columns.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
          ) = 1
      ) = 1;

    IF v_required_indexes <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: post-migration user_id indexes do not match the required definitions';
    END IF;

    IF v_required_foreign_keys <> 2 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: post-migration user_id foreign keys do not match the required definitions';
    END IF;

    SELECT COUNT(*)
      INTO v_index_rows_missing
    FROM `db_kasir_auth_test`.`_auth_role_idx_before_a7c91e` AS before_idx
    WHERE NOT EXISTS (
        SELECT 1
        FROM information_schema.STATISTICS AS after_idx
        WHERE after_idx.TABLE_SCHEMA = 'db_kasir_auth_test'
          AND after_idx.TABLE_NAME <=> before_idx.TABLE_NAME
          AND after_idx.INDEX_NAME <=> before_idx.INDEX_NAME
          AND after_idx.NON_UNIQUE <=> before_idx.NON_UNIQUE
          AND after_idx.SEQ_IN_INDEX <=> before_idx.SEQ_IN_INDEX
          AND after_idx.COLUMN_NAME <=> before_idx.COLUMN_NAME
          AND after_idx.SUB_PART <=> before_idx.SUB_PART
          AND after_idx.INDEX_TYPE <=> before_idx.INDEX_TYPE
          AND after_idx.COLLATION <=> before_idx.COLLATION
          AND after_idx.IS_VISIBLE <=> before_idx.IS_VISIBLE
          AND after_idx.EXPRESSION <=> before_idx.EXPRESSION
          AND after_idx.INDEX_COMMENT <=> before_idx.INDEX_COMMENT
    );

    SELECT COUNT(*)
      INTO v_index_rows_added
    FROM information_schema.STATISTICS AS after_idx
    WHERE after_idx.TABLE_SCHEMA = 'db_kasir_auth_test'
      AND after_idx.TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
      AND NOT EXISTS (
          SELECT 1
          FROM `db_kasir_auth_test`.`_auth_role_idx_before_a7c91e` AS before_idx
          WHERE before_idx.TABLE_NAME <=> after_idx.TABLE_NAME
            AND before_idx.INDEX_NAME <=> after_idx.INDEX_NAME
            AND before_idx.NON_UNIQUE <=> after_idx.NON_UNIQUE
            AND before_idx.SEQ_IN_INDEX <=> after_idx.SEQ_IN_INDEX
            AND before_idx.COLUMN_NAME <=> after_idx.COLUMN_NAME
            AND before_idx.SUB_PART <=> after_idx.SUB_PART
            AND before_idx.INDEX_TYPE <=> after_idx.INDEX_TYPE
            AND before_idx.COLLATION <=> after_idx.COLLATION
            AND before_idx.IS_VISIBLE <=> after_idx.IS_VISIBLE
            AND before_idx.EXPRESSION <=> after_idx.EXPRESSION
            AND before_idx.INDEX_COMMENT <=> after_idx.INDEX_COMMENT
      );
    SET v_index_differences = v_index_rows_missing + v_index_rows_added;

    SELECT COUNT(*)
      INTO v_foreign_key_rows_missing
    FROM `db_kasir_auth_test`.`_auth_role_fk_before_a7c91e` AS before_fk
    WHERE NOT EXISTS (
        SELECT 1
        FROM information_schema.KEY_COLUMN_USAGE AS after_kcu
        JOIN information_schema.REFERENTIAL_CONSTRAINTS AS after_rc
          ON after_rc.CONSTRAINT_SCHEMA = after_kcu.CONSTRAINT_SCHEMA
         AND after_rc.CONSTRAINT_NAME = after_kcu.CONSTRAINT_NAME
         AND after_rc.TABLE_NAME = after_kcu.TABLE_NAME
        WHERE after_kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
          AND after_kcu.TABLE_NAME <=> before_fk.TABLE_NAME
          AND after_kcu.CONSTRAINT_NAME <=> before_fk.CONSTRAINT_NAME
          AND after_kcu.COLUMN_NAME <=> before_fk.COLUMN_NAME
          AND after_kcu.ORDINAL_POSITION <=> before_fk.ORDINAL_POSITION
          AND after_kcu.REFERENCED_TABLE_SCHEMA <=> before_fk.REFERENCED_TABLE_SCHEMA
          AND after_kcu.REFERENCED_TABLE_NAME <=> before_fk.REFERENCED_TABLE_NAME
          AND after_kcu.REFERENCED_COLUMN_NAME <=> before_fk.REFERENCED_COLUMN_NAME
          AND after_rc.DELETE_RULE <=> before_fk.DELETE_RULE
          AND after_rc.UPDATE_RULE <=> before_fk.UPDATE_RULE
    );

    SELECT COUNT(*)
      INTO v_foreign_key_rows_added
    FROM information_schema.KEY_COLUMN_USAGE AS after_kcu
    JOIN information_schema.REFERENTIAL_CONSTRAINTS AS after_rc
      ON after_rc.CONSTRAINT_SCHEMA = after_kcu.CONSTRAINT_SCHEMA
     AND after_rc.CONSTRAINT_NAME = after_kcu.CONSTRAINT_NAME
     AND after_rc.TABLE_NAME = after_kcu.TABLE_NAME
    WHERE after_kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
      AND after_kcu.TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
      AND after_kcu.REFERENCED_TABLE_NAME IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM `db_kasir_auth_test`.`_auth_role_fk_before_a7c91e` AS before_fk
          WHERE before_fk.TABLE_NAME <=> after_kcu.TABLE_NAME
            AND before_fk.CONSTRAINT_NAME <=> after_kcu.CONSTRAINT_NAME
            AND before_fk.COLUMN_NAME <=> after_kcu.COLUMN_NAME
            AND before_fk.ORDINAL_POSITION <=> after_kcu.ORDINAL_POSITION
            AND before_fk.REFERENCED_TABLE_SCHEMA <=> after_kcu.REFERENCED_TABLE_SCHEMA
            AND before_fk.REFERENCED_TABLE_NAME <=> after_kcu.REFERENCED_TABLE_NAME
            AND before_fk.REFERENCED_COLUMN_NAME <=> after_kcu.REFERENCED_COLUMN_NAME
            AND before_fk.DELETE_RULE <=> after_rc.DELETE_RULE
            AND before_fk.UPDATE_RULE <=> after_rc.UPDATE_RULE
      );
    SET v_foreign_key_differences =
        v_foreign_key_rows_missing + v_foreign_key_rows_added;

    IF v_index_differences <> 0 OR v_foreign_key_differences <> 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Migration stopped: index or foreign-key definitions differ from their pre-migration snapshots';
    END IF;

    SELECT
        v_index_differences AS index_definition_differences,
        v_foreign_key_differences AS foreign_key_definition_differences;

    -- Safe summary: no email, password hash, token, or CSRF hash is selected.
    SELECT
        v_customer_before AS customer_accounts_before,
        v_customer_after AS customer_accounts_after,
        v_customers_converted AS customer_accounts_converted_to_inactive_cashier,
        (SELECT COUNT(*)
         FROM `db_kasir_auth_test`.`app_users`
         WHERE role = 'cashier' AND is_active = 0)
            AS inactive_cashier_accounts_after,
        v_admin_before AS admin_accounts_before,
        v_admin_after AS admin_accounts_after,
        v_active_sessions_before AS active_customer_sessions_before,
        v_sessions_revoked AS active_customer_sessions_revoked,
        v_tx_rows_before AS transaksi_rows_before,
        v_tx_rows_after AS transaksi_rows_after,
        v_detail_rows_before AS detail_transaksi_rows_before,
        v_detail_rows_after AS detail_transaksi_rows_after,
        v_null_user_rows_before AS null_user_rows_before,
        v_null_user_rows_after AS null_user_rows_after;

    SELECT
        kcu.TABLE_NAME,
        kcu.CONSTRAINT_NAME,
        kcu.COLUMN_NAME,
        kcu.ORDINAL_POSITION,
        kcu.REFERENCED_TABLE_SCHEMA,
        kcu.REFERENCED_TABLE_NAME,
        kcu.REFERENCED_COLUMN_NAME,
        rc.DELETE_RULE,
        rc.UPDATE_RULE
    FROM information_schema.KEY_COLUMN_USAGE AS kcu
    JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
      ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
     AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
     AND rc.TABLE_NAME = kcu.TABLE_NAME
    WHERE kcu.CONSTRAINT_SCHEMA = 'db_kasir_auth_test'
      AND kcu.TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
      AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
    ORDER BY kcu.TABLE_NAME, kcu.COLUMN_NAME;

    SELECT
        TABLE_NAME,
        INDEX_NAME,
        NON_UNIQUE,
        SEQ_IN_INDEX,
        COLUMN_NAME,
        SUB_PART,
        INDEX_TYPE,
        COLLATION,
        IS_VISIBLE,
        EXPRESSION,
        INDEX_COMMENT
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
      AND TABLE_NAME IN (
          'app_users',
          'app_sessions',
          'produk',
          'transaksi',
          'detail_transaksi'
      )
    ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

    DROP TEMPORARY TABLE db_kasir_auth_test._auth_role_fk_before_a7c91e;
    DROP TEMPORARY TABLE db_kasir_auth_test._auth_role_idx_before_a7c91e;
END$$

DELIMITER ;

-- This file intentionally does not CALL or DROP the helper. After confirming
-- that CREATE succeeded, inspect it. Only then, in a separate manual step, run:
-- SHOW CREATE PROCEDURE
--     db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;
-- CALL db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e(
--     DATABASE(),
--     'a7c91e-role-migration-20261213'
-- );
-- After a successful CALL and independent verification, manually remove this
-- one-use helper using the same identity check and DROP command below. Do not
-- remove it while a CALL is in progress or before preserving its result sets.
-- A failed CALL does not remove this stored procedure. Preserve the CALL error
-- first; do not run cleanup from an error handler, where a cleanup error could
-- obscure the original failure. After reviewing the failure and confirming no
-- CALL is in progress, inspect SHOW CREATE PROCEDURE and verify this exact
-- helper's identity. Only then may an operator with routine-drop privilege
-- (ALTER ROUTINE on MySQL) manually execute:
-- DROP PROCEDURE db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;
--
-- If the procedure exits abnormally, its session-local snapshot tables may
-- remain on the CALL connection. The error handler deliberately does not drop
-- them, preserving the original SQL error; closing that connection removes
-- them. If keeping the connection, first preserve the CALL error, inspect the
-- exact temporary-table names, then manually drop only the confirmed snapshots.
-- If EXECUTE failed before DEALLOCATE PREPARE, its prepared statement may also
-- remain in that session. Preserve the CALL error first; inspect whether the
-- named statement is still prepared, then deallocate it only if present.
-- The associated @auth_role_migration_ddl_a7c91e variable may also retain its
-- statement text after an abnormal exit; inspect it and clear it only after
-- preserving the original error.
-- Do not perform any cleanup in a way that replaces or obscures the original
-- CALL error.
