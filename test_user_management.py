import unittest
from unittest.mock import MagicMock, call, patch

from mysql.connector import IntegrityError

from user_management import (
    UserManagementError,
    create_cashier,
    create_user,
    list_cashiers,
    reset_cashier_password,
    reset_user_password,
    set_cashier_active,
    set_user_active,
    update_cashier,
)


class TestUserManagementSafety(unittest.TestCase):
    def test_create_user_hashes_password_and_does_not_store_plaintext(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.lastrowid = 12

        with patch(
            "user_management.hash_password",
            return_value="$argon2id$test-hash",
        ) as hash_password, patch(
            "user_management.get_connection",
            return_value=connection,
        ):
            self.assertEqual(
                create_user("cashier@example.test", "plaintext", "cashier"),
                12,
            )

        hash_password.assert_called_once_with("plaintext")
        query, parameters = cursor.execute.call_args.args
        self.assertIn("INSERT INTO app_users", query)
        self.assertEqual(
            parameters,
            ("cashier@example.test", "$argon2id$test-hash", "cashier"),
        )
        self.assertNotIn("plaintext", parameters)
        connection.commit.assert_called_once()

    def test_password_reset_revokes_sessions_in_same_transaction(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.rowcount = 1

        with patch(
            "user_management.hash_password",
            return_value="$argon2id$test-hash",
        ) as hash_password, patch(
            "user_management.get_connection",
            return_value=connection,
        ):
            self.assertTrue(reset_user_password(8, "new-password"))

        hash_password.assert_called_once_with("new-password")
        calls = cursor.execute.call_args_list
        self.assertIn("UPDATE app_users", calls[0].args[0])
        self.assertEqual(calls[0].args[1][0], "$argon2id$test-hash")
        self.assertIn("UPDATE app_sessions", calls[1].args[0])
        self.assertEqual(calls[1].args[1][1], 8)
        connection.commit.assert_called_once()

    def test_admin_cannot_disable_self_before_database_access(self):
        with patch("user_management.get_connection") as get_connection:
            with self.assertRaisesRegex(UserManagementError, "akunnya sendiri"):
                set_user_active(7, False, 7)
        get_connection.assert_not_called()

    def test_last_active_admin_is_protected_transactionally(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {
            "id": 7,
            "role": "admin",
            "is_active": 1,
        }
        cursor.fetchall.return_value = [{"id": 7}]

        with patch("user_management.get_connection", return_value=connection):
            with self.assertRaisesRegex(UserManagementError, "Admin terakhir"):
                set_user_active(7, False, 9)

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("FOR UPDATE" in statement for statement in statements))
        self.assertFalse(any("UPDATE app_users" in statement for statement in statements))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_deactivation_revokes_sessions_in_same_transaction(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {
            "id": 8,
            "role": "cashier",
            "is_active": 1,
        }

        with patch("user_management.get_connection", return_value=connection):
            self.assertTrue(set_user_active(8, False, 7))

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("UPDATE app_users" in statement for statement in statements))
        self.assertTrue(any("UPDATE app_sessions" in statement for statement in statements))
        connection.commit.assert_called_once()

    def test_create_cashier_hashes_password_and_fixes_cashier_role(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.lastrowid = 15
        with patch(
            "user_management.hash_password",
            return_value="$argon2id$cashier-hash",
        ) as hash_password, patch(
            "user_management.get_connection",
            return_value=connection,
        ):
            result = create_cashier(
                "  Kasir Baru  ",
                "cashier@example.test",
                "initial-password",
            )

        self.assertEqual(result, 15)
        hash_password.assert_called_once_with("initial-password")
        query, parameters = cursor.execute.call_args.args
        self.assertIn("'cashier'", query)
        self.assertIn("full_name", query)
        self.assertEqual(
            parameters,
            ("Kasir Baru", "cashier@example.test", "$argon2id$cashier-hash"),
        )
        self.assertNotIn("initial-password", parameters)
        connection.commit.assert_called_once()

    def test_list_cashiers_filters_search_and_status_without_secrets(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = [{
            "id": 15,
            "full_name": "Kasir",
            "email": "cashier@example.test",
            "is_active": 1,
            "created_at": None,
        }]
        with patch("user_management.get_connection", return_value=connection):
            result = list_cashiers("kasir", True)

        query, parameters = cursor.execute.call_args.args
        self.assertIn("role = %s", query)
        self.assertIn("is_active = %s", query)
        self.assertEqual(parameters, ("cashier", "%kasir%", "%kasir%", 1))
        self.assertEqual(result[0]["full_name"], "Kasir")
        self.assertNotIn("password_hash", result[0])

    def test_duplicate_cashier_email_is_reported_and_transaction_rolled_back(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.execute.side_effect = IntegrityError(
            msg="duplicate key",
            errno=1062,
        )
        with patch("user_management.hash_password", return_value="$argon2id$hash"), patch(
            "user_management.get_connection",
            return_value=connection,
        ):
            with self.assertRaisesRegex(UserManagementError, "Email sudah digunakan"):
                create_cashier(
                    "Kasir",
                    "duplicate@example.test",
                    "initial-password",
                )

        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_update_cashier_rejects_admin_and_never_changes_role(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 7, "role": "admin"}
        with patch("user_management.get_connection", return_value=connection):
            with self.assertRaisesRegex(UserManagementError, "akun kasir"):
                update_cashier(7, "Admin", "admin@example.test")

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertFalse(any("UPDATE app_users" in statement for statement in statements))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_cashier_update_uses_role_guard_and_commits(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 15, "role": "cashier"}
        cursor.rowcount = 1
        with patch("user_management.get_connection", return_value=connection):
            self.assertTrue(
                update_cashier(15, "Kasir Baru", "new@example.test")
            )

        update_call = cursor.execute.call_args_list[1]
        self.assertIn("role = 'cashier'", update_call.args[0])
        self.assertEqual(
            update_call.args[1],
            ("Kasir Baru", "new@example.test", 15),
        )
        connection.commit.assert_called_once()

    def test_cashier_deactivation_revokes_sessions_without_deleting_history(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 15, "role": "cashier"}
        cursor.rowcount = 1
        with patch("user_management.get_connection", return_value=connection):
            self.assertTrue(set_cashier_active(15, False))

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("UPDATE app_users" in statement for statement in statements))
        self.assertTrue(any("UPDATE app_sessions" in statement for statement in statements))
        self.assertFalse(any("DELETE" in statement.upper() for statement in statements))
        self.assertFalse(any("transaksi" in statement.lower() for statement in statements))
        connection.commit.assert_called_once()

    def test_cashier_status_change_rejects_admin_account(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 7, "role": "admin"}
        with patch("user_management.get_connection", return_value=connection):
            with self.assertRaisesRegex(UserManagementError, "akun kasir"):
                set_cashier_active(7, False)

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertFalse(any("UPDATE app_users" in statement for statement in statements))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_cashier_password_reset_hashes_and_revokes_sessions(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 15, "role": "cashier"}
        cursor.rowcount = 1
        with patch(
            "user_management.hash_password",
            return_value="$argon2id$new-hash",
        ) as hash_password, patch(
            "user_management.get_connection",
            return_value=connection,
        ):
            self.assertTrue(reset_cashier_password(15, "reset-secret"))

        hash_password.assert_called_once_with("reset-secret")
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertIn("UPDATE app_users", statements[1])
        self.assertIn("UPDATE app_sessions", statements[2])
        self.assertEqual(cursor.execute.call_args_list[1].args[1][0], "$argon2id$new-hash")
        connection.commit.assert_called_once()

    def test_cashier_password_reset_rejects_admin(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"id": 7, "role": "admin"}
        with patch("user_management.get_connection", return_value=connection):
            with self.assertRaisesRegex(UserManagementError, "akun kasir"):
                reset_cashier_password(7, "reset-secret")

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertFalse(any("UPDATE app_users" in statement for statement in statements))
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
