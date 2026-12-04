
import pandas as pd

from machine_learning.persiapan_data import (
    ambil_dataset_penjualan,
    buat_fitur_penjualan
)
from machine_learning.prediksi_penjualan import latih_model


def hitung_prediksi(df, model, produk_id):
    data_produk = df[
        df["produk_id"] == produk_id
    ].copy()

    if data_produk.empty:
        return None

    data_terakhir = data_produk.iloc[-1]

    tanggal_prediksi = (
        data_terakhir["tanggal"]
        + pd.Timedelta(days=1)
    )

    fitur = [
        "produk_id",
        "hari_dalam_minggu",
        "lag_1",
        "rata_rata_3_hari"
    ]

    data_prediksi = pd.DataFrame([{
        "produk_id": produk_id,
        "hari_dalam_minggu": tanggal_prediksi.day_of_week,
        "lag_1": data_terakhir["total_terjual"],
        "rata_rata_3_hari": data_produk[
            "total_terjual"
        ].tail(3).mean()
    }])

    hasil = model.predict(
        data_prediksi[fitur]
    )[0]

    hasil = max(0, round(hasil))

    return {
        "produk_id": produk_id,
        "tanggal_prediksi": tanggal_prediksi.date(),
        "prediksi_penjualan": hasil
    }


def prediksi_penjualan_produk(produk_id):
    df = ambil_dataset_penjualan()
    df_fitur = buat_fitur_penjualan(df)

    model = latih_model()

    return hitung_prediksi(
        df_fitur,
        model,
        produk_id
    )


def prediksi_semua_produk():
    df = ambil_dataset_penjualan()
    df_fitur = buat_fitur_penjualan(df)

    # Model cukup dilatih satu kali
    model = latih_model()

    daftar_produk = df[
        ["produk_id", "nama_produk"]
    ].drop_duplicates()

    hasil_prediksi = []

    for _, produk in daftar_produk.iterrows():
        hasil = hitung_prediksi(
            df_fitur,
            model,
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
