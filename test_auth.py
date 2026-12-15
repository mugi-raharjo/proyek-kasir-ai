import hashlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, Mock, call, patch

from fastapi.testclient import TestClient

from auth import (
    SESSION_COOKIE_NAME,
    AuthUser,
    DatabaseAuthRepository,
    PasswordHashFormatUnknown,
    StoredSession,
    create_login_session,
    get_auth_repository,
    hash_token,
)
from api import app
from password_hashing import hash_password, verify_password


class MockAuthRepository:
    def __init__(self):
        self.users_by_email = {
            "admin@example.test": AuthUser(
                1, "admin@example.test", "admin", True
            ),
            "customer@example.test": AuthUser(
                2, "customer@example.test", "customer", True
            ),
            "inactive@example.test": AuthUser(
                3, "inactive@example.test", "admin", False
            ),
            "cashier@example.test": AuthUser(
                4, "cashier@example.test", "cashier", True
            ),
        }
        self.users_by_id = {
            user.user_id: user for user in self.users_by_email.values()
        }
        self.passwords = {
            "admin@example.test": "admin-password",
            "customer@example.test": "customer-password",
            "inactive@example.test": "inactive-password",
            "cashier@example.test": "cashier-password",
        }
        self.sessions = {}
        self.revoked_sessions = []

    def authenticate_credentials(self, email, password):
        user = self.users_by_email.get(email)
        if user is None or self.passwords.get(email) != password:
            return None
        return user

    def create_session(
        self,
        user_id,
        session_hash,
        csrf_token_hash,
        expires_at,
    ):
        self.sessions[session_hash] = StoredSession(
            user_id=user_id,
            csrf_token_hash=csrf_token_hash,
            expires_at=expires_at,
        )

    def get_session(self, session_hash):
        return self.sessions.get(session_hash)

    def get_user(self, user_id):
        return self.users_by_id.get(user_id)

    def revoke_session(self, session_hash, revoked_at):
        session = self.sessions.get(session_hash)
        if session is not None:
            self.sessions[session_hash] = StoredSession(
                user_id=session.user_id,
                csrf_token_hash=session.csrf_token_hash,
                expires_at=session.expires_at,
                revoked_at=revoked_at,
            )
            self.revoked_sessions.append(session_hash)


