import os
import re
import unittest
from pathlib import Path

import mysql.connector


MIGRATION_PATH = (
    Path(__file__).parent
    / "migrations"
    / "003_auth_schema_db_kasir.sql"
)
TEST_DATABASE = "db_kasir_migration_test"
MUTATION_BLOCKS = (
    "create_app_users",
    "create_app_sessions",
    "add_transaction_user_id",
    "add_transaction_user_fk",
)


def _migration_text():
    return MIGRATION_PATH.read_text(encoding="utf-8")


def _migration_block(block_name):
    lines = _migration_text().splitlines()
    start_marker = f"-- BEGIN MIGRATION BLOCK: {block_name}"
    end_marker = f"-- END MIGRATION BLOCK: {block_name}"
    try:
        start = lines.index(start_marker) + 1
        end = lines.index(end_marker, start)
    except ValueError as error:
        raise AssertionError(
            f"Missing migration block: {block_name}"
        ) from error

    statement_lines = []
    for line in lines[start:end]:
        if line.startswith("-- "):
            statement_lines.append(line[3:])
        elif line.strip():
            raise AssertionError(
                f"Executable SQL found inside commented block {block_name}"
            )
    statement = "\n".join(statement_lines).strip()
    if not statement.endswith(";"):
        raise AssertionError(f"Migration block {block_name} is incomplete.")
    return statement


class TestDbKasirMigrationSafety(unittest.TestCase):
    def test_only_read_queries_and_session_variables_are_executable(self):
        forbidden = re.compile(
            r"^\s*(USE|CREATE|ALTER|DROP|TRUNCATE|INSERT|UPDATE|DELETE|"
            r"CALL|GRANT|REVOKE|START\s+TRANSACTION|COMMIT|ROLLBACK)\b",
            re.IGNORECASE,
        )
        violations = [
            line.strip()
            for line in _migration_text().splitlines()
            if not line.lstrip().startswith("--") and forbidden.match(line)
        ]
        self.assertEqual(violations, [])

    def test_migration_is_fixed_to_db_kasir_and_has_manual_blocks(self):
        text = _migration_text()
        self.assertIn("for db_kasir", text)
        self.assertNotRegex(text, r"`db_kasir_auth_test`\s*\.")
        self.assertNotRegex(text, r"`db_kasir_test`\s*\.")
        for block_name in MUTATION_BLOCKS:
            with self.subTest(block=block_name):
                statement = _migration_block(block_name)
                self.assertIn("`db_kasir`.", statement)

    def test_schema_contract_preserves_history_and_session_integrity(self):
        users = _migration_block("create_app_users")
        sessions = _migration_block("create_app_sessions")
        transaction_owner = _migration_block("add_transaction_user_id")
        transaction_fk = _migration_block("add_transaction_user_fk")

        self.assertIn("`full_name` VARCHAR(150) NULL", users)
        self.assertIn("`email` VARCHAR(254) NOT NULL", users)
        self.assertIn("`password_hash` VARCHAR(512) NOT NULL", users)
        self.assertIn("ENUM('admin', 'cashier')", users)
        self.assertIn("UNIQUE KEY `uq_app_users_email` (`email`)", users)
        self.assertIn("`token_hash` BINARY(32) NOT NULL", sessions)
        self.assertIn("`csrf_token_hash` BINARY(32) NOT NULL", sessions)
        self.assertIn("ON DELETE CASCADE ON UPDATE RESTRICT", sessions)
        self.assertIn("`user_id` INT NULL DEFAULT NULL", transaction_owner)
        self.assertIn("ON DELETE SET NULL ON UPDATE RESTRICT", transaction_fk)
        self.assertNotRegex(
            _migration_text(),
            r"(?im)^\s*--\s*(?:INSERT|UPDATE|DELETE)\s",
        )


