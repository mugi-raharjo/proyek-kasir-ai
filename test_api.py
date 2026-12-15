import json
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from urllib.error import URLError
from unittest.mock import DEFAULT, MagicMock, call, patch
from fastapi.testclient import TestClient

import database

from api import (
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT_SECONDS,
    app,
    _meminta_unit_terjual,
    get_authenticated_session,
    require_admin,
    require_admin_mutation,
    require_cashier_mutation,
    require_csrf_token,
)

client = TestClient(app)


def bersihkan_data_uji(produk_id=None, transaksi_id=None):
    koneksi = database.get_test_connection()
    cursor = None

    try:
        cursor = koneksi.cursor()
        if transaksi_id is not None:
            cursor.execute(
                "DELETE FROM detail_transaksi WHERE transaksi_id = %s",
                (transaksi_id,)
            )
            cursor.execute(
                "DELETE FROM transaksi WHERE id = %s",
                (transaksi_id,)
            )
        if produk_id is not None:
            cursor.execute(
                "DELETE FROM produk WHERE id = %s",
                (produk_id,)
            )
        koneksi.commit()
    except Exception:
        koneksi.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            koneksi.close()


def post_assistant_with_mocks(pertanyaan, *, riwayat=None, **hasil_query):
    hasil_default = {
        "get_ringkasan_penjualan": {
            "jumlah_transaksi": 0,
            "total_omzet": 0
        },
        "get_ringkasan_omzet_7_hari": {
            "jumlah_transaksi": 0,
            "total_omzet": 0
        },
        "get_rentang_penjualan_hari": (None, None),
        "get_data_analisis_produk": [],
        "get_data_penjualan_produk": [],
        "get_products": [],
        "get_omzet_harian": [],
        "urlopen": None
    }
    hasil_default.update(hasil_query)

    override_sebelumnya = app.dependency_overrides.get(
        get_authenticated_session
    )
    override_csrf_sebelumnya = app.dependency_overrides.get(
        require_csrf_token
    )
    app.dependency_overrides[get_authenticated_session] = lambda: (
        SimpleNamespace(user=SimpleNamespace(role="admin"))
    )
    app.dependency_overrides[require_csrf_token] = lambda: None
    try:
        with patch.multiple(
            "api",
            **{nama: DEFAULT for nama in hasil_default}
        ) as mocks:
            for nama, hasil in hasil_default.items():
                mocks[nama].return_value = hasil
            if hasil_default["urlopen"] is None:
                mocks["urlopen"].side_effect = AssertionError(
                    "Pertanyaan angka deterministik tidak boleh memanggil Ollama."
                )
            elif isinstance(hasil_default["urlopen"], BaseException):
                mocks["urlopen"].side_effect = hasil_default["urlopen"]
            payload = {"pertanyaan": pertanyaan}
            if riwayat is not None:
                payload["riwayat"] = riwayat
            response = client.post("/assistant", json=payload)
    finally:
        if override_sebelumnya is None:
            app.dependency_overrides.pop(get_authenticated_session, None)
        else:
            app.dependency_overrides[get_authenticated_session] = (
                override_sebelumnya
            )
        if override_csrf_sebelumnya is None:
            app.dependency_overrides.pop(require_csrf_token, None)
        else:
            app.dependency_overrides[require_csrf_token] = (
                override_csrf_sebelumnya
            )

    return response, mocks


def post_assistant_with_context(pertanyaan, *, riwayat=None, **hasil_query):
    respons_ollama = MagicMock()
    respons_ollama.read.return_value = json.dumps({
        "message": {"content": "Jawaban mock."}
    }).encode("utf-8")
    context_ollama = MagicMock()
    context_ollama.__enter__.return_value = respons_ollama

    response, mocks = post_assistant_with_mocks(
        pertanyaan,
        riwayat=riwayat,
        urlopen=context_ollama,
        **hasil_query
    )
    payload = json.loads(
        mocks["urlopen"].call_args.args[0].data.decode("utf-8")
    )
    konteks = json.loads(
        payload["messages"][-1]["content"].split(
            "Berikut data penjualan dari database:\n", 1
        )[1].split("\n\nPertanyaan pengguna:", 1)[0]
    )
    return response, mocks, konteks, payload


class TestAdminEndpointsFailClosed(unittest.TestCase):

    def test_endpoint_admin_ditolak_tanpa_memanggil_fungsi_database(self):
        kasus_endpoint = (
            ("GET", "/admin/status", None),
            ("GET", "/admin/produk", None),
            ("GET", "/admin/dashboard", None),
            ("GET", "/admin/analisis", None),
            ("GET", "/admin/pengguna", None),
            ("POST", "/admin/pengguna", {"email": "cashier@example.test", "password": "secret", "role": "cashier"}),
            ("PATCH", "/admin/pengguna/1/status", {"is_active": False}),
            ("POST", "/admin/pengguna/1/reset-password", {"password": "secret"}),
            ("GET", "/admin/prediksi", None),
            ("POST", "/admin/rekomendasi", {"nama_produk": "Pensil"}),
            ("GET", "/produk", None),
            ("GET", "/produk/1", None),
            ("POST", "/produk", {"nama": "Produk uji", "harga": 1000, "stok": 1}),
            ("PUT", "/produk/1", {"nama": "Produk uji", "harga": 1000, "stok": 1}),
            ("DELETE", "/produk/1", None),
            (
                "POST",
                "/produk/1/stok",
                {"operasi": "tambah", "jumlah": 1},
            ),
            (
                "POST",
                "/transaksi",
                {
                    "items": [{"produk_id": 1, "jumlah": 1}],
                    "uang_dibayar": 1000,
                },
            ),
            ("POST", "/assistant", {"pertanyaan": "Tanya AI"}),
            ("GET", "/transaksi", None),
            ("GET", "/transaksi/1", None),
            ("PATCH", "/admin/produk/1/status?aktif=true", None),
        )
        fungsi_database = (
            "get_products",
            "get_all_products",
            "get_admin_analytics",
            "get_product_by_id",
            "simpan_produk",
            "update_produk",
            "ubah_stok_produk",
            "hapus_atau_nonaktifkan_produk",
            "get_riwayat_transaksi",
            "get_detail_transaksi",
            "simpan_transaksi",
            "get_ringkasan_penjualan",
            "get_data_analisis_produk",
            "get_omzet_harian",
        )

        for metode, path, payload in kasus_endpoint:
            with self.subTest(metode=metode, path=path):
                with patch.multiple(
                    "api",
                    **{nama: DEFAULT for nama in fungsi_database}
                ) as mocks:
                    response = client.request(
                        metode,
                        path,
                        json=payload
                    )

                self.assertEqual(response.status_code, 401)
                self.assertIn(
                    "Autentikasi diperlukan",
                    response.json()["detail"]
                )
                for nama in fungsi_database:
                    mocks[nama].assert_not_called()

