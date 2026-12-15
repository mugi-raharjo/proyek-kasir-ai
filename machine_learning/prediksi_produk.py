
import pandas as pd

from machine_learning.persiapan_data import (
    ambil_dataset_penjualan
)


def hitung_prediksi(df, produk_id):
    data_produk = df[
        df["produk_id"] == produk_id
    ].copy()

    if data_produk.empty:
        return None

    data_produk = data_produk.sort_values("tanggal")
    penjualan = data_produk["total_terjual"].astype(float).tolist()
    if len(penjualan) < 3:
        return None

    data_terakhir = data_produk.iloc[-1]

    tanggal_prediksi = (
        data_terakhir["tanggal"]
        + pd.Timedelta(days=1)
    )

    rata_rata = sum(penjualan[-3:]) / 3

    kesalahan_moving_average = []
    kesalahan_baseline = []
    for index in range(3, len(penjualan)):
        rata_rata_lalu = sum(penjualan[index - 3:index]) / 3
        kesalahan_moving_average.append(
            abs(penjualan[index] - rata_rata_lalu)
        )
        kesalahan_baseline.append(
            abs(penjualan[index] - penjualan[index - 1])
        )

    hasil = max(0, int(round(rata_rata)))

    return {
        "produk_id": produk_id,
        "tanggal_prediksi": tanggal_prediksi.date(),
        "prediksi_penjualan": hasil,
        "mae": (
            round(sum(kesalahan_moving_average) / len(kesalahan_moving_average), 2)
            if kesalahan_moving_average
            else None
        ),
        "mae_baseline": (
            round(sum(kesalahan_baseline) / len(kesalahan_baseline), 2)
            if kesalahan_baseline
            else None
        ),
    }


def prediksi_penjualan_produk(produk_id):
    df = ambil_dataset_penjualan()

    return hitung_prediksi(
        df,
        produk_id
    )


def prediksi_semua_produk():
    df = ambil_dataset_penjualan()
    if df.empty or not {"produk_id", "nama_produk"}.issubset(df.columns):
        return []

    daftar_produk = df[
        ["produk_id", "nama_produk"]
    ].drop_duplicates()

    hasil_prediksi = []

    for _, produk in daftar_produk.iterrows():
        hasil = hitung_prediksi(
            df,
            produk["produk_id"]
        )

        if hasil:
            hasil["nama_produk"] = produk["nama_produk"]
            hasil_prediksi.append(hasil)

    return hasil_prediksi


if __name__ == "__main__":
    semua_prediksi = prediksi_semua_produk()

    print("\n=== PREDIKSI PENJUALAN SEMUA PRODUK ===")

    for hasil in semua_prediksi:
        print(
            f"{hasil['nama_produk']}: "
            f"{hasil['prediksi_penjualan']} unit"
        )