@unittest.skipUnless(
    os.environ.get("KASIR_MIGRATION_TESTS") == "1",
    "requires an explicitly provisioned disposable MySQL migration database",
)
class TestDbKasirMigrationOnIsolatedDatabase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("DB_NAME") != TEST_DATABASE:
            raise RuntimeError(
                f"DB_NAME must be exactly {TEST_DATABASE} for migration tests."
            )
        credentials = {
            "host": os.environ.get("DB_HOST"),
            "port": int(os.environ.get("DB_PORT", "3306")),
            "user": os.environ.get("DB_USER"),
            "password": os.environ.get("DB_PASSWORD"),
            "database": TEST_DATABASE,
        }
        if not credentials["host"] or not credentials["user"] or not credentials["password"]:
            raise RuntimeError(
                "Explicit DB_HOST, DB_USER, and DB_PASSWORD are required."
            )

        cls.connection = mysql.connector.connect(**credentials)
        cls.cursor = cls.connection.cursor(dictionary=True)
        cls.cursor.execute("SELECT DATABASE() AS selected_database")
        selected = cls.cursor.fetchone()
        if selected != {"selected_database": TEST_DATABASE}:
            cls.connection.close()
            raise RuntimeError("Connected database does not match test allowlist.")

        cls.cursor.execute(
            """
            SELECT TABLE_NAME AS table_name, ENGINE AS engine
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
            """,
            (TEST_DATABASE,),
        )
        tables = cls.cursor.fetchall()
        expected_tables = {"produk", "transaksi", "detail_transaksi"}
        if (
            {row["table_name"] for row in tables} != expected_tables
            or any(row["engine"] != "InnoDB" for row in tables)
        ):
            cls.connection.close()
            raise RuntimeError(
                "Disposable schema must contain only the three InnoDB "
                "business tables, with no auth tables."
            )

        cls.cursor.execute(
            """
            SELECT COUNT(*) AS column_count
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME = 'transaksi'
              AND COLUMN_NAME = 'user_id'
            """,
            (TEST_DATABASE,),
        )
        if cls.cursor.fetchone()["column_count"] != 0:
            cls.connection.close()
            raise RuntimeError(
                "Disposable schema already has transaksi.user_id; refusing "
                "to alter an incompatible test schema."
            )

        cls.cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM `produk`) AS product_rows,
                (SELECT COALESCE(SUM(stok), 0) FROM `produk`) AS total_stock,
                (SELECT COUNT(*) FROM `transaksi`) AS transactions,
                (SELECT COUNT(*) FROM `detail_transaksi`) AS details
            """
        )
        cls.baseline = cls.cursor.fetchone()
        if not cls.baseline["transactions"] or not cls.baseline["details"]:
            cls.connection.close()
            raise RuntimeError(
                "Prepare synthetic transaction and detail fixtures in the "
                "disposable database before running integration tests."
            )

        for block_name in MUTATION_BLOCKS:
            statement = _migration_block(block_name).replace(
                "`db_kasir`.",
                f"`{TEST_DATABASE}`.",
            )
            cls.cursor.execute(statement)

    @classmethod
    def tearDownClass(cls):
        cursor = getattr(cls, "cursor", None)
        if cursor is not None:
            cursor.close()
        connection = getattr(cls, "connection", None)
        if connection is not None:
            connection.close()

    def test_business_row_counts_and_stock_total_are_unchanged(self):
        self.cursor.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM `produk`) AS product_rows,
                (SELECT COALESCE(SUM(stok), 0) FROM `produk`) AS total_stock,
                (SELECT COUNT(*) FROM `transaksi`) AS transactions,
                (SELECT COUNT(*) FROM `detail_transaksi`) AS details
            """
        )
        self.assertEqual(self.cursor.fetchone(), self.baseline)

    def test_legacy_transactions_remain_unowned_and_have_no_orphans(self):
        self.cursor.execute(
            """
            SELECT COUNT(*) AS null_user_rows
            FROM `transaksi`
            WHERE user_id IS NULL
            """
        )
        self.assertEqual(
            self.cursor.fetchone()["null_user_rows"],
            self.baseline["transactions"],
        )
        self.cursor.execute(
            """
            SELECT COUNT(*) AS orphan_rows
            FROM `transaksi` AS t
            LEFT JOIN `app_users` AS u ON u.id = t.user_id
            WHERE t.user_id IS NOT NULL AND u.id IS NULL
            """
        )
        self.assertEqual(self.cursor.fetchone()["orphan_rows"], 0)

    def test_auth_tables_and_foreign_key_rules_match_contract(self):
        self.cursor.execute(
            """
            SELECT TABLE_NAME AS table_name, ENGINE AS engine
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME IN ('app_users', 'app_sessions')
            """,
            (TEST_DATABASE,),
        )
        auth_tables = self.cursor.fetchall()
        self.assertEqual(
            {row["table_name"] for row in auth_tables},
            {"app_users", "app_sessions"},
        )
        self.assertTrue(all(row["engine"] == "InnoDB" for row in auth_tables))
        self.cursor.execute(
            """
            SELECT kcu.TABLE_NAME AS table_name,
                   kcu.CONSTRAINT_NAME AS constraint_name,
                   kcu.COLUMN_NAME AS column_name,
                   kcu.ORDINAL_POSITION AS ordinal_position,
                   kcu.REFERENCED_TABLE_SCHEMA AS referenced_schema,
                   kcu.REFERENCED_TABLE_NAME AS referenced_table,
                   kcu.REFERENCED_COLUMN_NAME AS referenced_column,
                   rc.DELETE_RULE AS delete_rule,
                   rc.UPDATE_RULE AS update_rule
            FROM information_schema.KEY_COLUMN_USAGE AS kcu
            JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
              ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
             AND rc.TABLE_NAME = kcu.TABLE_NAME
             AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            WHERE kcu.CONSTRAINT_SCHEMA = %s
              AND kcu.TABLE_NAME IN ('app_sessions', 'transaksi')
              AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
            """,
            (TEST_DATABASE,),
        )
        foreign_keys = {
            (row["table_name"], row["column_name"]): row
            for row in self.cursor.fetchall()
        }
        session_fk = foreign_keys[("app_sessions", "user_id")]
        transaction_fk = foreign_keys[("transaksi", "user_id")]
        self.assertEqual(len(foreign_keys), 2)
        self.assertEqual(session_fk["ordinal_position"], 1)
        self.assertEqual(session_fk["referenced_schema"], TEST_DATABASE)
        self.assertEqual(session_fk["referenced_table"], "app_users")
        self.assertEqual(session_fk["referenced_column"], "id")
        self.assertEqual(session_fk["delete_rule"], "CASCADE")
        self.assertEqual(session_fk["update_rule"], "RESTRICT")
        self.assertEqual(transaction_fk["ordinal_position"], 1)
        self.assertEqual(transaction_fk["referenced_schema"], TEST_DATABASE)
        self.assertEqual(transaction_fk["referenced_table"], "app_users")
        self.assertEqual(transaction_fk["referenced_column"], "id")
        self.assertEqual(transaction_fk["delete_rule"], "SET NULL")
        self.assertEqual(transaction_fk["update_rule"], "RESTRICT")

    def test_signed_nullable_owner_column_and_expected_indexes(self):
        self.cursor.execute(
            """
            SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name,
                   COLUMN_TYPE AS column_type, IS_NULLABLE AS is_nullable,
                   COLUMN_DEFAULT AS column_default, EXTRA AS extra
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND (
                  (TABLE_NAME = 'app_users' AND COLUMN_NAME = 'id')
                  OR (TABLE_NAME = 'app_sessions'
                      AND COLUMN_NAME IN ('user_id', 'token_hash',
                                          'csrf_token_hash'))
                  OR (TABLE_NAME = 'transaksi' AND COLUMN_NAME = 'user_id')
              )
            """,
            (TEST_DATABASE,),
        )
        columns = {
            (row["table_name"], row["column_name"]): row
            for row in self.cursor.fetchall()
        }
        user_id_column = columns[("transaksi", "user_id")]
        self.assertTrue(user_id_column["column_type"].lower().startswith("int"))
        self.assertNotIn("unsigned", user_id_column["column_type"].lower())
        self.assertEqual(user_id_column["is_nullable"], "YES")
        self.assertIsNone(user_id_column["column_default"])

        self.cursor.execute(
            """
            SELECT TABLE_NAME AS table_name, INDEX_NAME AS index_name,
                   NON_UNIQUE AS non_unique, SEQ_IN_INDEX AS sequence_number,
                   COLUMN_NAME AS column_name, SUB_PART AS prefix_length,
                   INDEX_TYPE AS index_type
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = %s
              AND (
                  (TABLE_NAME = 'app_users'
                   AND INDEX_NAME IN ('PRIMARY', 'uq_app_users_email'))
                  OR (TABLE_NAME = 'app_sessions'
                      AND INDEX_NAME IN ('PRIMARY',
                                         'idx_app_sessions_user_id'))
                  OR (TABLE_NAME = 'transaksi'
                      AND INDEX_NAME = 'idx_transaksi_user_id')
              )
            """,
            (TEST_DATABASE,),
        )
        indexes = self.cursor.fetchall()
        index_columns = {
            (row["table_name"], row["index_name"]): (
                row["non_unique"],
                row["sequence_number"],
                row["column_name"],
                row["prefix_length"],
                row["index_type"],
            )
            for row in indexes
        }
        self.assertEqual(
            index_columns,
            {
                ("app_users", "PRIMARY"): (0, 1, "id", None, "BTREE"),
                ("app_users", "uq_app_users_email"): (
                    0, 1, "email", None, "BTREE"
                ),
                ("app_sessions", "PRIMARY"): (
                    0, 1, "token_hash", None, "BTREE"
                ),
                ("app_sessions", "idx_app_sessions_user_id"): (
                    1, 1, "user_id", None, "BTREE"
                ),
                ("transaksi", "idx_transaksi_user_id"): (
                    1, 1, "user_id", None, "BTREE"
                ),
            },
        )
        self.cursor.execute("SELECT COUNT(*) AS account_count FROM app_users")
        self.assertEqual(self.cursor.fetchone()["account_count"], 0)
        self.cursor.execute("SELECT COUNT(*) AS session_count FROM app_sessions")
        self.assertEqual(self.cursor.fetchone()["session_count"], 0)


if __name__ == "__main__":
    unittest.main()