class TestAdminProdukDenganOtorisasi(unittest.TestCase):
    def setUp(self):
        self.overrides_sebelumnya = {
            dependency: app.dependency_overrides.get(dependency)
            for dependency in (
                require_admin,
                require_admin_mutation,
                get_authenticated_session,
            )
        }
        app.dependency_overrides[require_admin] = lambda: None
        app.dependency_overrides[require_admin_mutation] = lambda: None
        app.dependency_overrides[get_authenticated_session] = lambda: (
            SimpleNamespace(user=SimpleNamespace(role="admin"))
        )

    def tearDown(self):
        for dependency, override in self.overrides_sebelumnya.items():
            if override is None:
                app.dependency_overrides.pop(dependency, None)
            else:
                app.dependency_overrides[dependency] = override

    def test_analisis_admin_mengembalikan_data_database(self):
        analysis = {
            "jumlah_transaksi": 2,
            "total_omzet": 3000,
            "rata_rata_transaksi": 1500,
            "jumlah_produk_aktif": 1,
            "jumlah_stok_rendah": 0,
            "total_produk_terjual": 3,
            "produk_terlaris": [{"nama": "Pensil", "total_terjual": 3}],
            "pendapatan_per_produk": [],
            "tren_harian": [{"tanggal": "2026-12-14", "omzet": 3000}],
        }
        with patch(
            "api.get_admin_analytics",
            return_value=analysis,
        ) as get_analysis:
            response = client.get("/admin/analisis")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["ringkasan"]["total_omzet"], 3000)
        self.assertEqual(response.json()["produk"][0]["nama"], "Pensil")
        get_analysis.assert_called_once_with(None, None)

    def test_prediksi_admin_memanggil_model_yang_ada(self):
        with patch(
            "machine_learning.prediksi_produk.prediksi_semua_produk",
            return_value=[
                {
                    "produk_id": 8,
                    "nama_produk": "Pensil",
                    "prediksi_penjualan": 2,
                }
            ],
        ) as predict:
            response = client.get("/admin/prediksi")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertIn("Moving Average", response.json()["metode"])
        self.assertEqual(response.json()["hasil"][0]["prediksi_penjualan"], 2)
        predict.assert_called_once()

    def test_rekomendasi_admin_memanggil_apriori_dengan_produk(self):
        with patch(
            "machine_learning.rekomendasi_produk.analisis_rekomendasi",
            return_value={
                "hasil": [{
                    "produk": "Buku",
                    "antecedent": "Pensil",
                    "consequent": "Buku",
                    "support": 0.2,
                    "confidence": 0.5,
                    "lift": 1.4,
                }],
                "transaksi_dianalisis": 3,
                "pesan": "Rekomendasi dihitung dari transaksi aktual.",
            },
        ) as recommend:
            response = client.post(
                "/admin/rekomendasi",
                json={"nama_produk": " Pensil "},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json()["hasil"][0]["produk"], "Buku")
        recommend.assert_called_once_with("Pensil")

    def test_status_admin_mengizinkan_kontrol_saat_dependency_lulus(self):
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
            "jumlah_produk_aktif": 2,
            "jumlah_transaksi": 8,
            "transaksi_terakhir": "2025-01-03T10:00:00",
        }
        with patch("api.get_admin_system_status", return_value=status):
            response = client.get("/admin/status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database_name"], "db_kasir")
        self.assertEqual(response.json()["jumlah_transaksi"], 8)
        self.assertTrue(response.json()["mutasi_produk_diizinkan"])

    def test_tambah_produk_menyimpan_dan_mengembalikan_data(self):
        produk_baru = {
            "id": 8,
            "nama": "Produk Baru",
            "harga": 12000,
            "stok": 4,
            "aktif": 1,
        }
        with patch("api.simpan_produk", return_value=8) as simpan, patch(
            "api.get_product_by_id",
            return_value=produk_baru
        ):
            response = client.post(
                "/produk",
                json={
                    "nama": " Produk Baru ",
                    "harga": 12000,
                    "stok": 4,
                },
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["data"], produk_baru)
        simpan.assert_called_once_with("Produk Baru", 12000, 4)

    def test_tambah_produk_menolak_harga_nol(self):
        with patch("api.simpan_produk") as simpan:
            response = client.post(
                "/produk",
                json={"nama": "Produk Baru", "harga": 0, "stok": 1},
            )

        self.assertEqual(response.status_code, 422)
        simpan.assert_not_called()

    def test_edit_produk_hanya_mengubah_nama_dan_harga(self):
        produk_diperbarui = {
            "id": 8,
            "nama": "Nama Baru",
            "harga": 15000,
            "stok": 4,
            "aktif": 1,
        }
        with patch("api.update_produk", return_value=True) as update, patch(
            "api.get_product_by_id",
            return_value=produk_diperbarui
        ):
            response = client.put(
                "/produk/8",
                json={"nama": "Nama Baru", "harga": 15000},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["stok"], 4)
        update.assert_called_once_with(8, "Nama Baru", 15000)

    def test_penambahan_dan_pengurangan_stok(self):
        kasus = (
            ("tambah", 3, 10),
            ("kurangi", 3, 4),
        )

        for operasi, jumlah, stok_baru in kasus:
            with self.subTest(operasi=operasi):
                with patch(
                    "api.ubah_stok_produk",
                    return_value=stok_baru
                ) as ubah_stok:
                    response = client.post(
                        "/produk/8/stok",
                        json={"operasi": operasi, "jumlah": jumlah},
                    )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["data"]["stok"], stok_baru)
                ubah_stok.assert_called_once_with(8, jumlah, operasi)

    def test_perubahan_stok_negatif_dan_stok_tidak_mencukupi_ditolak(self):
        with patch("api.ubah_stok_produk") as ubah_stok:
            response_negatif = client.post(
                "/produk/8/stok",
                json={"operasi": "kurangi", "jumlah": -1},
            )

        self.assertEqual(response_negatif.status_code, 422)
        ubah_stok.assert_not_called()

        with patch(
            "api.ubah_stok_produk",
            side_effect=ValueError(
                "Jumlah pengurangan melebihi stok tersedia."
            )
        ) as ubah_stok:
            response_terlalu_besar = client.post(
                "/produk/8/stok",
                json={"operasi": "kurangi", "jumlah": 100},
            )

        self.assertEqual(response_terlalu_besar.status_code, 409)
        ubah_stok.assert_called_once_with(8, 100, "kurangi")

    def test_produk_dengan_riwayat_dinonaktifkan_dan_lainnya_dihapus(self):
        for aksi, pesan_aksi in (
            ("dinonaktifkan", "dinonaktifkan"),
            ("dihapus permanen", "dihapus permanen"),
        ):
            with self.subTest(aksi=aksi):
                with patch(
                    "api.hapus_atau_nonaktifkan_produk",
                    return_value=aksi
                ) as hapus:
                    response = client.delete("/produk/8")

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["aksi"], pesan_aksi)
                hapus.assert_called_once_with(8)


