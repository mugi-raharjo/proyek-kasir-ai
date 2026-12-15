import unittest
import json
import os
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from api import (
    app,
    get_authenticated_session,
    require_admin,
    require_admin_mutation,
    require_csrf_token,
)
from auth import AuthenticatedSession, AuthUser, hash_token
import database


client = TestClient(app)


class TestAdminFeatureEndpoints(unittest.TestCase):
    def setUp(self):
        self.admin = SimpleNamespace(
            user=SimpleNamespace(user_id=7, role="admin")
        )
        self.overrides = {
            dependency: app.dependency_overrides.get(dependency)
            for dependency in (
                get_authenticated_session,
                require_admin,
                require_admin_mutation,
                require_csrf_token,
            )
        }
        app.dependency_overrides[get_authenticated_session] = (
            lambda: self.admin
        )
        app.dependency_overrides[require_admin] = lambda: self.admin
        app.dependency_overrides[require_admin_mutation] = (
            lambda: self.admin
        )
        app.dependency_overrides[require_csrf_token] = lambda: None

    def tearDown(self):
        for dependency, override in self.overrides.items():
            if override is None:
                app.dependency_overrides.pop(dependency, None)
            else:
                app.dependency_overrides[dependency] = override

    def test_dashboard_returns_live_analytics_contract(self):
        payload = {
            "jumlah_transaksi": 2,
            "total_omzet": 2500,
            "rata_rata_transaksi": 1250,
            "jumlah_produk_aktif": 1,
            "jumlah_stok_rendah": 1,
            "total_produk_terjual": 3,
            "tren_harian": [{"tanggal": "2025-01-01", "omzet": 2500}],
            "produk_terlaris": [{"nama": "Produk", "total_terjual": 3}],
            "pendapatan_per_produk": [{"nama": "Produk", "total_pendapatan": 2500}],
        }
        with patch("api.get_admin_analytics", return_value=payload) as query:
            response = client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total_omzet"], 2500)
        self.assertEqual(response.json()["jumlah_stok_rendah"], 1)
        query.assert_called_once_with(None, None)

    def test_status_admin_locks_mutations_for_incomplete_schema(self):
        status = {
            "database_connection": "connected",
            "database_name": "db_kasir",
            "tables": {
                "produk": True,
                "transaksi": True,
                "detail_transaksi": False,
                "app_users": True,
                "app_sessions": True,
            },
            "schema_complete": False,
            "jumlah_produk_aktif": 4,
            "jumlah_transaksi": 12,
            "transaksi_terakhir": None,
        }
        with patch("api.get_admin_system_status", return_value=status):
            response = client.get("/admin/status")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["mutasi_produk_diizinkan"])
        self.assertFalse(response.json()["fitur_admin_disponibel"])

    def test_status_admin_returns_safe_database_unavailable_error(self):
        with patch(
            "api.get_admin_system_status",
            side_effect=database.AdminStatusUnavailable(
                "Pemeriksaan status database tidak tersedia."
            ),
        ):
            response = client.get("/admin/status")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"],
            "Pemeriksaan status database tidak tersedia.",
        )

    def test_cashier_assistant_timeout_is_bounded_and_explicit(self):
        from api import OLLAMA_TIMEOUT_SECONDS

        self.admin.user.role = "cashier"
        with patch("api.get_products", return_value=[]), patch(
            "api.urlopen",
            side_effect=TimeoutError,
        ) as ollama:
            response = client.post(
                "/assistant",
                json={"pertanyaan": "Apakah ada produk tersedia?"},
            )

        self.assertEqual(response.status_code, 504)
        self.assertEqual(
            response.json()["detail"],
            "Waktu tunggu respons AI habis.",
        )
        self.assertEqual(
            ollama.call_args.kwargs["timeout"],
            OLLAMA_TIMEOUT_SECONDS,
        )

    def test_analytics_rejects_reversed_period_before_database(self):
        with patch("api.get_admin_analytics") as query:
            response = client.get(
                "/admin/analisis?from_date=2025-02-02&to_date=2025-02-01"
            )

        self.assertEqual(response.status_code, 422)
        query.assert_not_called()

    def test_admin_transaction_search_and_dates_are_passed_to_storage(self):
        with patch("api.get_riwayat_transaksi", return_value=[]) as query:
            response = client.get(
                "/transaksi?from_date=2025-01-01&to_date=2025-01-31&q=Pensil"
            )

        self.assertEqual(response.status_code, 200)
        query.assert_called_once()
        args = query.call_args.args
        self.assertEqual(str(args[0]), "2025-01-01")
        self.assertEqual(str(args[1]), "2025-01-31")
        self.assertEqual(args[2], "Pensil")

    def test_user_listing_and_creation_never_return_credentials(self):
        safe_user = {
            "id": 8,
            "full_name": None,
            "email": "cashier@example.test",
            "role": "admin",
            "is_active": 1,
            "created_at": None,
            "updated_at": None,
        }
        with patch("api.list_users", return_value=[safe_user]) as list_query:
            listing = client.get("/admin/pengguna?q=cashier")
        self.assertEqual(listing.status_code, 200)
        self.assertNotIn("password", listing.text.lower())
        self.assertNotIn("hash", listing.text.lower())
        list_query.assert_called_once_with("cashier")

        with patch("api.create_user", return_value=8) as create_query:
            response = client.post(
                "/admin/pengguna",
                json={
                    "email": " ADMIN@example.test ",
                    "password": "secret-password",
                    "role": "admin",
                },
            )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("secret-password", response.text)
        self.assertEqual(
            create_query.call_args.args,
            ("admin@example.test", "secret-password", "admin"),
        )

    def test_cashier_creation_sets_role_server_side_and_hides_credentials(self):
        with patch("api.create_cashier", return_value=8) as create_query:
            response = client.post(
                "/admin/kasir",
                json={
                    "full_name": "  Kasir Baru  ",
                    "email": " CASHIER@example.test ",
                    "password": "secret-password",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertNotIn("secret-password", response.text)
        create_query.assert_called_once_with(
            "Kasir Baru",
            "cashier@example.test",
            "secret-password",
        )

    def test_cashier_creation_rejects_role_override_before_storage(self):
        with patch("api.create_cashier") as create_query:
            response = client.post(
                "/admin/kasir",
                json={
                    "full_name": "Kasir Baru",
                    "email": "cashier@example.test",
                    "password": "secret-password",
                    "role": "admin",
                },
            )

        self.assertEqual(response.status_code, 422)
        create_query.assert_not_called()

    def test_cashier_list_filters_are_passed_to_storage(self):
        cashier = {
            "id": 9,
            "full_name": "Kasir Satu",
            "email": "cashier@example.test",
            "is_active": 0,
            "created_at": None,
        }
        with patch("api.list_cashiers", return_value=[cashier]) as list_query:
            response = client.get(
                "/admin/kasir?q=  kasir  &is_active=false"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [cashier])
        self.assertNotIn("hash", response.text.lower())
        list_query.assert_called_once_with("kasir", False)

    def test_cashier_update_status_and_reset_use_dedicated_storage(self):
        with patch("api.update_cashier", return_value=True) as update, patch(
            "api.set_cashier_active",
            return_value=True,
        ) as set_active, patch(
            "api.reset_cashier_password",
            return_value=True,
        ) as reset:
            updated = client.patch(
                "/admin/kasir/9",
                json={
                    "full_name": "Kasir Baru",
                    "email": "updated@example.test",
                },
            )
            status = client.patch(
                "/admin/kasir/9/status",
                json={"is_active": False},
            )
            password = client.post(
                "/admin/kasir/9/reset-password",
                json={"password": "new-secret"},
            )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(status.status_code, 200)
        self.assertEqual(password.status_code, 200)
        self.assertNotIn("new-secret", password.text)
        update.assert_called_once_with(9, "Kasir Baru", "updated@example.test")
        set_active.assert_called_once_with(9, False)
        reset.assert_called_once_with(9, "new-secret")

    def test_admin_creation_endpoint_does_not_accept_cashier_role(self):
        with patch("api.create_user") as create:
            response = client.post(
                "/admin/pengguna",
                json={
                    "email": "cashier@example.test",
                    "password": "secret-password",
                    "role": "cashier",
                },
            )

        self.assertEqual(response.status_code, 422)
        create.assert_not_called()

    def test_cashier_management_has_no_physical_delete_route(self):
        response = client.delete("/admin/kasir/7")
        self.assertEqual(response.status_code, 405)

    def test_user_email_update_rejects_role_manipulation(self):
        with patch("api.update_user_email") as update:
            response = client.patch(
                "/admin/pengguna/8/email",
                json={"email": "new@example.test", "role": "admin"},
            )

        self.assertEqual(response.status_code, 422)
        update.assert_not_called()

    def test_user_mutation_requires_csrf_even_for_authenticated_admin(self):
        identity = AuthenticatedSession(
            user=AuthUser(7, "admin@example.test", "admin", True),
            session_hash=hash_token("session"),
            csrf_token_hash=hash_token("csrf"),
            expires_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_authenticated_session] = lambda: identity
        app.dependency_overrides.pop(require_admin_mutation, None)
        app.dependency_overrides.pop(require_csrf_token, None)
        with patch("api.create_user", return_value=8) as create:
            response = client.post(
                "/admin/pengguna",
                json={
                    "email": "cashier@example.test",
                    "password": "secret-password",
                    "role": "cashier",
                },
            )
        self.assertEqual(response.status_code, 403)
        create.assert_not_called()

    def test_user_status_and_password_reset_are_admin_mutations(self):
        with patch("api.set_user_active", return_value=True) as set_active:
            status = client.patch(
                "/admin/pengguna/8/status",
                json={"is_active": False},
            )
        self.assertEqual(status.status_code, 200)
        set_active.assert_called_once_with(8, False, 7)

        with patch("api.reset_user_password", return_value=True) as reset:
            password = client.post(
                "/admin/pengguna/8/reset-password",
                json={"password": "new-secret"},
            )
        self.assertEqual(password.status_code, 200)
        self.assertNotIn("new-secret", password.text)
        reset.assert_called_once_with(8, "new-secret")

    def test_cashier_cannot_access_admin_accounts_even_with_direct_url(self):
        app.dependency_overrides.pop(require_admin, None)
        app.dependency_overrides.pop(require_admin_mutation, None)
        app.dependency_overrides[get_authenticated_session] = lambda: (
            SimpleNamespace(
                user=SimpleNamespace(user_id=9, role="cashier")
            )
        )
        with patch("api.list_users") as users_query, patch(
            "api.list_cashiers"
        ) as cashiers_query:
            response = client.get("/admin/pengguna")
            cashier_response = client.get("/admin/kasir")

        self.assertEqual(response.status_code, 403)
        self.assertEqual(cashier_response.status_code, 403)
        users_query.assert_not_called()
        cashiers_query.assert_not_called()

    def test_cashier_mutation_without_csrf_is_rejected(self):
        identity = AuthenticatedSession(
            user=AuthUser(7, "admin@example.test", "admin", True),
            session_hash=hash_token("session"),
            csrf_token_hash=hash_token("csrf"),
            expires_at=datetime.now(timezone.utc),
        )
        app.dependency_overrides[get_authenticated_session] = lambda: identity
        app.dependency_overrides.pop(require_admin_mutation, None)
        app.dependency_overrides.pop(require_csrf_token, None)
        with patch("api.create_cashier") as create:
            response = client.post(
                "/admin/kasir",
                json={
                    "full_name": "Kasir Baru",
                    "email": "cashier@example.test",
                    "password": "secret-password",
                },
            )

        self.assertEqual(response.status_code, 403)
        create.assert_not_called()

    def test_cashier_list_without_login_is_rejected(self):
        app.dependency_overrides.pop(require_admin, None)
        app.dependency_overrides.pop(get_authenticated_session, None)
        with patch("api.list_cashiers") as query:
            response = client.get("/admin/kasir")

        self.assertEqual(response.status_code, 401)
        query.assert_not_called()

    def test_admin_assistant_gets_ml_results_from_real_data_helpers(self):
        ai_response = MagicMock()
        ai_response.read.return_value = json.dumps({
            "message": {"content": "Data prediksi dan aturan belum cukup."}
        }).encode("utf-8")
        ai_context = MagicMock()
        ai_context.__enter__.return_value = ai_response
        with patch("api.get_ringkasan_penjualan", return_value={}), patch(
            "api.get_rentang_penjualan_hari",
            return_value=(datetime(2025, 1, 1), datetime(2025, 1, 8)),
        ), patch("api.get_ringkasan_omzet_7_hari", return_value={}), patch(
            "api.get_data_analisis_produk",
            return_value=[],
        ), patch("api.get_data_penjualan_produk", return_value=[]), patch(
            "api.get_products",
            return_value=[],
        ), patch("api.get_omzet_harian", return_value=[]), patch(
            "machine_learning.prediksi_produk.prediksi_semua_produk",
            return_value=[],
        ) as predictions, patch(
            "machine_learning.rekomendasi_produk.analisis_semua_rekomendasi",
            return_value={
                "hasil": [],
                "transaksi_dianalisis": 1,
                "pesan": "Minimal 3 transaksi diperlukan.",
            },
        ) as recommendations, patch(
            "api.urlopen",
            return_value=ai_context,
        ):
            response = client.post(
                "/assistant",
                json={"pertanyaan": "Tampilkan prediksi dan rekomendasi"},
            )

        self.assertEqual(response.status_code, 200)
        predictions.assert_called_once()
        recommendations.assert_called_once()

    def test_cashier_assistant_receives_only_own_transaction_context(self):
        cashier = SimpleNamespace(
            user=SimpleNamespace(user_id=11, role="cashier")
        )
        app.dependency_overrides[get_authenticated_session] = lambda: cashier
        ai_response = MagicMock()
        ai_response.read.return_value = json.dumps({
            "message": {"content": "Transaksi terakhir adalah #21."}
        }).encode("utf-8")
        ai_context = MagicMock()
        ai_context.__enter__.return_value = ai_response
        with patch(
            "api.get_products",
            return_value=[],
        ), patch(
            "api.get_riwayat_transaksi_user",
            return_value=[{
                "id": 21,
                "tanggal": "2025-01-01",
                "total": 2000,
                "uang_diterima": 3000,
                "kembalian": 1000,
                "nama": "Produk",
                "jumlah": 2,
                "subtotal": 2000,
            }],
        ) as history, patch(
            "api.urlopen",
            return_value=ai_context,
        ) as ollama:
            response = client.post(
                "/assistant",
                json={"pertanyaan": "Tampilkan riwayat transaksi saya"},
            )

        self.assertEqual(response.status_code, 200)
        history.assert_called_once_with(11)
        payload = json.loads(ollama.call_args.args[0].data.decode("utf-8"))
        prompt = payload["messages"][1]["content"]
        self.assertIn("riwayat_transaksi_kasir", prompt)
        self.assertIn('"id": 21', prompt)
        self.assertNotIn("total_omzet", prompt)


class TestDatabaseTargetAndAnalytics(unittest.TestCase):
    def test_application_database_rejects_non_target_without_connecting(self):
        with patch.dict(os.environ, {"DB_NAME": "db_kasir_test"}), patch(
            "database.mysql.connector.connect"
        ) as connect:
            with self.assertRaisesRegex(RuntimeError, "db_kasir"):
                database.get_connection()
        connect.assert_not_called()

    def test_analytics_uses_parameterized_period_and_actual_aggregates(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [
            {
                "jumlah_transaksi": 2,
                "total_omzet": 300,
                "rata_rata_transaksi": 150,
            },
            {
                "jumlah_transaksi": 1,
                "total_omzet": 100,
                "rata_rata_transaksi": 100,
            },
            {
                "jumlah_produk_aktif": 4,
                "jumlah_stok_rendah": 1,
            },
        ]
        cursor.fetchall.side_effect = [
            [{"id": 1, "nama": "Produk", "stok": 1}],
            [{"id": 1, "nama": "Produk", "stok": 10}],
            [{
                "id": 20,
                "tanggal": datetime(2025, 1, 3, 10, 0),
                "total": 300,
            }],
            [{"tanggal": "2025-01-03", "jumlah_transaksi": 2, "omzet": 300}],
            [{
                "produk_id": 1,
                "nama": "Produk",
                "total_terjual": 3,
                "total_pendapatan": 300,
            }],
        ]

        with patch("database.get_connection", return_value=connection):
            result = database.get_admin_analytics(
                datetime(2025, 1, 3).date(),
                datetime(2025, 1, 3).date(),
            )

        self.assertEqual(result["total_produk_terjual"], 3)
        self.assertEqual(result["perbandingan_periode"]["perubahan_omzet_persen"], 200)
        self.assertEqual(result["produk_stok_terendah"][0]["stok"], 1)
        self.assertEqual(result["produk_stok_tertinggi"][0]["stok"], 10)
        self.assertEqual(result["aktivitas_transaksi_terbaru"][0]["id"], 20)
        self.assertEqual(len(cursor.execute.call_args_list), 8)
        connection.close.assert_called_once()

    def test_admin_database_status_is_read_only_and_reports_missing_tables(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.side_effect = [
            {"database_name": "db_kasir"},
        ]
        cursor.fetchall.side_effect = [
            [
                {"table_name": "app_users"},
                {"table_name": "app_sessions"},
            ],
            [],
        ]

        with patch("database.get_connection", return_value=connection):
            status = database.get_admin_system_status()

        self.assertEqual(status["database_name"], "db_kasir")
        self.assertFalse(status["schema_complete"])
        self.assertIsNone(status["jumlah_produk_aktif"])
        self.assertIsNone(status["jumlah_transaksi"])
        self.assertTrue(status["tables"]["app_users"])
        self.assertFalse(status["tables"]["produk"])
        self.assertFalse(status["required_columns"]["app_users"])
        self.assertEqual(cursor.execute.call_count, 3)
        connection.commit.assert_not_called()
        connection.rollback.assert_not_called()
        connection.close.assert_called_once()

    def test_admin_database_status_reports_safe_live_counts(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        last_transaction = datetime(2025, 1, 3, 10, 0)
        cursor.fetchone.side_effect = [
            {"database_name": "db_kasir"},
            {"jumlah": 4},
            {"jumlah": 12, "terakhir": last_transaction},
        ]
        cursor.fetchall.side_effect = [
            [
                {"table_name": table_name}
                for table_name in (
                    "produk",
                    "transaksi",
                    "detail_transaksi",
                    "app_users",
                    "app_sessions",
                )
            ],
            [
                {"table_name": table_name, "column_name": column_name}
                for table_name, columns in {
                    "produk": ("id", "nama", "harga", "stok", "aktif"),
                    "transaksi": (
                        "id",
                        "tanggal",
                        "total",
                        "uang_diterima",
                        "kembalian",
                        "user_id",
                    ),
                    "detail_transaksi": (
                        "id",
                        "transaksi_id",
                        "produk_id",
                        "harga",
                        "jumlah",
                        "subtotal",
                    ),
                    "app_users": (
                        "id",
                        "full_name",
                        "email",
                        "password_hash",
                        "role",
                        "is_active",
                        "created_at",
                        "updated_at",
                    ),
                    "app_sessions": (
                        "token_hash",
                        "user_id",
                        "csrf_token_hash",
                        "created_at",
                        "expires_at",
                        "last_seen_at",
                        "revoked_at",
                    ),
                }.items()
                for column_name in columns
            ],
        ]

        with patch("database.get_connection", return_value=connection):
            status = database.get_admin_system_status()

        self.assertEqual(status["database_connection"], "connected")
        self.assertEqual(status["database_name"], "db_kasir")
        self.assertTrue(status["schema_complete"])
        self.assertEqual(status["jumlah_produk_aktif"], 4)
        self.assertEqual(status["jumlah_transaksi"], 12)
        self.assertEqual(status["transaksi_terakhir"], last_transaction)
        self.assertEqual(cursor.execute.call_count, 5)
        connection.commit.assert_not_called()
        connection.close.assert_called_once()

    def test_admin_database_status_rejects_unexpected_active_database(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {"database_name": "db_kasir_auth_test"}

        with patch("database.get_connection", return_value=connection):
            with self.assertRaises(database.AdminStatusUnavailable):
                database.get_admin_system_status()

        self.assertEqual(cursor.execute.call_count, 1)
        connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
