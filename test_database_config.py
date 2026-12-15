import os
import unittest
from unittest.mock import patch

from database import get_connection


class TestDatabaseTargetConfiguration(unittest.TestCase):
    def test_missing_database_name_fails_without_connecting(self):
        with patch.dict(os.environ, {}, clear=True), patch(
            "database.mysql.connector.connect"
        ) as connect:
            with self.assertRaisesRegex(RuntimeError, "DB_NAME"):
                get_connection()

        connect.assert_not_called()

    def test_explicit_target_is_passed_without_fallback(self):
        with patch.dict(
            os.environ,
            {
                "DB_NAME": "db_kasir",
                "DB_HOST": "localhost",
                "DB_PORT": "3306",
            },
            clear=True,
        ), patch(
            "database._get_database_credentials",
            return_value=("mock-user", "mock-password"),
        ), patch(
            "database.mysql.connector.connect"
        ) as connect:
            get_connection()

        self.assertEqual(
            connect.call_args.kwargs["database"],
            "db_kasir",
        )


if __name__ == "__main__":
    unittest.main()