class TestTransaksiDatabaseAdmin(unittest.TestCase):

    def test_checkout_menyimpan_id_kasir_dengan_parameterized_query(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.fetchone.return_value = (1000, 3, 1)
        cursor.lastrowid = 12
        cursor.rowcount = 1
        barang = [{
            "produk_id": 8,
            "nama": "Produk",
            "harga": 1000,
            "jumlah": 1,
            "subtotal": 1000,
        }]

        with patch("database.get_connection", return_value=koneksi):
            transaksi_id = database.simpan_transaksi(
                barang,
                1000,
                1000,
                0,
                kasir_user_id=44,
            )

        insert_call = cursor.execute.call_args_list[1]
        self.assertIn("user_id", insert_call.args[0])
        self.assertEqual(insert_call.args[1], (44, 1000, 1000, 0))
        self.assertEqual(transaksi_id, 12)
        koneksi.commit.assert_called_once()

    def test_id_kasir_tidak_valid_ditolak_sebelum_koneksi(self):
        with patch("database.get_connection") as get_connection:
            with self.assertRaisesRegex(ValueError, "ID kasir"):
                database.simpan_transaksi(
                    [{
                        "produk_id": 8,
                        "nama": "Produk",
                        "harga": 1000,
                        "jumlah": 1,
                        "subtotal": 1000,
                    }],
                    1000,
                    1000,
                    0,
                    kasir_user_id=0,
                )

        get_connection.assert_not_called()

    def test_tambah_produk_dicommit_dan_koneksi_ditutup(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.lastrowid = 12

        with patch("database.get_connection", return_value=koneksi):
            produk_id = database.tambah_produk("Produk Baru", 12000, 4)

        self.assertEqual(produk_id, 12)
        koneksi.commit.assert_called_once()
        koneksi.rollback.assert_not_called()
        cursor.close.assert_called_once()
        koneksi.close.assert_called_once()

    def test_tambah_produk_rollback_jika_insert_gagal(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.execute.side_effect = RuntimeError("insert gagal")

        with patch("database.get_connection", return_value=koneksi):
            with self.assertRaisesRegex(RuntimeError, "insert gagal"):
                database.tambah_produk("Produk Baru", 12000, 4)

        koneksi.rollback.assert_called_once()
        koneksi.commit.assert_not_called()
        cursor.close.assert_called_once()
        koneksi.close.assert_called_once()

    def test_update_produk_mengunci_baris_dan_commit(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.fetchone.return_value = (8,)

        with patch("database.get_connection", return_value=koneksi):
            berhasil = database.update_produk(8, "Nama Baru", 15000)

        self.assertTrue(berhasil)
        self.assertIn("FOR UPDATE", cursor.execute.call_args_list[0].args[0])
        koneksi.commit.assert_called_once()
        koneksi.rollback.assert_not_called()
        cursor.close.assert_called_once()
        koneksi.close.assert_called_once()

    def test_perubahan_stok_dikunci_dan_di_commit_dalam_satu_transaksi(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.fetchone.return_value = (7,)
        cursor.rowcount = 1

        with patch("database.get_connection", return_value=koneksi):
            stok_baru = database.ubah_stok_produk(8, 2, "kurangi")

        self.assertEqual(stok_baru, 5)
        self.assertEqual(cursor.execute.call_count, 2)
        self.assertIn("FOR UPDATE", cursor.execute.call_args_list[0].args[0])
        koneksi.commit.assert_called_once()
        koneksi.rollback.assert_not_called()
        cursor.close.assert_called_once()
        koneksi.close.assert_called_once()

    def test_pengurangan_melebihi_stok_rollback_tanpa_update(self):
        koneksi = MagicMock()
        cursor = koneksi.cursor.return_value
        cursor.fetchone.return_value = (2,)

        with patch("database.get_connection", return_value=koneksi):
            with self.assertRaisesRegex(ValueError, "melebihi stok"):
                database.ubah_stok_produk(8, 3, "kurangi")

        cursor.execute.assert_called_once()
        koneksi.rollback.assert_called_once()
        koneksi.commit.assert_not_called()

    def test_hapus_produk_dengan_atau_tanpa_riwayat_bertransaksi(self):
        for ada_riwayat, aksi, sql_mutasi in (
            (True, "dinonaktifkan", "UPDATE produk SET aktif = 0"),
            (False, "dihapus permanen", "DELETE FROM produk"),
        ):
            with self.subTest(ada_riwayat=ada_riwayat):
                koneksi = MagicMock()
                cursor = koneksi.cursor.return_value
                cursor.fetchone.side_effect = (
                    (8,),
                    (1,) if ada_riwayat else None,
                )
                cursor.rowcount = 1

                with patch("database.get_connection", return_value=koneksi):
                    hasil = database.hapus_atau_nonaktifkan_produk(8)

                self.assertEqual(hasil, aksi)
                sql_dijalankan = [
                    panggilan.args[0]
                    for panggilan in cursor.execute.call_args_list
                ]
                self.assertTrue(
                    any(sql_mutasi in perintah for perintah in sql_dijalankan)
                )
                koneksi.commit.assert_called_once()
                koneksi.rollback.assert_not_called()


@unittest.skip("Test lama ini memakai MySQL; gunakan suite mock untuk perubahan API.")
class TestProdukAPI(unittest.TestCase):

    def setUp(self):
        self.overrides_sebelumnya = {
            dependency: app.dependency_overrides.get(dependency)
            for dependency in (
                require_admin,
                require_admin_mutation,
                get_authenticated_session,
                require_cashier_mutation,
            )
        }
        app.dependency_overrides[require_admin] = lambda: None
        app.dependency_overrides[require_admin_mutation] = lambda: None
        app.dependency_overrides[get_authenticated_session] = lambda: (
            SimpleNamespace(user=SimpleNamespace(role="admin"))
        )
        app.dependency_overrides[require_cashier_mutation] = lambda: (
            SimpleNamespace(
                user=SimpleNamespace(user_id=101, role="cashier")
            )
        )

    def tearDown(self):
        for dependency, override in self.overrides_sebelumnya.items():
            if override is None:
                app.dependency_overrides.pop(dependency, None)
            else:
                app.dependency_overrides[dependency] = override

    def test_get_semua_produk(self):
        response = client.get("/produk")

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)

        produk = data[0]

        self.assertIn("id", produk)
        self.assertIn("nama", produk)
        self.assertIn("harga", produk)
        self.assertIn("stok", produk)

    def test_tambah_produk_harga_negatif(self):
        response = client.post(
            "/produk",
            json={
                "nama": "Produk Test",
                "harga": -10000,
                "stok": 5
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_tambah_produk_stok_negatif(self):
        response = client.post(
            "/produk",
            json={
                "nama": "Produk Test",
                "harga": 10000,
                "stok": -5
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_tambah_produk_nama_kosong(self):
        response = client.post(
            "/produk",
            json={
                "nama": "   ",
                "harga": 10000,
                "stok": 5
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_get_produk_tidak_ditemukan(self):
        response = client.get("/produk/99999")

        self.assertEqual(response.status_code, 404)

        data = response.json()

        self.assertEqual(
            data["detail"],
            "Produk tidak ditemukan"
        )

    def test_tambah_produk_berhasil(self):
        produk_id = None

        try:
            response = client.post(
                "/produk",
                json={
                    "nama": "Produk Testing Otomatis",
                    "harga": 10000,
                    "stok": 5
                }
            )

            if response.status_code == 201:
                data_response = response.json()
                data_produk = (
                    data_response.get("data")
                    if isinstance(data_response, dict)
                    else None
                )
                if isinstance(data_produk, dict):
                    id_produk = data_produk.get("id")
                    if (
                        isinstance(id_produk, int)
                        and not isinstance(id_produk, bool)
                        and id_produk > 0
                    ):
                        produk_id = id_produk
                        hasil = data_response

            self.assertEqual(response.status_code, 201)
            self.assertIsNotNone(produk_id)

            self.assertEqual(
                hasil["pesan"],
                "Produk berhasil ditambahkan"
            )

            self.assertEqual(
                hasil["data"]["nama"],
                "Produk Testing Otomatis"
            )

            self.assertEqual(
                hasil["data"]["harga"],
                10000
            )

            self.assertEqual(
                hasil["data"]["stok"],
                5
            )

        finally:
            bersihkan_data_uji(produk_id, None)

    def test_ubah_produk_berhasil(self):
        produk_id = None

        try:
            response_tambah = client.post(
                "/produk",
                json={
                    "nama": "Produk Sebelum Diubah",
                    "harga": 10000,
                    "stok": 5
                }
            )

            if response_tambah.status_code == 201:
                data_response = response_tambah.json()
                data_produk = (
                    data_response.get("data")
                    if isinstance(data_response, dict)
                    else None
                )
                if isinstance(data_produk, dict):
                    id_produk = data_produk.get("id")
                    if (
                        isinstance(id_produk, int)
                        and not isinstance(id_produk, bool)
                        and id_produk > 0
                    ):
                        produk_id = id_produk
                        hasil_tambah = data_response

            self.assertEqual(response_tambah.status_code, 201)
            self.assertIsNotNone(produk_id)

            response_ubah = client.put(
                f"/produk/{produk_id}",
                json={
                    "nama": "Produk Setelah Diubah",
                    "harga": 15000
                }
            )

            self.assertEqual(response_ubah.status_code, 200)

            hasil_ubah = response_ubah.json()

            self.assertEqual(
                hasil_ubah["pesan"],
                "Produk berhasil diperbarui"
            )

            self.assertEqual(
                hasil_ubah["data"]["nama"],
                "Produk Setelah Diubah"
            )

            self.assertEqual(
                hasil_ubah["data"]["harga"],
                15000
            )

            self.assertEqual(
                hasil_ubah["data"]["stok"],
                5
            )

        finally:
            bersihkan_data_uji(produk_id, None)

    def test_ubah_produk_tidak_ditemukan(self):
        response = client.put(
            "/produk/99999",
            json={
                "nama": "Produk Test",
                "harga": 10000
            }
        )

        self.assertEqual(response.status_code, 404)

        data = response.json()

        self.assertEqual(
            data["detail"],
            "Produk tidak ditemukan"
        )

    def test_ubah_produk_harga_negatif(self):
        response = client.put(
            "/produk/1",
            json={
                "nama": "Buku",
                "harga": -10000
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_ubah_produk_stok_negatif(self):
        response = client.post(
            "/produk/1/stok",
            json={"operasi": "kurangi", "jumlah": -5}
        )

        self.assertEqual(response.status_code, 422)

    def test_ubah_produk_nama_kosong(self):
        response = client.put(
            "/produk/1",
            json={
                "nama": "   ",
                "harga": 10000
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_hapus_produk_tidak_ditemukan(self):
        response = client.delete("/produk/999999")

        self.assertEqual(response.status_code, 404)

    def test_hapus_produk_berhasil(self):
        produk_id = None
        try:
            response_tambah = client.post(
                "/produk",
                json={
                    "nama": "Produk Test Hapus",
                    "harga": 5000,
                    "stok": 10
                }
            )

            if response_tambah.status_code == 201:
                data_tambah = response_tambah.json()
                data_produk = (
                    data_tambah.get("data")
                    if isinstance(data_tambah, dict)
                    else None
                )
                if isinstance(data_produk, dict):
                    id_produk = data_produk.get("id")
                    if (
                        isinstance(id_produk, int)
                        and not isinstance(id_produk, bool)
                        and id_produk > 0
                    ):
                        produk_id = id_produk

            self.assertEqual(response_tambah.status_code, 201)
            self.assertIsNotNone(produk_id)

            response_hapus = client.delete(f"/produk/{produk_id}")

            self.assertEqual(response_hapus.status_code, 200)
        finally:
            bersihkan_data_uji(produk_id, None)

    def test_hapus_produk_yang_memiliki_transaksi(self):
        produk_id = None
        transaksi_id = None
        try:
            response_tambah = client.post(
                "/produk",
                json={
                    "nama": "Produk Test Nonaktif",
                    "harga": 5000,
                    "stok": 10
                }
            )

            if response_tambah.status_code == 201:
                data_tambah = response_tambah.json()
                data_produk = (
                    data_tambah.get("data")
                    if isinstance(data_tambah, dict)
                    else None
                )
                if isinstance(data_produk, dict):
                    id_produk = data_produk.get("id")
                    if (
                        isinstance(id_produk, int)
                        and not isinstance(id_produk, bool)
                        and id_produk > 0
                    ):
                        produk_id = id_produk

            self.assertEqual(response_tambah.status_code, 201)
            self.assertIsNotNone(produk_id)

            response_transaksi = client.post(
                "/transaksi",
                json={
                    "items": [
                        {
                            "produk_id": produk_id,
                            "jumlah": 1
                        }
                    ],
                    "uang_dibayar": 5000
                }
            )

            if response_transaksi.status_code == 201:
                data_transaksi = response_transaksi.json()
                if isinstance(data_transaksi, dict):
                    id_transaksi = data_transaksi.get("transaksi_id")
                    if (
                        isinstance(id_transaksi, int)
                        and not isinstance(id_transaksi, bool)
                        and id_transaksi > 0
                    ):
                        transaksi_id = id_transaksi

            self.assertEqual(response_transaksi.status_code, 201)
            self.assertIsNotNone(transaksi_id)

            response_hapus = client.delete(f"/produk/{produk_id}")

            self.assertEqual(response_hapus.status_code, 200)
            self.assertEqual(response_hapus.json()["aksi"], "dinonaktifkan")

            response_produk = client.get(f"/produk/{produk_id}")

            self.assertEqual(response_produk.status_code, 200)
            self.assertEqual(response_produk.json()["aktif"], 0)
        finally:
            bersihkan_data_uji(produk_id, transaksi_id)


class TestAssistantAPI(unittest.TestCase):

    def test_stok_rendah_menggunakan_batas_dashboard_lima_unit(self):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang stoknya rendah?",
            get_products=[
                {"id": 1, "nama": "Buku", "stok": 5},
                {"id": 2, "nama": "Pensil", "stok": 4},
                {"id": 3, "nama": "Tas", "stok": 10},
                {"id": 4, "nama": "Penggaris", "stok": 18},
            ],
        )

        self.assertEqual(response.status_code, 200)
        jawaban = response.json()["jawaban"]
        self.assertIn("5 unit atau kurang", jawaban)
        self.assertIn("Buku: 5 unit", jawaban)
        self.assertIn("Pensil: 4 unit", jawaban)
        self.assertNotIn("Tas", jawaban)
        self.assertNotIn("Penggaris", jawaban)
        mocks["get_products"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_stok_rendah_membedakan_katalog_produk_kosong(self):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang stoknya rendah?",
            get_products=[],
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Tidak ada produk aktif yang terdaftar.",
        )
        mocks["urlopen"].assert_not_called()

    def test_rata_rata_transaksi_sepanjang_waktu_diambil_dari_agregat(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa rata-rata transaksi sepanjang waktu?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 2,
                "total_omzet": 30001,
                "rata_rata_transaksi": 15000.5,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Rp15.000,50", response.json()["jawaban"])
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_rata_rata_transaksi_tujuh_hari_menggunakan_agregat_periode(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa rata-rata transaksi dalam tujuh hari terakhir?",
            get_ringkasan_omzet_7_hari={
                "jumlah_transaksi": 2,
                "total_omzet": 30001,
                "rata_rata_transaksi": 15000.5,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Rp15.000,50", response.json()["jawaban"])
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_konteks_percakapan_ai_dikirim_sebelum_pertanyaan_terbaru(self):
        riwayat = [
            {"role": "user", "content": "Bagaimana stok Buku?"},
            {"role": "assistant", "content": "Stok Buku saat ini 5 unit."},
        ]
        response, _, _, payload = post_assistant_with_context(
            "Apakah jumlah itu tergolong rendah?",
            riwayat=riwayat,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            payload["messages"][1:],
            [
                *riwayat,
                {
                    "role": "user",
                    "content": payload["messages"][-1]["content"],
                },
            ],
        )
        self.assertIn(
            "Apakah jumlah itu tergolong rendah?",
            payload["messages"][-1]["content"],
        )

    def test_konteks_ai_mencantumkan_acuan_dan_batas_7_hari_database(self):
        rentang = (
            datetime(2026, 12, 8, 13, 53),
            datetime(2026, 12, 15, 13, 53),
        )
        response, mocks, konteks, payload = post_assistant_with_context(
            "Jelaskan kondisi penjualan.",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 12,
                "total_omzet": 600000,
            },
            get_rentang_penjualan_hari=rentang,
            get_ringkasan_omzet_7_hari={
                "jumlah_transaksi": 2,
                "total_omzet": 50000,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(konteks["waktu_acuan_database"], str(rentang[1]))
        self.assertEqual(
            konteks["rentang_data_7_hari"],
            {
                "mulai_inklusif": str(rentang[0]),
                "akhir_eksklusif": str(rentang[1]),
                "zona_waktu": "waktu database",
            },
        )
        self.assertEqual(
            konteks["ringkasan_penjualan_sepanjang_waktu"]["total_omzet"],
            600000,
        )
        self.assertEqual(
            konteks["ringkasan_omzet_7_hari_terakhir"]["total_omzet"],
            50000,
        )
        self.assertIn(
            "jangan memakai angka atau klaim dari jawaban lama",
            payload["messages"][0]["content"],
        )
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once_with(rentang)

    def test_assistant_kasir_hanya_menerima_konteks_katalog(self):
        response_ai = MagicMock()
        response_ai.read.return_value = json.dumps({
            "message": {"content": "Produk tersedia."}
        }).encode("utf-8")
        context_ai = MagicMock()
        context_ai.__enter__.return_value = response_ai
        override_sebelumnya = app.dependency_overrides.get(
            get_authenticated_session
        )
        override_csrf_sebelumnya = app.dependency_overrides.get(
            require_csrf_token
        )
        app.dependency_overrides[get_authenticated_session] = lambda: (
            SimpleNamespace(
                user=SimpleNamespace(user_id=4, role="cashier")
            )
        )
        app.dependency_overrides[require_csrf_token] = lambda: None
        try:
            with patch(
                "api.get_products",
                return_value=[
                    {"nama": "Pensil", "harga": 1000, "stok": 4}
                ],
            ) as get_products, patch(
                "api.get_ringkasan_penjualan"
            ) as get_sales, patch(
                "api.urlopen",
                return_value=context_ai,
            ) as ollama:
                response = client.post(
                    "/assistant",
                    json={"pertanyaan": "Apakah pensil tersedia?"},
                )
        finally:
            if override_sebelumnya is None:
                app.dependency_overrides.pop(
                    get_authenticated_session,
                    None,
                )
            else:
                app.dependency_overrides[get_authenticated_session] = (
                    override_sebelumnya
                )
            if override_csrf_sebelumnya is None:
                app.dependency_overrides.pop(require_csrf_token, None)
            else:
                app.dependency_overrides[require_csrf_token] = (
                    override_csrf_sebelumnya
                )

        payload = json.loads(
            ollama.call_args.args[0].data.decode("utf-8")
        )
        konteks_kasir = payload["messages"][1]["content"]
        self.assertEqual(response.status_code, 200)
        self.assertIn("Pensil", konteks_kasir)
        self.assertNotIn("ringkasan_penjualan", konteks_kasir)
        self.assertNotIn("total_omzet", konteks_kasir)
        get_products.assert_called_once()
        get_sales.assert_not_called()

    def test_rentang_tujuh_hari_menggunakan_waktu_mysql(self):
        waktu_akhir = datetime(2026, 12, 10, 12, 30)
        cursor = MagicMock()
        cursor.fetchone.return_value = (waktu_akhir,)
        koneksi = MagicMock()
        koneksi.cursor.return_value = cursor

        with patch("database.get_connection", return_value=koneksi):
            waktu_awal, waktu_akhir_hasil = (
                database.get_rentang_penjualan_hari(7)
            )

        cursor.execute.assert_called_once_with("SELECT NOW()")
        self.assertEqual(waktu_akhir_hasil, waktu_akhir)
        self.assertEqual(waktu_awal, waktu_akhir - timedelta(days=7))
        cursor.close.assert_called_once()
        koneksi.close.assert_called_once()

    def test_dua_helper_memakai_batas_periode_yang_sama(self):
        rentang = (
            datetime(2026, 12, 3, 12, 30),
            datetime(2026, 12, 10, 12, 30)
        )
        cursor_omzet = MagicMock()
        cursor_omzet.fetchone.return_value = {
            "jumlah_transaksi": 2,
            "total_omzet": 30000
        }
        koneksi_omzet = MagicMock()
        koneksi_omzet.cursor.return_value = cursor_omzet

        cursor_produk = MagicMock()
        cursor_produk.fetchall.return_value = []
        koneksi_produk = MagicMock()
        koneksi_produk.cursor.return_value = cursor_produk

        with patch(
            "database.get_connection",
            side_effect=[koneksi_omzet, koneksi_produk]
        ):
            database.get_ringkasan_omzet_7_hari(rentang)
            database.get_data_penjualan_produk(
                7,
                rentang,
                termasuk_nonaktif=True
            )

        self.assertEqual(
            cursor_omzet.execute.call_args.args[1],
            rentang
        )
        self.assertIn(
            "AVG(total)",
            cursor_omzet.execute.call_args.args[0],
        )
        self.assertEqual(
            cursor_produk.execute.call_args.args[1],
            (*rentang, True)
        )
        query_produk = cursor_produk.execute.call_args.args[0]
        self.assertNotIn("produk.nama NOT LIKE", query_produk)

    def test_pemanggilan_lama_helper_tujuh_hari_tetap_didukung(self):
        rentang = (
            datetime(2026, 12, 3, 12, 30),
            datetime(2026, 12, 10, 12, 30)
        )
        koneksi_omzet = MagicMock()
        koneksi_omzet.cursor.return_value.fetchone.return_value = {}
        koneksi_produk = MagicMock()
        koneksi_produk.cursor.return_value.fetchall.return_value = []

        with (
            patch(
                "database.get_rentang_penjualan_hari",
                return_value=rentang
            ) as rentang_call,
            patch(
                "database.get_connection",
                side_effect=[koneksi_omzet, koneksi_produk]
            )
        ):
            database.get_ringkasan_omzet_7_hari()
            database.get_data_penjualan_produk(7)

        rentang_call.assert_has_calls([call(7), call(7)])

    def test_stok_produk_terlaris_menggunakan_stok_produk_aktif(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa stok produk terlaris?",
            get_data_analisis_produk=[
                {
                    "produk_id": 5,
                    "nama": "Tas",
                    "total_terjual": 30
                }
            ],
            get_products=[
                {"id": 5, "nama": "Tas", "stok": 4}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Tas", response.json()["jawaban"])
        self.assertIn("4 unit", response.json()["jawaban"])
        self.assertNotIn("30", response.json()["jawaban"])
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["get_products"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_dan_unit_produk_terlaris_memakai_dua_sumber_data(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa stok dan unit terjual produk terlaris?",
            get_data_analisis_produk=[
                {
                    "produk_id": 5,
                    "nama": "Tas",
                    "total_terjual": 30
                }
            ],
            get_products=[
                {"id": 5, "nama": "Tas", "stok": 4}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("30 unit terjual sepanjang waktu", response.json()["jawaban"])
        self.assertIn("stok terkini 4 unit", response.json()["jawaban"])
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["get_products"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_produk_terlaris_nonaktif_dinyatakan_tidak_tersedia(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa stok produk terlaris?",
            get_data_analisis_produk=[
                {
                    "produk_id": 5,
                    "nama": "Tas",
                    "total_terjual": 30
                }
            ],
            get_products=[]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("stok terkini tidak tersedia", response.json()["jawaban"])
        self.assertNotIn("30", response.json()["jawaban"])
        mocks["urlopen"].assert_not_called()

    def test_omset_dikenali_sebagai_alias_omzet(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa omset toko?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 2,
                "total_omzet": 250000
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Rp250.000", response.json()["jawaban"])
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_omzet_toko_tetap_menggunakan_ringkasan_seluruh_toko(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa omzet toko?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 4,
                "total_omzet": 365000
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Rp365.000", response.json()["jawaban"])
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["get_ringkasan_omzet_7_hari"].assert_not_called()
        mocks["get_data_analisis_produk"].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_jumlah_transaksi_dengan_filter_dinyatakan_belum_didukung(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa transaksi dengan omzet di atas Rp100.000?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("belum didukung", response.json()["jawaban"])
        mocks["get_ringkasan_penjualan"].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_pertanyaan_stok_biasa_tetap_menggunakan_handler_stok(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa total stok semua produk?",
            get_products=[
                {"id": 1, "nama": "Pensil", "stok": 8}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("8 unit", response.json()["jawaban"])
        mocks["get_products"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_terbanyak_tidak_memanggil_helper_omzet_atau_penjualan(self):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang memiliki stok terbanyak?",
            get_products=[
                {"id": 1, "nama": "Pensil", "stok": 8},
                {"id": 2, "nama": "Buku", "stok": 12}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Buku: 12 unit", response.json()["jawaban"])
        mocks["get_products"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_terendah_tidak_memanggil_helper_yang_tidak_diperlukan(self):
        response, mocks = post_assistant_with_mocks(
            "Tiga produk dengan stok paling sedikit?",
            get_products=[
                {"id": 1, "nama": "Pensil", "stok": 8},
                {"id": 2, "nama": "Buku", "stok": 2},
                {"id": 3, "nama": "Tas", "stok": 1},
                {"id": 4, "nama": "Penghapus", "stok": 4}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Tas: 1 unit", response.json()["jawaban"])
        mocks["get_products"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_dengan_periode_atau_filter_ditolak_sebelum_query(self):
        pertanyaan_tidak_didukung = (
            "Berapa stok terbanyak dalam 7 hari terakhir?",
            "Berapa total stok bulan ini?",
            "Produk apa yang stoknya paling sedikit berdasarkan kategori?",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_tidak_didukung:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn("belum didukung", response.json()["jawaban"])
                self.assertNotRegex(response.json()["jawaban"], r"\d")
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_guard_stok_tetap_berlaku_untuk_periode_tidak_didukung(self):
        pertanyaan_tidak_didukung = (
            "Jelaskan stok terbanyak dalam 7 hari terakhir.",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_tidak_didukung:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn("belum didukung", response.json()["jawaban"])
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_penjelasan_unit_produk_tertentu_diteruskan_ke_ollama(self):
        pertanyaan_konseptual = (
            "Jelaskan unit terjual Tas.",
            "Jelaskan stok dan unit terjual Tas.",
            "Analisis stok dan unit terjual Tas.",
        )

        for pertanyaan in pertanyaan_konseptual:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks, _, _ = post_assistant_with_context(
                    pertanyaan
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json()["jawaban"],
                    "Jawaban mock."
                )
                mocks["get_data_analisis_produk"].assert_called_once()
                mocks["get_products"].assert_called_once()
                mocks["urlopen"].assert_called_once()

    def test_periode_dan_filter_tidak_didukung_ditolak_sebelum_ollama(self):
        pertanyaan_tidak_didukung = (
            "Jelaskan omzet bulan ini.",
            "Analisis jumlah transaksi tahun ini.",
            "Bandingkan omzet 30 hari terakhir.",
            "Berapa stok produk dalam 30 hari terakhir?",
            "Berapa penjualan dalam 30 hari terakhir?",
            "Jelaskan penjualan berdasarkan kasir.",
            "Analisis omzet berdasarkan metode pembayaran.",
            "Analisis omzet metode pembayaran.",
            "Produk apa yang paling laris bulan ini?",
            "Jelaskan stok produk terlaris selama 30 hari terakhir.",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_tidak_didukung:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                jawaban = response.json()["jawaban"]
                self.assertIn("belum didukung", jawaban)
                self.assertNotRegex(jawaban, r"\d")
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_deteksi_unit_terjual_hanya_menganggap_permintaan_kuantitas(self):
        pertanyaan_kuantitas = (
            "Berapa unit terjual?",
            "Berapa unit yang terjual?",
            "Berapa jumlah produk terjual?",
            "Berapa banyak produk yang terjual?",
        )
        pertanyaan_bukan_unit = (
            "Jelaskan tren penjualan toko.",
            "Bagaimana cara meningkatkan penjualan?",
            "Apa penyebab penjualan menurun?",
            "Berapa penjualan produk?",
        )

        for pertanyaan in pertanyaan_kuantitas:
            with self.subTest(pertanyaan=pertanyaan):
                self.assertTrue(_meminta_unit_terjual(pertanyaan.lower()))

        for pertanyaan in pertanyaan_bukan_unit:
            with self.subTest(pertanyaan=pertanyaan):
                self.assertFalse(_meminta_unit_terjual(pertanyaan.lower()))

    def test_penjelasan_penjualan_umum_diteruskan_ke_ollama(self):
        pertanyaan_konseptual = (
            "Jelaskan tren penjualan toko.",
            "Bagaimana cara meningkatkan penjualan?",
            "Apa penyebab penjualan menurun?",
        )

        for pertanyaan in pertanyaan_konseptual:
            with self.subTest(pertanyaan=pertanyaan):
                respons_ollama = MagicMock()
                respons_ollama.read.return_value = json.dumps({
                    "message": {"content": "Penjelasan mock."}
                }).encode("utf-8")
                context_ollama = MagicMock()
                context_ollama.__enter__.return_value = respons_ollama

                response, mocks = post_assistant_with_mocks(
                    pertanyaan,
                    urlopen=context_ollama
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json()["jawaban"],
                    "Penjelasan mock."
                )
                mocks["urlopen"].assert_called_once()

    def test_pertanyaan_unit_terjual_menggunakan_handler_deterministik(self):
        pertanyaan_kuantitas = (
            "Berapa unit terjual?",
            "Berapa unit yang terjual?",
            "Berapa jumlah produk terjual?",
            "Berapa banyak produk yang terjual?",
        )
        helper_tidak_dipanggil = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_kuantitas:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(
                    pertanyaan,
                    get_data_analisis_produk=[
                        {"nama": "Pensil", "total_terjual": 30},
                        {"nama": "Buku", "total_terjual": 17},
                    ]
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json()["jawaban"],
                    "Total unit terjual sepanjang waktu adalah 47 unit."
                )
                mocks["get_data_analisis_produk"].assert_called_once()
                for nama_helper in helper_tidak_dipanggil:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_penjualan_produk_ambigu_diteruskan_ke_ollama(self):
        respons_ollama = MagicMock()
        respons_ollama.read.return_value = json.dumps({
            "message": {
                "content": (
                    "Mohon perjelas apakah yang dimaksud jumlah unit "
                    "atau nilai penjualan."
                )
            }
        }).encode("utf-8")
        context_ollama = MagicMock()
        context_ollama.__enter__.return_value = respons_ollama

        response, mocks = post_assistant_with_mocks(
            "Berapa penjualan produk?",
            urlopen=context_ollama
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Mohon perjelas", response.json()["jawaban"])
        mocks["urlopen"].assert_called_once()

    def test_unit_terjual_produk_tertentu_tidak_menggunakan_agregat(self):
        for pertanyaan in (
            "Berapa unit terjual Tas?",
            "Berapa penjualan produk Tas?",
        ):
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "produk tertentu belum didukung",
                    response.json()["jawaban"]
                )
                mocks["get_data_analisis_produk"].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_metode_perhitungan_konseptual_diteruskan_ke_ollama(self):
        respons_ollama = MagicMock()
        respons_ollama.read.return_value = json.dumps({
            "message": {"content": "Penjelasan mock."}
        }).encode("utf-8")
        context_ollama = MagicMock()
        context_ollama.__enter__.return_value = respons_ollama

        response, mocks = post_assistant_with_mocks(
            "Jelaskan metode perhitungan omzet.",
            urlopen=context_ollama
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jawaban"], "Penjelasan mock.")
        mocks["urlopen"].assert_called_once()

    def test_penjelasan_umum_tanpa_periode_filter_tetap_ke_ollama(self):
        respons_ollama = MagicMock()
        respons_ollama.read.return_value = json.dumps({
            "message": {"content": "Penjelasan mock."}
        }).encode("utf-8")
        context_ollama = MagicMock()
        context_ollama.__enter__.return_value = respons_ollama

        response, mocks = post_assistant_with_mocks(
            "Jelaskan perbedaan stok dan unit terjual.",
            urlopen=context_ollama
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jawaban"], "Penjelasan mock.")
        mocks["urlopen"].assert_called_once()
        mocks["get_rentang_penjualan_hari"].assert_called_once_with(7)

    def test_stok_dan_unit_terjual_menggunakan_sumber_masing_masing(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa total stok dan unit terjual?",
            get_products=[
                {"id": 1, "nama": "Pensil", "stok": 8},
                {"id": 2, "nama": "Buku", "stok": 3}
            ],
            get_data_analisis_produk=[
                {"nama": "Pensil", "total_terjual": 30},
                {"nama": "Buku", "total_terjual": 17}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Total stok produk aktif saat ini adalah 11 unit. "
            "Total unit terjual sepanjang waktu adalah 47 unit."
        )
        mocks["get_products"].assert_called_once()
        mocks["get_data_analisis_produk"].assert_called_once()
        for nama_helper in (
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_produk_tertentu_tidak_menggunakan_agregat_seluruh_toko(self):
        pertanyaan_produk_tertentu = (
            "Berapa stok dan unit terjual Tas?",
            "Berapa stok dan penjualan Pensil?",
            "Berapa stok dan unit terjual produk Buku?",
        )

        for pertanyaan in pertanyaan_produk_tertentu:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn("produk tertentu belum didukung", response.json()["jawaban"])
                self.assertNotRegex(response.json()["jawaban"], r"\d")
                mocks["get_products"].assert_not_called()
                mocks["get_data_analisis_produk"].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_variasi_produk_tertentu_ditolak_sebelum_memanggil_helper(self):
        pertanyaan_produk_tertentu = (
            "Berapa omzet produk Tas?",
            "Berapa omzet dari Tas?",
            "Berapa pendapatan untuk produk Buku?",
            "Berapa stok dan unit terjual untuk Tas?",
            "Berapa stok dan penjualan dari Buku Tulis?",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_produk_tertentu:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn("belum didukung", response.json()["jawaban"])
                self.assertNotRegex(response.json()["jawaban"], r"\d")
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_kata_umum_pada_penjualan_tidak_dikira_nama_produk(self):
        pertanyaan_agregat = (
            "Berapa stok dan penjualan tertinggi?",
            "Berapa stok dan unit terjual semua produk?",
        )
        for pertanyaan in pertanyaan_agregat:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(
                    pertanyaan,
                    get_products=[
                        {"id": 1, "nama": "Pensil", "stok": 8}
                    ],
                    get_data_analisis_produk=[
                        {"nama": "Pensil", "total_terjual": 30}
                    ]
                )

                self.assertEqual(response.status_code, 200)
                self.assertNotIn(
                    "produk tertentu belum didukung",
                    response.json()["jawaban"]
                )
                mocks["get_products"].assert_called_once()
                mocks["get_data_analisis_produk"].assert_called_once()
                mocks["urlopen"].assert_not_called()

    def test_pertanyaan_agregat_umum_tetap_deterministik(self):
        kasus = (
            (
                "Berapa omzet toko?",
                {
                    "get_ringkasan_penjualan": {
                        "jumlah_transaksi": 2,
                        "total_omzet": 150000,
                    }
                },
                ("Rp150.000",),
                ("get_ringkasan_penjualan",),
            ),
            (
                "Berapa total stok semua produk?",
                {
                    "get_products": [
                        {"id": 1, "nama": "Pensil", "stok": 8},
                        {"id": 2, "nama": "Buku", "stok": 3},
                    ]
                },
                ("11 unit",),
                ("get_products",),
            ),
            (
                "Berapa stok dan unit terjual semua produk?",
                {
                    "get_products": [
                        {"id": 1, "nama": "Pensil", "stok": 8},
                        {"id": 2, "nama": "Buku", "stok": 3},
                    ],
                    "get_data_analisis_produk": [
                        {"nama": "Pensil", "total_terjual": 30},
                        {"nama": "Buku", "total_terjual": 17},
                    ],
                },
                ("11 unit", "47 unit"),
                ("get_products", "get_data_analisis_produk"),
            ),
            (
                "Produk apa yang paling laris?",
                {
                    "get_data_analisis_produk": [
                        {"nama": "Buku", "total_terjual": 17},
                        {"nama": "Pensil", "total_terjual": 8},
                    ]
                },
                ("Buku", "17 unit terjual"),
                ("get_data_analisis_produk",),
            ),
        )

        for pertanyaan, hasil_query, bagian_jawaban, helper_dipanggil in kasus:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(
                    pertanyaan,
                    **hasil_query
                )

                self.assertEqual(response.status_code, 200)
                jawaban = response.json()["jawaban"]
                for bagian in bagian_jawaban:
                    self.assertIn(bagian, jawaban)
                for nama_helper in (
                    "get_products",
                    "get_ringkasan_penjualan",
                    "get_data_analisis_produk",
                ):
                    if nama_helper in helper_dipanggil:
                        mocks[nama_helper].assert_called_once()
                    else:
                        mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_stok_dan_unit_terjual_periode_tidak_didukung_tanpa_angka(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa stok dan unit terjual dalam 30 hari terakhir?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("belum didukung", response.json()["jawaban"])
        self.assertNotRegex(response.json()["jawaban"], r"\d")
        for nama_helper in (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_stok_dan_unit_terjual_menyatakan_data_tidak_tersedia_terpisah(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Berapa stok dan unit terjual?",
            get_products=[{"id": 1, "nama": "Pensil", "stok": 8}],
            get_data_analisis_produk=[]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "stok produk aktif saat ini adalah 8 unit",
            response.json()["jawaban"]
        )
        self.assertIn(
            "Data penjualan produk tidak tersedia.",
            response.json()["jawaban"]
        )
        self.assertNotIn(
            "unit terjual sepanjang waktu adalah 0",
            response.json()["jawaban"]
        )
        mocks["urlopen"].assert_not_called()

    def test_omzet_dan_jumlah_transaksi_diproses_sebagai_dua_metrik(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa omzet dan jumlah transaksi?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 3,
                "total_omzet": 45000
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Total omzet sepanjang waktu adalah Rp45.000. "
            "Jumlah transaksi sepanjang waktu adalah 3."
        )
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_kombinasi_tiga_metrik_ditolak_tanpa_jawaban_parsial(self):
        pertanyaan_gabungan = (
            "Berapa omzet, jumlah transaksi, dan total stok?",
            "Berapa total stok, unit terjual, dan jumlah transaksi?",
            "Berapa omzet 7 hari terakhir, jumlah transaksi, dan stok?",
            "Berapa omzet dan stok produk?",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_gabungan:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                jawaban = response.json()["jawaban"]
                self.assertIn("belum didukung", jawaban)
                self.assertIn("secara terpisah", jawaban)
                self.assertNotRegex(jawaban, r"\d")
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_kombinasi_empat_metrik_ditolak_tanpa_mengarang_angka(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa omzet, jumlah transaksi, stok, dan unit terjual?"
        )

        self.assertEqual(response.status_code, 200)
        jawaban = response.json()["jawaban"]
        self.assertIn("omzet", jawaban)
        self.assertIn("jumlah transaksi", jawaban)
        self.assertIn("stok", jawaban)
        self.assertIn("unit terjual", jawaban)
        self.assertIn("belum didukung", jawaban)
        self.assertNotRegex(jawaban, r"\d")
        for nama_helper in (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        ):
            mocks[nama_helper].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_omzet_produk_tertentu_ditolak_tanpa_memanggil_helper(self):
        pertanyaan_produk = (
            "Berapa omzet produk Tas?",
            "Berapa pendapatan produk Buku?",
            (
                "Berapa omzet produk dengan pendapatan tertinggi "
                "untuk produk Tas?"
            ),
        )
        helper_tidak_dipanggil = (
            "get_ringkasan_penjualan",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
        )

        for pertanyaan in pertanyaan_produk:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertIn("belum didukung", response.json()["jawaban"])
                for nama_helper in helper_tidak_dipanggil:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_penjelasan_pendapatan_produk_tertentu_ditolak_sebelum_helper(
        self
    ):
        pertanyaan_penjelasan = (
            "Jelaskan pendapatan Tas.",
            "Terangkan omzet produk Buku.",
        )
        helper_database = (
            "get_products",
            "get_ringkasan_penjualan",
            "get_rentang_penjualan_hari",
            "get_ringkasan_omzet_7_hari",
            "get_data_analisis_produk",
            "get_data_penjualan_produk",
            "get_omzet_harian",
        )

        for pertanyaan in pertanyaan_penjelasan:
            with self.subTest(pertanyaan=pertanyaan):
                response, mocks = post_assistant_with_mocks(pertanyaan)

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json()["jawaban"],
                    "Perhitungan omzet atau pendapatan untuk produk tertentu "
                    "belum didukung."
                )
                for nama_helper in helper_database:
                    mocks[nama_helper].assert_not_called()
                mocks["urlopen"].assert_not_called()

    def test_metrik_gabungan_tidak_mengarang_omzet_yang_tidak_tersedia(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa omzet dan jumlah transaksi?",
            get_ringkasan_penjualan={"jumlah_transaksi": 3}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Data omzet sepanjang waktu tidak tersedia.",
            response.json()["jawaban"]
        )
        self.assertIn(
            "Jumlah transaksi sepanjang waktu adalah 3.",
            response.json()["jawaban"]
        )
        self.assertNotIn("Rp0", response.json()["jawaban"])
        mocks["urlopen"].assert_not_called()

    def test_handler_gabungan_tidak_menginfer_omzet_dari_jumlah_transaksi(
        self
    ):
        kasus = (
            (0, None, "Belum ada transaksi sepanjang waktu.", None),
            (0, 0, "Belum ada transaksi sepanjang waktu.", "Rp0"),
            (None, 0, "Data jumlah transaksi sepanjang waktu tidak tersedia.", "Rp0"),
            (3, None, "Data omzet sepanjang waktu tidak tersedia.", None),
        )

        for jumlah_transaksi, total_omzet, pesan, nilai_omzet in kasus:
            with self.subTest(
                jumlah_transaksi=jumlah_transaksi,
                total_omzet=total_omzet
            ):
                response, mocks = post_assistant_with_mocks(
                    "Berapa omzet dan jumlah transaksi?",
                    get_ringkasan_penjualan={
                        "jumlah_transaksi": jumlah_transaksi,
                        "total_omzet": total_omzet
                    }
                )

                jawaban = response.json()["jawaban"]
                self.assertEqual(response.status_code, 200)
                self.assertIn(pesan, jawaban)
                if nilai_omzet is None:
                    self.assertNotIn("Rp0", jawaban)
                else:
                    self.assertIn(nilai_omzet, jawaban)
                mocks["get_ringkasan_penjualan"].assert_called_once()
                mocks["urlopen"].assert_not_called()

    def test_omzet_sepanjang_waktu_diambil_dari_ringkasan_database(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa total omzet sepanjang waktu?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 12,
                "total_omzet": 1234567
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Total omzet sepanjang waktu adalah Rp1.234.567."
        )
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_jumlah_transaksi_sepanjang_waktu_diambil_dari_database(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa jumlah transaksi sepanjang waktu?",
            get_ringkasan_penjualan={
                "jumlah_transaksi": 12,
                "total_omzet": 1234567
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Jumlah transaksi sepanjang waktu adalah 12."
        )
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_omzet_dan_jumlah_transaksi_tujuh_hari_diambil_dari_database(self):
        response, mocks = post_assistant_with_mocks(
            "Omzet seminggu terakhir?",
            get_ringkasan_omzet_7_hari={
                "jumlah_transaksi": 3,
                "total_omzet": 45000
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Total omzet dalam 7 hari terakhir adalah Rp45.000. "
            "Jumlah transaksi dalam 7 hari terakhir adalah 3."
        )
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_tidak_ada_transaksi_tujuh_hari_dijelaskan_sebagai_data_kosong(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Berapa omzet dalam 7 hari terakhir?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Belum ada transaksi dalam 7 hari terakhir. "
            "Total omzet dalam 7 hari terakhir adalah Rp0. "
            "Jumlah transaksi dalam 7 hari terakhir adalah 0."
        )
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_jumlah_transaksi_tujuh_hari_tanpa_omzet_tidak_memanggil_ollama(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Berapa jumlah transaksi dalam tujuh hari terakhir?",
            get_ringkasan_omzet_7_hari={
                "jumlah_transaksi": 2,
                "total_omzet": 30000
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Jumlah transaksi dalam 7 hari terakhir adalah 2."
        )
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_tidak_ada_transaksi_dijelaskan_sebagai_data_kosong(self):
        response, mocks = post_assistant_with_mocks(
            "Berapa total omzet dan jumlah transaksi sepanjang waktu?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Belum ada transaksi sepanjang waktu. "
            "Total omzet sepanjang waktu adalah Rp0. "
            "Jumlah transaksi sepanjang waktu adalah 0."
        )
        mocks["get_ringkasan_penjualan"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_produk_terlaris_tie_dijawab_dengan_urutan_nama_deterministik(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang paling banyak terjual?",
            get_data_analisis_produk=[
                {"nama": "Pensil", "total_terjual": 30},
                {"nama": "Buku", "total_terjual": 30},
                {"nama": "Tas", "total_terjual": 5}
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Produk terlaris sepanjang waktu seri dengan "
            "30 unit terjual:\n- Buku\n- Pensil"
        )
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_produk_terlaris_tidak_dikarang_jika_tidak_ada_data(self):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang paling laris?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Belum ada data penjualan produk, sehingga produk terlaris "
            "belum dapat ditentukan."
        )
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_produk_pendapatan_tertinggi_dihitung_dari_total_pendapatan(self):
        response, mocks = post_assistant_with_mocks(
            "Produk dengan pendapatan tertinggi?",
            get_data_analisis_produk=[
                {
                    "nama": "Pensil",
                    "total_terjual": 30,
                    "total_pendapatan": 30000
                },
                {
                    "nama": "Tas",
                    "total_terjual": 5,
                    "total_pendapatan": 250000
                }
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Produk dengan pendapatan tertinggi sepanjang waktu adalah "
            "Tas dengan total pendapatan Rp250.000."
        )
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_produk_pendapatan_tertinggi_dengan_tanda_tanya_tetap_deterministik(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Produk dengan pendapatan tertinggi apa?",
            get_data_analisis_produk=[
                {
                    "nama": "Tas",
                    "total_terjual": 5,
                    "total_pendapatan": 250000
                }
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Tas", response.json()["jawaban"])
        self.assertIn("Rp250.000", response.json()["jawaban"])
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["get_ringkasan_penjualan"].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_produk_omzet_tertinggi_tetap_deterministik(self):
        response, mocks = post_assistant_with_mocks(
            "Produk dengan omzet tertinggi apa?",
            get_data_analisis_produk=[
                {
                    "nama": "Buku",
                    "total_terjual": 17,
                    "total_pendapatan": 85000
                }
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Buku", response.json()["jawaban"])
        self.assertIn("Rp85.000", response.json()["jawaban"])
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["get_ringkasan_penjualan"].assert_not_called()
        mocks["urlopen"].assert_not_called()

    def test_produk_pendapatan_tertinggi_seri_diurutkan_alfabetis(self):
        response, mocks = post_assistant_with_mocks(
            "Produk apa yang memiliki omzet terbesar?",
            get_data_analisis_produk=[
                {
                    "nama": "Tas",
                    "total_terjual": 5,
                    "total_pendapatan": 250000
                },
                {
                    "nama": "Buku",
                    "total_terjual": 17,
                    "total_pendapatan": 250000
                },
                {
                    "nama": "Pensil",
                    "total_terjual": 30,
                    "total_pendapatan": 30000
                }
            ]
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Produk dengan pendapatan tertinggi sepanjang waktu seri "
            "dengan total pendapatan Rp250.000:\n- Buku\n- Tas"
        )
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_produk_pendapatan_tertinggi_tidak_ditentukan_tanpa_penjualan(
        self
    ):
        response, mocks = post_assistant_with_mocks(
            "Produk dengan pendapatan tertinggi?"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["jawaban"],
            "Belum ada data penjualan, sehingga produk dengan pendapatan "
            "tertinggi belum dapat ditentukan."
        )
        mocks["get_data_analisis_produk"].assert_called_once()
        mocks["urlopen"].assert_not_called()

    def test_konteks_memisahkan_unit_terjual_dari_stok(self):
        analisis_produk = [
            {
                "produk_id": 1,
                "nama": "Pensil",
                "total_terjual": 30,
                "total_pendapatan": 30000
            },
            {
                "produk_id": 2,
                "nama": "Buku",
                "total_terjual": 17,
                "total_pendapatan": 85000
            },
            {
                "produk_id": 3,
                "nama": "Penggaris",
                "total_terjual": 15,
                "total_pendapatan": 45000
            },
            {
                "produk_id": 4,
                "nama": "Penghapus",
                "total_terjual": 12,
                "total_pendapatan": 12000
            },
            {
                "produk_id": 5,
                "nama": "Tas",
                "total_terjual": 5,
                "total_pendapatan": 250000
            }
        ]
        penjualan_7_hari = [
            {
                "nama": "Tas",
                "stok": 5,
                "total_terjual": 0
            }
        ]
        respons_ollama = MagicMock()
        respons_ollama.read.return_value = json.dumps({
            "message": {"content": "Pensil terjual 30 unit."}
        }).encode("utf-8")
        context_ollama = MagicMock()
        context_ollama.__enter__.return_value = respons_ollama
        rentang_7_hari = ("awal", "akhir")

        with (
            patch.dict(
                app.dependency_overrides,
                {
                    get_authenticated_session: lambda: SimpleNamespace(
                        user=SimpleNamespace(role="admin")
                    ),
                    require_csrf_token: lambda: None,
                },
            ),
            patch(
                "api.get_ringkasan_penjualan",
                return_value={
                    "jumlah_transaksi": 12,
                    "total_omzet": 600000
                }
            ),
            patch(
                "api.get_rentang_penjualan_hari",
                return_value=rentang_7_hari
            ) as rentang_call,
            patch(
                "api.get_ringkasan_omzet_7_hari",
                return_value={
                    "jumlah_transaksi": 0,
                    "total_omzet": 0
                }
            ) as ringkasan_7_hari_call,
            patch(
                "api.get_data_analisis_produk",
                return_value=analisis_produk
            ),
            patch(
                "api.get_data_penjualan_produk",
                return_value=penjualan_7_hari
            ) as penjualan_7_hari_call,
            patch(
                "api.get_products",
                return_value=[
                    {"nama": "Tas", "stok": 5}
                ]
            ),
            patch("api.get_omzet_harian", return_value=[]),
            patch("api.urlopen", return_value=context_ollama) as ollama_call
        ):
            response = client.post(
                "/assistant",
                json={
                    "pertanyaan": (
                        "Jelaskan perbedaan stok produk dan unit terjual."
                    )
                }
            )

        self.assertEqual(response.status_code, 200)
        rentang_call.assert_called_once_with(7)
        ringkasan_7_hari_call.assert_called_once_with(rentang_7_hari)
        penjualan_7_hari_call.assert_called_once_with(
            7,
            rentang_7_hari,
            termasuk_nonaktif=True
        )

        payload = json.loads(ollama_call.call_args.args[0].data.decode("utf-8"))
        konteks = json.loads(
            payload["messages"][1]["content"].split(
                "Berikut data penjualan dari database:\n", 1
            )[1].split("\n\nPertanyaan pengguna:", 1)[0]
        )

        self.assertEqual(
            konteks["TOTAL UNIT TERJUAL"][0],
            {"nama_produk": "Pensil", "total_terjual": 30}
        )
        self.assertEqual(
            konteks["produk_terlaris_sepanjang_waktu"],
            [{"nama_produk": "Pensil", "total_terjual": 30}]
        )
        self.assertEqual(
            konteks["ringkasan_penjualan_sepanjang_waktu"],
            {"jumlah_transaksi": 12, "total_omzet": 600000}
        )
        self.assertEqual(
            konteks["ringkasan_omzet_7_hari_terakhir"],
            {
                "periode": "7 hari terakhir",
                "jumlah_transaksi": 0,
                "status_jumlah_transaksi": (
                    "Tidak ada transaksi dalam 7 hari terakhir."
                ),
                "total_omzet": 0,
                "status_total_omzet": (
                    "Data omzet dalam 7 hari terakhir tersedia."
                ),
                "status": "Tidak ada transaksi dalam 7 hari terakhir."
            }
        )
        self.assertIn("omzet_harian", konteks)
        self.assertNotEqual(
            konteks["ringkasan_penjualan_sepanjang_waktu"],
            konteks["ringkasan_omzet_7_hari_terakhir"]
        )
        self.assertEqual(
            konteks["STOK PRODUK SAAT INI (BUKAN TOTAL PENJUALAN)"][0],
            {"nama_produk": "Tas", "stok_saat_ini": 5}
        )
        self.assertNotIn("stok", konteks["penjualan_7_hari_terakhir"][0])
        instruksi = payload["messages"][0]["content"]
        self.assertIn("ringkasan_penjualan_sepanjang_waktu", instruksi)
        self.assertIn("ringkasan_omzet_7_hari_terakhir", instruksi)
        self.assertIn("bukan nol", instruksi)
        self.assertEqual(response.json()["jawaban"], "Pensil terjual 30 unit.")

    def test_konteks_membedakan_transaksi_nol_dari_omzet_tidak_tersedia(self):
        respons_ollama = MagicMock()
        respons_ollama.read.return_value = json.dumps({
            "message": {"content": "Ringkasan dicatat."}
        }).encode("utf-8")
        context_ollama = MagicMock()
        context_ollama.__enter__.return_value = respons_ollama

        response, mocks = post_assistant_with_mocks(
            "Jelaskan kondisi transaksi dan omzet terbaru.",
            get_ringkasan_omzet_7_hari={
                "jumlah_transaksi": 0,
                "total_omzet": None
            },
            urlopen=context_ollama
        )

        self.assertEqual(response.status_code, 200)
        mocks["get_ringkasan_omzet_7_hari"].assert_called_once()
        payload = json.loads(
            mocks["urlopen"].call_args.args[0].data.decode("utf-8")
        )
        konteks = json.loads(
            payload["messages"][1]["content"].split(
                "Berikut data penjualan dari database:\n", 1
            )[1].split("\n\nPertanyaan pengguna:", 1)[0]
        )
        ringkasan = konteks["ringkasan_omzet_7_hari_terakhir"]

        self.assertEqual(ringkasan["jumlah_transaksi"], 0)
        self.assertEqual(
            ringkasan["status_jumlah_transaksi"],
            "Tidak ada transaksi dalam 7 hari terakhir."
        )
        self.assertIsNone(ringkasan["total_omzet"])
        self.assertEqual(
            ringkasan["status_total_omzet"],
            "Data omzet dalam 7 hari terakhir tidak tersedia."
        )
        self.assertIn("Data omzet dalam 7 hari terakhir tidak tersedia.", json.dumps(konteks))
        mocks["urlopen"].assert_called_once()

    def test_konteks_tidak_menetapkan_pemenang_dengan_nilai_nol_atau_kosong(
        self
    ):
        kasus = (
            (
                "semua_unit_nol",
                [
                    {
                        "nama": "Pensil",
                        "total_terjual": 0,
                        "total_pendapatan": 15000
                    },
                    {
                        "nama": "Buku",
                        "total_terjual": 0,
                        "total_pendapatan": 25000
                    }
                ],
                [],
                [{
                    "nama_produk": "Buku",
                    "total_pendapatan": 25000
                }],
            ),
            (
                "semua_pendapatan_nol",
                [
                    {
                        "nama": "Pensil",
                        "total_terjual": 2,
                        "total_pendapatan": 0
                    },
                    {
                        "nama": "Buku",
                        "total_terjual": 5,
                        "total_pendapatan": 0
                    }
                ],
                [{"nama_produk": "Buku", "total_terjual": 5}],
                [],
            ),
            ("data_kosong", [], [], []),
        )

        for nama_kasus, analisis, terlaris, pendapatan_tertinggi in kasus:
            with self.subTest(kasus=nama_kasus):
                response, mocks, konteks, payload = (
                    post_assistant_with_context(
                        "Jelaskan ringkasan penjualan produk.",
                        get_data_analisis_produk=analisis
                    )
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    konteks["produk_terlaris_sepanjang_waktu"],
                    terlaris
                )
                self.assertEqual(
                    konteks["produk_pendapatan_tertinggi_sepanjang_waktu"],
                    pendapatan_tertinggi
                )
                self.assertIn("tidak ada produk dengan unit", payload["messages"][0]["content"])
                self.assertIn("tidak ada produk dengan pendapatan positif", payload["messages"][0]["content"])
                mocks["get_data_analisis_produk"].assert_called_once()
                mocks["urlopen"].assert_called_once()

    def test_konteks_ollama_menyimpan_semua_produk_terlaris_seri(self):
        analisis_produk = [
            {
                "nama": "Tas",
                "total_terjual": 20,
                "total_pendapatan": 100000
            },
            {
                "nama": "Pensil",
                "total_terjual": 12,
                "total_pendapatan": 12000
            },
            {
                "nama": "Buku",
                "total_terjual": 20,
                "total_pendapatan": 80000
            },
        ]

        response, mocks, konteks, payload = post_assistant_with_context(
            "Jelaskan produk terlaris.",
            get_data_analisis_produk=analisis_produk
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            konteks["produk_terlaris_sepanjang_waktu"],
            [
                {"nama_produk": "Buku", "total_terjual": 20},
                {"nama_produk": "Tas", "total_terjual": 20},
            ]
        )
        self.assertEqual(
            konteks["TOTAL UNIT TERJUAL"],
            [
                {"nama_produk": "Tas", "total_terjual": 20},
                {"nama_produk": "Pensil", "total_terjual": 12},
                {"nama_produk": "Buku", "total_terjual": 20},
            ]
        )
        instruksi = payload["messages"][0]["content"]
        self.assertIn("semua produk", instruksi)
        self.assertIn("urutannya alfabetis", instruksi)
        mocks["urlopen"].assert_called_once()

    def test_konteks_ollama_menyimpan_semua_produk_pendapatan_tertinggi_seri(
        self
    ):
        analisis_produk = [
            {
                "nama": "Tas",
                "total_terjual": 5,
                "total_pendapatan": 250000
            },
            {
                "nama": "Pensil",
                "total_terjual": 30,
                "total_pendapatan": 30000
            },
            {
                "nama": "Buku",
                "total_terjual": 17,
                "total_pendapatan": 250000
            }
        ]

        response, mocks, konteks, payload = post_assistant_with_context(
            "Jelaskan produk dengan pendapatan terbesar.",
            get_data_analisis_produk=analisis_produk
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            konteks["produk_pendapatan_tertinggi_sepanjang_waktu"],
            [
                {"nama_produk": "Buku", "total_pendapatan": 250000},
                {"nama_produk": "Tas", "total_pendapatan": 250000},
            ]
        )
        self.assertEqual(
            konteks["TOTAL UNIT TERJUAL"],
            [
                {"nama_produk": "Tas", "total_terjual": 5},
                {"nama_produk": "Pensil", "total_terjual": 30},
                {"nama_produk": "Buku", "total_terjual": 17},
            ]
        )
        instruksi = payload["messages"][0]["content"]
        self.assertIn("semua produk", instruksi)
        self.assertIn("urutannya alfabetis", instruksi)
        mocks["urlopen"].assert_called_once()

    def test_timeout_ollama_admin_mengembalikan_504_dan_model_terkonfigurasi(self):
        _, _, _, payload = post_assistant_with_context(
            "Jelaskan tren penjualan."
        )
        self.assertEqual(payload["model"], OLLAMA_MODEL)
        for timeout_error in (
            TimeoutError(),
            URLError(TimeoutError("timed out")),
        ):
            with self.subTest(error=type(timeout_error).__name__):
                response, mocks = post_assistant_with_mocks(
                    "Jelaskan tren penjualan.",
                    urlopen=timeout_error,
                )

                self.assertEqual(response.status_code, 504)
                self.assertEqual(
                    response.json()["detail"],
                    "Waktu tunggu respons AI habis.",
                )
                self.assertEqual(
                    mocks["urlopen"].call_args.kwargs["timeout"],
                    OLLAMA_TIMEOUT_SECONDS,
                )


if __name__ == "__main__":
    unittest.main()
