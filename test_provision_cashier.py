import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import MagicMock, Mock

from password_hashing import verify_password
from provision_admin import TARGET_DATABASE
from provision_cashier import main


class TestCashierProvisioningCLI(unittest.TestCase):
    password = "synthetic-cashier-password"

    def _connection(self, fetch_results):
        connection = MagicMock()
        connection.cursor.return_value.fetchone.side_effect = fetch_results
        connection.cursor.return_value.rowcount = 1
        return connection

    def test_creates_active_cashier_with_argon2id_and_silent_password(self):
        connection = self._connection([(TARGET_DATABASE,), None])
        connection_factory = Mock(return_value=connection)
        password_prompt = Mock(side_effect=[self.password, self.password])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create", "--email", "cashier@example.test"],
                connection_factory=connection_factory,
                getpass_fn=password_prompt,
                require_tty=False,
            )

        insert_query, parameters = (
            connection.cursor.return_value.execute.call_args_list[-1].args
        )
        output = stdout.getvalue() + stderr.getvalue()
        self.assertEqual(result, 0)
        self.assertIn("INSERT INTO app_users", insert_query)
        self.assertEqual(
            parameters[0:1] + parameters[2:4],
            ("cashier@example.test", "cashier", 1),
        )
        self.assertTrue(verify_password(self.password, parameters[1]))
        self.assertNotIn(self.password, output)
        self.assertNotIn(parameters[1], output)
        self.assertEqual(password_prompt.call_count, 2)
        connection.start_transaction.assert_called_once()
        connection.commit.assert_called_once()
        connection.rollback.assert_not_called()

    def test_password_option_is_rejected_without_database_access(self):
        connection_factory = Mock()
        stderr = StringIO()

        with redirect_stderr(stderr), self.assertRaises(SystemExit):
            main(
                [
                    "create",
                    "--email",
                    "cashier@example.test",
                    "--password",
                    "must-not-be-accepted",
                ],
                connection_factory=connection_factory,
                require_tty=False,
            )

        self.assertNotIn("must-not-be-accepted", stderr.getvalue())
        connection_factory.assert_not_called()

    def test_duplicate_email_rolls_back_without_insert(self):
        connection = self._connection([(TARGET_DATABASE,), (42,)])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create", "--email", "cashier@example.test"],
                connection_factory=Mock(return_value=connection),
                getpass_fn=Mock(
                    side_effect=[self.password, self.password]
                ),
                require_tty=False,
            )

        executed_queries = [
            call.args[0]
            for call in connection.cursor.return_value.execute.call_args_list
        ]
        self.assertEqual(result, 1)
        self.assertFalse(any("INSERT INTO app_users" in q for q in executed_queries))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_non_target_database_rolls_back_before_mutation(self):
        connection = self._connection([("db_kasir_auth_test",)])
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(
                ["create", "--email", "cashier@example.test"],
                connection_factory=Mock(return_value=connection),
                getpass_fn=Mock(
                    side_effect=[self.password, self.password]
                ),
                require_tty=False,
            )

        executed_queries = [
            call.args[0]
            for call in connection.cursor.return_value.execute.call_args_list
        ]
        self.assertEqual(result, 1)
        self.assertFalse(any("INSERT INTO app_users" in q for q in executed_queries))
        connection.rollback.assert_called_once()
        connection.start_transaction.assert_not_called()
        connection.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
