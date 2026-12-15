import unittest
from unittest.mock import patch

import pandas as pd

from machine_learning.prediksi_produk import (
    hitung_prediksi,
    prediksi_semua_produk,
)
from machine_learning.rekomendasi_produk import analisis_rekomendasi


class TestPrediksiMovingAverage(unittest.TestCase):
    def test_requires_three_days_and_returns_walk_forward_mae(self):
        data = pd.DataFrame({
            "produk_id": [3, 3, 3, 3],
            "tanggal": pd.to_datetime([
                "2025-01-01",
                "2025-01-02",
                "2025-01-03",
                "2025-01-04",
            ]),
            "total_terjual": [0, 3, 6, 9],
        })

        self.assertIsNone(hitung_prediksi(data.iloc[:2], 3))
        prediction = hitung_prediksi(data, 3)

        self.assertEqual(prediction["prediksi_penjualan"], 6)
        self.assertEqual(str(prediction["tanggal_prediksi"]), "2025-01-05")
        self.assertEqual(prediction["mae"], 6.0)
        self.assertEqual(prediction["mae_baseline"], 3.0)

    def test_empty_sales_data_returns_no_predictions(self):
        with patch(
            "machine_learning.prediksi_produk.ambil_dataset_penjualan",
            return_value=pd.DataFrame(),
        ):
            self.assertEqual(prediksi_semua_produk(), [])


class TestAprioriRecommendation(unittest.TestCase):
    def test_reports_insufficient_transaction_count(self):
        with patch(
            "machine_learning.rekomendasi_produk.get_data_transaksi_produk",
            return_value=[
                {"transaksi_id": 1, "nama": "Pensil", "produk_id": 1},
                {"transaksi_id": 2, "nama": "Pensil", "produk_id": 1},
            ],
        ):
            result = analisis_rekomendasi("Pensil")

        self.assertEqual(result["hasil"], [])
        self.assertEqual(result["transaksi_dianalisis"], 2)
        self.assertIn("Minimal 3", result["pesan"])

    def test_returns_antecedent_and_consequent_from_actual_basket_rules(self):
        transactions = [
            {"transaksi_id": 1, "nama": "Pensil", "produk_id": 1},
            {"transaksi_id": 1, "nama": "Buku", "produk_id": 2},
            {"transaksi_id": 2, "nama": "Pensil", "produk_id": 1},
            {"transaksi_id": 2, "nama": "Buku", "produk_id": 2},
            {"transaksi_id": 3, "nama": "Pensil", "produk_id": 1},
        ]
        with patch(
            "machine_learning.rekomendasi_produk.get_data_transaksi_produk",
            return_value=transactions,
        ):
            result = analisis_rekomendasi("Pensil")

        self.assertEqual(result["transaksi_dianalisis"], 3)
        self.assertEqual(result["hasil"][0]["antecedent"], "Pensil")
        self.assertEqual(result["hasil"][0]["consequent"], "Buku")
        self.assertEqual(result["hasil"][0]["confidence"], 0.667)


if __name__ == "__main__":
    unittest.main()