class TestAuthSessionAPI(unittest.TestCase):
    def setUp(self):
        self.repository = MockAuthRepository()
        self.override_sebelumnya = app.dependency_overrides.get(
            get_auth_repository
        )
        app.dependency_overrides[get_auth_repository] = (
            lambda: self.repository
        )
        self.client = TestClient(app, base_url="https://testserver")

    def tearDown(self):
        if self.override_sebelumnya is None:
            app.dependency_overrides.pop(get_auth_repository, None)
        else:
            app.dependency_overrides[get_auth_repository] = (
                self.override_sebelumnya
            )

    def login(self, email="admin@example.test", password="admin-password"):
        return self.client.post(
            "/auth/login",
            json={"email": email, "password": password},
        )

    def csrf_header(self, response):
        return {"X-CSRF-Token": response.json()["csrf_token"]}

    def test_login_email_membuat_cookie_session_opaque_dan_token_csrf(self):
        response = self.login()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["role"], "admin")
        self.assertEqual(
            response.json()["user"]["email"],
            "admin@example.test",
        )
        self.assertIn("csrf_token", response.json())
        self.assertNotIn(
            self.client.cookies.get(SESSION_COOKIE_NAME),
            response.text,
        )

        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("secure", cookie)
        self.assertIn("samesite=strict", cookie)

        session_token = self.client.cookies.get(SESSION_COOKIE_NAME)
        session_hash = hash_token(session_token)
        self.assertEqual(
            hashlib.sha256(session_token.encode("utf-8")).digest(),
            session_hash,
        )
        self.assertEqual(len(session_hash), 32)
        self.assertIn(session_hash, self.repository.sessions)
        self.assertEqual(
            self.repository.sessions[session_hash].csrf_token_hash,
            hashlib.sha256(
                response.json()["csrf_token"].encode("utf-8")
            ).digest(),
        )
        self.assertEqual(response.headers["cache-control"], "no-store")

    def test_kredensial_invalid_customer_dan_akun_nonaktif_ditolak(self):
        kasus = (
            ("admin@example.test", "password-salah"),
            ("customer@example.test", "customer-password"),
            ("inactive@example.test", "inactive-password"),
        )
        for email, password in kasus:
            with self.subTest(email=email):
                self.client.cookies.clear()
                response = self.login(email, password)

                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    response.json()["detail"],
                    "Email atau password tidak valid.",
                )
                self.assertNotIn(password, response.text)

        self.assertEqual(self.repository.sessions, {})

    def test_login_kasir_membuat_sesi_dengan_role_cashier(self):
        response = self.client.post(
            "/auth/login",
            json={
                "email": "cashier@example.test",
                "password": "cashier-password",
                "role": "admin",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["role"], "cashier")
        self.assertEqual(
            self.client.get("/auth/me").json()["role"],
            "cashier",
        )
        self.assertEqual(
            self.client.get("/admin/status").status_code,
            403,
        )

    def test_kasir_dapat_melihat_katalog_dan_checkout_dengan_csrf(self):
        response_login = self.login(
            "cashier@example.test",
            "cashier-password",
        )
        produk = {
            "id": 8,
            "nama": "Produk uji",
            "harga": 1000,
            "stok": 2,
            "aktif": 1,
        }
        with patch("api.get_products", return_value=[produk]):
            response_katalog = self.client.get("/produk")
        self.assertEqual(response_katalog.status_code, 200)
        self.assertEqual(response_katalog.json(), [produk])

        payload = {
            "items": [{"produk_id": 8, "jumlah": 1}],
            "uang_dibayar": 1000,
        }
        with patch("api.get_product_by_id", return_value=produk), patch(
            "api.simpan_transaksi",
            return_value=99,
        ) as simpan_transaksi:
            response_tanpa_csrf = self.client.post(
                "/transaksi",
                json=payload,
            )
            response_checkout = self.client.post(
                "/transaksi",
                json=payload,
                headers=self.csrf_header(response_login),
            )

        self.assertEqual(response_tanpa_csrf.status_code, 403)
        self.assertEqual(response_checkout.status_code, 201)
        self.assertEqual(response_checkout.json()["transaksi_id"], 99)
        simpan_transaksi.assert_called_once()

    def test_admin_tidak_dapat_checkout_sebagai_kasir(self):
        response_login = self.login()
        with patch("api.get_product_by_id") as get_product:
            response = self.client.post(
                "/transaksi",
                json={
                    "items": [{"produk_id": 8, "jumlah": 1}],
                    "uang_dibayar": 1000,
                },
                headers=self.csrf_header(response_login),
            )

        self.assertEqual(response.status_code, 403)
        get_product.assert_not_called()

    def test_riwayat_kasir_dibatasi_ke_user_session(self):
        self.login(
            "cashier@example.test",
            "cashier-password",
        )
        with patch(
            "api.get_riwayat_transaksi_user",
            return_value=[],
        ) as history:
            response = self.client.get("/transaksi/milik-saya")
            response_admin_only = self.client.get("/transaksi")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])
        self.assertEqual(response_admin_only.status_code, 403)
        history.assert_called_once_with(4, None, None)

    def test_session_mengizinkan_admin_dan_menolak_customer_dari_admin(self):
        response_admin = self.login()
        self.assertEqual(response_admin.status_code, 200)
        status = {
            "database_connection": "connected",
            "database_name": "db_kasir",
            "tables": {
                "produk": True,
                "transaksi": True,
                "detail_transaksi": True,
                "app_users": True,
                "app_sessions": True,
            },
            "schema_complete": True,
            "jumlah_produk_aktif": 1,
            "jumlah_transaksi": 1,
            "transaksi_terakhir": None,
        }
        with patch("api.get_admin_system_status", return_value=status) as query:
            response_status = self.client.get("/admin/status")
        self.assertEqual(response_status.status_code, 200)
        query.assert_called_once()

        self.client.cookies.clear()
        response_customer = self.login(
            "customer@example.test",
            "customer-password",
        )
        self.assertEqual(response_customer.status_code, 401)
        self.assertEqual(
            self.client.get("/admin/status").status_code,
            401,
        )

    def test_session_pelanggan_yang_sudah_ada_tidak_mengakses_admin(self):
        session_token = "customer-session-test-token"
        csrf_token = "customer-csrf-test-token"
        self.repository.create_session(
            user_id=2,
            session_hash=hash_token(session_token),
            csrf_token_hash=hash_token(csrf_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        self.client.cookies.set(
            SESSION_COOKIE_NAME,
            session_token,
            domain="testserver",
            path="/",
        )

        self.assertEqual(
            self.client.get("/admin/status").status_code,
            401,
        )

    def test_role_akun_dibaca_ulang_dan_customer_langsung_ditolak(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)

        self.repository.users_by_id[1] = AuthUser(
            1,
            "admin@example.test",
            "customer",
            True,
        )
        self.assertEqual(
            self.client.get("/admin/status").status_code,
            401,
        )

    def test_mutasi_admin_mewajibkan_token_csrf(self):
        response_login = self.login()
        payload = {"nama": "Produk", "harga": 1000, "stok": 1}

        with patch("api.simpan_produk", return_value=8) as simpan, patch(
            "api.get_product_by_id",
            return_value={
                "id": 8,
                "nama": "Produk",
                "harga": 1000,
                "stok": 1,
                "aktif": 1,
            },
        ):
            tanpa_csrf = self.client.post("/produk", json=payload)
            csrf_salah = self.client.post(
                "/produk",
                json=payload,
                headers={"X-CSRF-Token": "token-yang-salah"},
            )
            dengan_csrf = self.client.post(
                "/produk",
                json=payload,
                headers=self.csrf_header(response_login),
            )

        self.assertEqual(tanpa_csrf.status_code, 403)
        self.assertEqual(csrf_salah.status_code, 403)
        self.assertEqual(dengan_csrf.status_code, 201)
        simpan.assert_called_once()

    def test_assistant_mewajibkan_token_csrf(self):
        self.login("cashier@example.test", "cashier-password")

        with patch("api.get_products") as get_products, patch(
            "api.urlopen"
        ) as ollama:
            response = self.client.post(
                "/assistant",
                json={"pertanyaan": "Apakah produk tersedia?"},
            )

        self.assertEqual(response.status_code, 403)
        get_products.assert_not_called()
        ollama.assert_not_called()

    def test_session_expired_ditolak(self):
        self.login()
        session_hash = hash_token(
            self.client.cookies.get(SESSION_COOKIE_NAME)
        )
        session = self.repository.sessions[session_hash]
        self.repository.sessions[session_hash] = StoredSession(
            user_id=session.user_id,
            csrf_token_hash=session.csrf_token_hash,
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
        )

        self.assertEqual(
            self.client.get("/admin/status").status_code,
            401,
        )

    def test_logout_mencabut_session(self):
        login = self.login()
        session_hash = hash_token(
            self.client.cookies.get(SESSION_COOKIE_NAME)
        )
        response = self.client.post(
            "/auth/logout",
            headers=self.csrf_header(login),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(session_hash, self.repository.revoked_sessions)
        self.assertEqual(
            self.client.get("/admin/status").status_code,
            401,
        )


class TestAuthStorageFailClosed(unittest.TestCase):
    def test_login_gagal_tertutup_jika_penyimpanan_tidak_tersedia(self):
        with patch(
            "auth.DatabaseAuthRepository._default_connection_factory",
            side_effect=RuntimeError("mock database unavailable"),
        ) as connection_factory:
            response = TestClient(
                app,
                base_url="https://testserver",
            ).post(
                "/auth/login",
                json={
                    "email": "admin@example.test",
                    "password": "do-not-echo-this-password",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("do-not-echo-this-password", response.text)
        connection_factory.assert_called_once()


class TestArgon2DatabaseLogin(unittest.TestCase):
    email = "admin@example.test"
    password = "synthetic-login-password"

    @classmethod
    def setUpClass(cls):
        cls.encoded_hash = hash_password(cls.password)

    def _row(self, **overrides):
        row = {
            "id": 7,
            "email": self.email,
            "password_hash": self.encoded_hash,
            "role": "admin",
            "is_active": 1,
        }
        row.update(overrides)
        return row

    def _attempt_login(self, row, password=None):
        connection = MagicMock()
        connection.cursor.return_value.fetchone.return_value = row
        connection_factory = Mock(return_value=connection)
        repository = DatabaseAuthRepository(
            connection_factory=connection_factory,
            password_verifier=verify_password,
        )

        result = create_login_session(
            repository,
            self.email,
            self.password if password is None else password,
        )

        return result, connection, connection_factory

    def _assert_rejected_without_session(self, row, password=None):
        result, connection, connection_factory = self._attempt_login(
            row,
            password,
        )

        self.assertIsNone(result)
        connection_factory.assert_called_once()
        connection.commit.assert_not_called()
        statements = [
            call.args[0]
            for call in connection.cursor.return_value.execute.call_args_list
        ]
        self.assertFalse(
            any("INSERT INTO app_sessions" in statement for statement in statements)
        )

    def test_repository_default_menggunakan_verifier_argon2id(self):
        connection = MagicMock()
        connection.cursor.return_value.fetchone.return_value = self._row()
        with patch(
            "auth.DatabaseAuthRepository._default_connection_factory",
            return_value=connection,
        ) as connection_factory:
            repository = get_auth_repository()
            user = repository.authenticate_credentials(
                self.email,
                self.password,
            )

        self.assertIsNotNone(user)
        self.assertEqual(user.role, "admin")
        connection_factory.assert_called_once()

    def test_login_berhasil_dengan_hash_argon2id_dummy(self):
        read_connection = MagicMock()
        read_connection.cursor.return_value.fetchone.return_value = self._row()
        session_connection = MagicMock()
        connection_factory = Mock(
            side_effect=[read_connection, session_connection]
        )
        repository = DatabaseAuthRepository(
            connection_factory=connection_factory,
            password_verifier=verify_password,
        )

        result = create_login_session(repository, self.email, self.password)

        if result is None:
            self.fail("Login Argon2id dummy yang valid harus berhasil.")
        self.assertEqual(result.user.role, "admin")
        connection_factory.assert_has_calls([call(), call()])
        session_query = (
            session_connection.cursor.return_value.execute.call_args.args[0]
        )
        self.assertIn("INSERT INTO app_sessions", session_query)
        session_connection.commit.assert_called_once()

    def test_login_gagal_untuk_password_salah_tanpa_membuat_sesi(self):
        self._assert_rejected_without_session(
            self._row(),
            "synthetic-wrong-password",
        )

    def test_login_gagal_untuk_hash_lama_atau_tidak_dikenal(self):
        for encoded_hash in (
            "legacy-dummy-format",
            "$2b$dummy-old-format",
        ):
            with self.subTest(hash_format="unsupported"):
                self._assert_rejected_without_session(
                    self._row(password_hash=encoded_hash)
                )

    def test_login_gagal_untuk_hash_argon2id_rusak(self):
        self._assert_rejected_without_session(
            self._row(password_hash="$argon2id$broken"),
        )

    def test_login_gagal_untuk_akun_tidak_aktif(self):
        self._assert_rejected_without_session(self._row(is_active=0))

    def test_login_gagal_untuk_role_customer_tanpa_membuat_sesi(self):
        self._assert_rejected_without_session(self._row(role="customer"))


class TestDatabaseAuthRepository(unittest.TestCase):
    def test_hash_password_belum_diketahui_gagal_sebelum_koneksi(self):
        connection_factory = Mock()
        repository = DatabaseAuthRepository(
            connection_factory=connection_factory,
        )

        with self.assertRaises(PasswordHashFormatUnknown):
            repository.authenticate_credentials(
                "admin@example.test",
                "password-uji",
            )

        connection_factory.assert_not_called()

    def test_login_menggunakan_email_dan_verifier_yang_diinjeksi(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {
            "id": 7,
            "email": "admin@example.test",
            "password_hash": "format-mock",
            "role": "admin",
            "is_active": 1,
        }
        verifier = Mock(return_value=True)
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
            password_verifier=verifier,
        )

        user = repository.authenticate_credentials(
            "admin@example.test",
            "password-uji",
        )

        self.assertEqual(user.email, "admin@example.test")
        self.assertEqual(user.role, "admin")
        self.assertIn("WHERE email = %s", cursor.execute.call_args.args[0])
        self.assertEqual(
            cursor.execute.call_args.args[1],
            ("admin@example.test",),
        )
        verifier.assert_called_once_with("password-uji", "format-mock")
        connection.close.assert_called_once()

    def test_hash_dummy_dengan_verifier_menolak_password_tidak_cocok(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {
            "id": 7,
            "email": "admin@example.test",
            "password_hash": "dummy-format$not-a-real-hash",
            "role": "admin",
            "is_active": 1,
        }
        verifier = Mock(return_value=False)
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
            password_verifier=verifier,
        )

        user = repository.authenticate_credentials(
            "admin@example.test",
            "password-uji",
        )

        self.assertIsNone(user)
        verifier.assert_called_once_with(
            "password-uji",
            "dummy-format$not-a-real-hash",
        )

    def test_format_hash_dummy_tidak_dikenal_gagal_tertutup(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchone.return_value = {
            "id": 7,
            "email": "admin@example.test",
            "password_hash": "dummy-format$unrecognized",
            "role": "admin",
            "is_active": 1,
        }
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
            password_verifier=lambda _password, _stored: None,
        )

        with self.assertRaises(PasswordHashFormatUnknown):
            repository.authenticate_credentials(
                "admin@example.test",
                "password-uji",
            )

    def test_hash_session_dan_csrf_dikirim_sebagai_binary_32(self):
        connection = MagicMock()
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
            password_verifier=lambda _password, _stored: True,
        )
        token_hash = b"s" * 32
        csrf_hash = b"c" * 32
        expiry = datetime.now(timezone.utc) + timedelta(hours=1)

        repository.create_session(7, token_hash, csrf_hash, expiry)

        query, parameters = connection.cursor.return_value.execute.call_args.args
        self.assertIn("INSERT INTO app_sessions", query)
        self.assertEqual(parameters[0], token_hash)
        self.assertEqual(parameters[2], csrf_hash)
        self.assertIsInstance(parameters[0], bytes)
        self.assertIsInstance(parameters[2], bytes)
        self.assertEqual(len(parameters[0]), 32)
        self.assertEqual(len(parameters[2]), 32)
        connection.commit.assert_called_once()

    def test_session_aktif_memperbarui_last_seen_dan_normalisasi_utc(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.rowcount = 1
        cursor.fetchone.return_value = {
            "user_id": 7,
            "csrf_token_hash": b"c" * 32,
            "expires_at": (
                datetime.now(timezone.utc) + timedelta(hours=1)
            ).replace(tzinfo=None),
            "revoked_at": None,
        }
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
        )

        session = repository.get_session(b"s" * 32)

        self.assertEqual(session.user_id, 7)
        self.assertIsNotNone(session.expires_at.utcoffset())
        query_update = cursor.execute.call_args_list[0].args[0]
        self.assertIn("revoked_at IS NULL", query_update)
        self.assertIn("expires_at > UTC_TIMESTAMP(6)", query_update)
        self.assertIn("last_seen_at = UTC_TIMESTAMP(6)", query_update)
        connection.commit.assert_called_once()

    def test_session_nonaktif_dan_expired_tidak_diterima(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.rowcount = 0
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
        )

        session = repository.get_session(b"s" * 32)

        self.assertIsNone(session)
        self.assertEqual(cursor.execute.call_count, 1)
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_logout_mencabut_sesi_dengan_hash_binary(self):
        connection = MagicMock()
        repository = DatabaseAuthRepository(
            connection_factory=lambda: connection,
        )

        repository.revoke_session(
            b"s" * 32,
            datetime.now(timezone.utc),
        )

        query, parameters = connection.cursor.return_value.execute.call_args.args
        self.assertIn("UPDATE app_sessions", query)
        self.assertIn("revoked_at IS NULL", query)
        self.assertEqual(parameters[1], b"s" * 32)
        connection.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
