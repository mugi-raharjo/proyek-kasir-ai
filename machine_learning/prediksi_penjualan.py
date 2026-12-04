
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

from machine_learning.persiapan_data import (
    ambil_dataset_penjualan,
    buat_fitur_penjualan
)


FITUR = [
    "produk_id",
    "hari_dalam_minggu",
    "lag_1",
    "rata_rata_3_hari"
]


def buat_model():
    return RandomForestRegressor(
        n_estimators=100,
        random_state=42
    )


def evaluasi_model(df):
    tanggal_terakhir = df["tanggal"].max()
    batas_tanggal = tanggal_terakhir - pd.Timedelta(days=2)

    data_training = df[df["tanggal"] < batas_tanggal]
    data_testing = df[df["tanggal"] >= batas_tanggal]

    X_train = data_training[FITUR]
    y_train = data_training["total_terjual"]

    X_test = data_testing[FITUR]
    y_test = data_testing["total_terjual"]

    model_evaluasi = buat_model()
    model_evaluasi.fit(X_train, y_train)

    hasil_prediksi = model_evaluasi.predict(X_test)

    mae = mean_absolute_error(y_test, hasil_prediksi)

    prediksi_baseline = X_test["lag_1"]

    mae_baseline = mean_absolute_error(
        y_test,
        prediksi_baseline
    )

    print("\n=== HASIL EVALUASI MODEL ===")
    print(f"Data training: {len(X_train)} baris")
    print(f"Data testing: {len(X_test)} baris")
    print(f"MAE Random Forest: {mae:.2f}")
    print(f"MAE Baseline: {mae_baseline:.2f}")

    hasil = data_testing[
        ["tanggal", "produk_id", "nama_produk", "total_terjual"]
    ].copy()

    hasil["hasil_prediksi"] = hasil_prediksi.round(2)

    print("\n=== PERBANDINGAN PREDIKSI ===")
    print(hasil.to_string(index=False))


def latih_model(df):
    X = df[FITUR]
    y = df["total_terjual"]

    model_akhir = buat_model()
    model_akhir.fit(X, y)

    return model_akhir


if __name__ == "__main__":
    df = ambil_dataset_penjualan()
    df_fitur = buat_fitur_penjualan(df)

    evaluasi_model(df_fitur)

    model = latih_model(df_fitur)

    print("\nModel akhir berhasil dilatih menggunakan seluruh data.")
