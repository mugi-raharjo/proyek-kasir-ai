import unittest
from unittest.mock import patch

from database import simpan_transaksi


class TestValidasiTransaksi(unittest.TestCase):
    def test_detail_tidak_lengkap_ditolak_sebelum_koneksi(self):
        daftar_barang = [
            {
                "nama": "Produk",
                "harga": 1000,
                "jumlah": 1,
                "subtotal": 1000,
            }
        ]

        with patch("database.get_connection") as get_connection:
            with self.assertRaisesRegex(
                ValueError,
                "Data barang tidak lengkap",
            ):
                simpan_transaksi(
                    daftar_barang,
                    total=1000,
                    uang_diterima=1000,
                    kembalian=0,
                )

        get_connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
