import importlib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
import sys
from types import ModuleType
from unittest.mock import MagicMock, Mock, call, patch

from mysql.connector import Error as MySQLError

from password_hashing import PasswordInputError, verify_password
from provision_admin import (
    AdminAccountNotFound,
    EmailAlreadyExists,
    InvalidEmail,
    ProvisioningStorageError,
    ResetConfirmationRequired,
    TARGET_DATABASE,
    UnsafeDatabaseTarget,
    _default_connection_factory,
    _default_diagnostic_connection_factory,
    create_admin_account,
    create_cashier_account,
    main,
    reset_admin_password,
)


class TestAdminProvisioning(unittest.TestCase):
    email = "admin@example.test"
    password = "synthetic-provisioning-password"

    def _connection(self, fetch_results):
        connection = MagicMock()
        connection.cursor.return_value.fetchone.side_effect = fetch_results
        connection.cursor.return_value.rowcount = 1
        return connection

    def test_password_baru_disimpan_sebagai_hash_argon2id(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)

        create_admin_account(
            self.email,
            self.password,
            connection_factory=connection_factory,
        )

        insert_query, parameters = (
            connection.cursor.return_value.execute.call_args_list[-1].args
        )
        self.assertIn("INSERT INTO app_users", insert_query)
        self.assertEqual(parameters[0], self.email)
        self.assertEqual(parameters[2:4], ("admin", 1))
        self.assertTrue(verify_password(self.password, parameters[1]))
        self.assertLessEqual(len(parameters[1]), 255)
        connection_factory.assert_called_once()
        connection.start_transaction.assert_called_once()
        connection.commit.assert_called_once()
        connection.rollback.assert_not_called()

    def test_akun_kasir_diprovisikan_dengan_role_cashier(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)

        create_cashier_account(
            "cashier@example.test",
            self.password,
            connection_factory=connection_factory,
        )

        query, parameters = (
            connection.cursor.return_value.execute.call_args_list[-1].args
        )
        self.assertIn("INSERT INTO app_users", query)
        self.assertEqual(parameters[0], "cashier@example.test")
        self.assertEqual(parameters[2:4], ("cashier", 1))
        self.assertTrue(verify_password(self.password, parameters[1]))
        connection.commit.assert_called_once()

    def test_cli_membuat_kasir_dengan_getpass_tanpa_mencetak_password(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)
        password_prompt = Mock(side_effect=[self.password, self.password])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create-cashier", "--email", "cashier@example.test"],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        _, parameters = (
            connection.cursor.return_value.execute.call_args_list[-1].args
        )
        output = stdout.getvalue() + stderr.getvalue()
        self.assertEqual(result, 0)
        self.assertEqual(parameters[2], "cashier")
        self.assertNotIn(self.password, output)
        self.assertNotIn(parameters[1], output)
        self.assertEqual(password_prompt.call_count, 2)

    def test_password_dan_hash_tidak_dicetak(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)
        password_prompt = Mock(side_effect=[self.password, self.password])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create", "--email", self.email],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        _, parameters = (
            connection.cursor.return_value.execute.call_args_list[-1].args
        )
        output = stdout.getvalue() + stderr.getvalue()
        self.assertEqual(result, 0)
        self.assertNotIn(self.password, output)
        self.assertNotIn(parameters[1], output)
        self.assertEqual(password_prompt.call_count, 2)
        password_prompt.assert_has_calls(
            [call("Password baru: "), call("Ulangi password baru: ")]
        )

    def test_password_tidak_diterima_sebagai_argumen_cli(self):
        connection_factory = Mock()
        password_prompt = Mock()
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(SystemExit):
                main(
                    [
                        "create",
                        "--email",
                        self.email,
                        "--password",
                        self.password,
                    ],
                    connection_factory=connection_factory,
                    getpass_fn=password_prompt,
                    require_tty=False,
                )

        output = stdout.getvalue() + stderr.getvalue()
        self.assertNotIn(self.password, output)
        password_prompt.assert_not_called()
        connection_factory.assert_not_called()

    def test_email_duplikat_ditolak_dan_transaksi_di_rollback(self):
        connection = self._connection([(TARGET_DATABASE,), (17,)])
        connection_factory = Mock(return_value=connection)

        with self.assertRaises(EmailAlreadyExists):
            create_admin_account(
                self.email,
                self.password,
                connection_factory=connection_factory,
            )

        statements = [
            call.args[0]
            for call in connection.cursor.return_value.execute.call_args_list
        ]
        self.assertFalse(any("INSERT INTO app_users" in sql for sql in statements))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_email_dan_password_tidak_valid_ditolak_sebelum_koneksi(self):
        connection_factory = Mock()

        with self.assertRaises(InvalidEmail):
            create_admin_account(
                "bukan-email",
                self.password,
                connection_factory=connection_factory,
            )

        with self.assertRaises(PasswordInputError):
            create_admin_account(
                self.email,
                "   ",
                connection_factory=connection_factory,
            )

        connection_factory.assert_not_called()

    def test_kegagalan_insert_menyebabkan_rollback(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(TARGET_DATABASE,), None]

        def fail_on_insert(operation, params=None):
            if "INSERT INTO app_users" in operation and params is not None:
                self.assertIsInstance(params, tuple)
                raise RuntimeError("mock insert failure")

        cursor.execute.side_effect = fail_on_insert
        connection_factory = Mock(return_value=connection)

        with self.assertRaises(ProvisioningStorageError):
            create_admin_account(
                self.email,
                self.password,
                connection_factory=connection_factory,
            )

        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_diagnostik_mysql_menyaring_password_hash_token_dan_query(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(TARGET_DATABASE,), None]
        unsafe_token = "synthetic-token-must-not-leak"

        def fail_on_insert(operation, params=None):
            if "INSERT INTO app_users" in operation and params is not None:
                unsafe_message = (
                    f"password={self.password}; password_hash={params[1]}; "
                    f"token={unsafe_token}; query={operation}; params={params!r}; "
                    "mysql://synthetic-user:synthetic-password@host/db"
                )
                raise MySQLError(msg=unsafe_message, errno=9999)

        cursor.execute.side_effect = fail_on_insert
        connection_factory = Mock(return_value=connection)
        password_prompt = Mock(side_effect=[self.password, self.password])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create", "--email", self.email],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        insert_parameters = cursor.execute.call_args.args[1]
        diagnostic = stdout.getvalue() + stderr.getvalue()
        self.assertEqual(result, 1)
        self.assertIn("MySQL 9999", diagnostic)
        self.assertIn("pesan server disembunyikan", diagnostic)
        for secret in (
            self.password,
            insert_parameters[1],
            unsafe_token,
            "params=",
            "mysql://",
        ):
            self.assertNotIn(secret, diagnostic)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_diagnostik_runtime_menyaring_pesan_exception(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [(TARGET_DATABASE,), None]

        def fail_on_insert(operation, params=None):
            if "INSERT INTO app_users" in operation and params is not None:
                raise RuntimeError(
                    f"internal failure containing {self.password} {params[1]}"
                )

        cursor.execute.side_effect = fail_on_insert
        connection_factory = Mock(return_value=connection)
        password_prompt = Mock(side_effect=[self.password, self.password])
        stderr = StringIO()

        with redirect_stderr(stderr):
            result = main(
                ["create", "--email", self.email],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        diagnostic = stderr.getvalue()
        self.assertEqual(result, 1)
        self.assertIn("RuntimeError", diagnostic)
        self.assertIn("detail internal disembunyikan", diagnostic)
        self.assertNotIn(self.password, diagnostic)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_database_selain_target_ditolak_tanpa_mutasi(self):
        for selected_database in (
            "db_kasir_auth_test",
            "db_kasir_test",
            "other_database",
        ):
            with self.subTest(database=selected_database):
                connection = self._connection([(selected_database,)])
                connection_factory = Mock(return_value=connection)

                with self.assertRaises(UnsafeDatabaseTarget):
                    create_admin_account(
                        self.email,
                        self.password,
                        connection_factory=connection_factory,
                    )

                connection.start_transaction.assert_not_called()
                connection.commit.assert_not_called()
                connection.rollback.assert_called_once()
                statements = [
                    call.args[0]
                    for call in connection.cursor.return_value.execute.call_args_list
                ]
                self.assertFalse(
                    any("INSERT INTO app_users" in sql for sql in statements)
                )

    def test_default_factory_memastikan_database_sebelum_connect(self):
        database_module = ModuleType("database")
        get_connection = Mock()
        database_module.get_connection = get_connection

        with patch.dict(os.environ, {"DB_NAME": "db_kasir_auth_test"}), patch.dict(
            sys.modules,
            {"database": database_module},
        ):
            with self.assertRaises(UnsafeDatabaseTarget):
                _default_connection_factory()

        get_connection.assert_not_called()

    def test_default_diagnostic_factory_memakai_factory_tanpa_database(self):
        database_module = ModuleType("database")
        connection = MagicMock()
        get_server_connection = Mock(return_value=connection)
        database_module.get_connection_without_database = (
            get_server_connection
        )

        with patch.dict(sys.modules, {"database": database_module}):
            result = _default_diagnostic_connection_factory()

        self.assertIs(result, connection)
        get_server_connection.assert_called_once()

    def test_database_server_connection_tidak_memilih_database(self):
        with patch("dotenv.load_dotenv"):
            database_module = importlib.import_module("database")
        connection = MagicMock()

        with patch.object(
            database_module,
            "_get_database_credentials",
            return_value=("synthetic-user", "synthetic-password"),
        ), patch(
            "mysql.connector.connect",
            return_value=connection,
        ) as mysql_connect, patch.dict(
            os.environ,
            {"DB_HOST": "diagnostic-host", "DB_PORT": "3308"},
        ):
            result = database_module.get_connection_without_database()

        self.assertIs(result, connection)
        mysql_connect.assert_called_once_with(
            host="diagnostic-host",
            port=3308,
            user="synthetic-user",
            password="synthetic-password",
            database=None,
        )

    def test_diagnose_hanya_membaca_identitas_dan_grants(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = (
            "synthetic_user@localhost",
            "synthetic_user@localhost",
            None,
        )
        cursor.fetchall.return_value = [
            ("GRANT SELECT ON `db_kasir_auth_test`.* TO 'synthetic_user'@'localhost'",),
            (
                "GRANT USAGE ON *.* TO 'synthetic_user'@'localhost' "
                "IDENTIFIED WITH caching_sha2_password\n"
                "AS 'synthetic-auth-hash-must-not-leak'",
            ),
        ]
        connection_factory = Mock(return_value=connection)
        stdout = StringIO()

        with redirect_stdout(stdout):
            result = main(
                ["diagnose"],
                connection_factory=connection_factory,
                require_tty=False,
            )

        statements = [
            call.args[0] for call in cursor.execute.call_args_list
        ]
        output = stdout.getvalue()
        self.assertEqual(
            statements,
            ["SELECT USER(), CURRENT_USER(), DATABASE()", "SHOW GRANTS"],
        )
        self.assertEqual(result, 0)
        self.assertIn("USER(): synthetic_user@localhost", output)
        self.assertIn("CURRENT_USER(): synthetic_user@localhost", output)
        self.assertIn("DATABASE(): None", output)
        self.assertIn("GRANT SELECT ON", output)
        self.assertIn("IDENTIFIED <redacted>", output)
        self.assertNotIn("synthetic-auth-hash-must-not-leak", output)
        connection.start_transaction.assert_not_called()
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()
        connection_factory.assert_called_once()

    def test_reset_memerlukan_konfirmasi_sebelum_hash_atau_koneksi(self):
        connection_factory = Mock()
        with patch("provision_admin.hash_password") as hash_password:
            with self.assertRaises(ResetConfirmationRequired):
                reset_admin_password(
                    self.email,
                    self.password,
                    connection_factory=connection_factory,
                )

        hash_password.assert_not_called()
        connection_factory.assert_not_called()

    def test_reset_cli_memerlukan_flag_dan_konfirmasi_email(self):
        connection_factory = Mock()
        input_fn = Mock(return_value="other@example.test")
        password_prompt = Mock()
        stderr = StringIO()

        with redirect_stderr(stderr):
            without_flag = main(
                ["reset", "--email", self.email],
                connection_factory=connection_factory,
                input_fn=input_fn,
                getpass_fn=password_prompt,
                require_tty=False,
            )
        self.assertEqual(without_flag, 1)
        input_fn.assert_not_called()
        password_prompt.assert_not_called()
        connection_factory.assert_not_called()

        with redirect_stderr(stderr):
            wrong_email = main(
                [
                    "reset",
                    "--email",
                    self.email,
                    "--confirm-reset",
                ],
                connection_factory=connection_factory,
                input_fn=input_fn,
                getpass_fn=password_prompt,
                require_tty=False,
            )
        self.assertEqual(wrong_email, 1)
        input_fn.assert_called_once()
        password_prompt.assert_not_called()
        connection_factory.assert_not_called()

    def test_reset_memperbarui_hash_admin_dan_mencabut_sesi(self):
        connection = self._connection([(TARGET_DATABASE,), (17,)])
        connection_factory = Mock(return_value=connection)

        reset_admin_password(
            self.email,
            self.password,
            confirmed=True,
            connection_factory=connection_factory,
        )

        statements = [
            call.args[0]
            for call in connection.cursor.return_value.execute.call_args_list
        ]
        self.assertEqual(len(statements), 4)
        self.assertIn("UPDATE app_users", statements[2])
        self.assertIn("UPDATE app_sessions", statements[3])
        connection.commit.assert_called_once()

    def test_reset_menolak_email_non_admin_tanpa_membuat_perubahan(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)

        with self.assertRaises(AdminAccountNotFound):
            reset_admin_password(
                self.email,
                self.password,
                confirmed=True,
                connection_factory=connection_factory,
            )

        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_password_confirmation_yang_berbeda_membatalkan_provisioning(self):
        connection_factory = Mock()
        password_prompt = Mock(
            side_effect=[self.password, "different-synthetic-password"]
        )
        stderr = StringIO()

        with redirect_stderr(stderr):
            result = main(
                ["create", "--email", self.email],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        self.assertEqual(result, 1)
        self.assertIn("Konfirmasi password tidak cocok.", stderr.getvalue())
        connection_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
