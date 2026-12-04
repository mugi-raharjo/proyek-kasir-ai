
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

from machine_learning.persiapan_data import (
    ambil_dataset_penjualan,
    buat_fitur_penjualan
)


def latih_model():
    df = ambil_dataset_penjualan()
    df = buat_fitur_penjualan(df)

    fitur = [
        "produk_id",
        "hari_dalam_minggu",
        "lag_1",
        "rata_rata_3_hari"
    ]

    X = df[fitur]
    y = df["total_terjual"]

    tanggal_terakhir = df["tanggal"].max()
    batas_tanggal = tanggal_terakhir - pd.Timedelta(days=2)

    data_training = df[df["tanggal"] < batas_tanggal]
    data_testing = df[df["tanggal"] >= batas_tanggal]

    X_train = data_training[fitur]
    y_train = data_training["total_terjual"]

    X_test = data_testing[fitur]
    y_test = data_testing["total_terjual"]

    model = RandomForestRegressor(
        n_estimators=100,
        random_state=42
    )

    model.fit(X_train, y_train)

    hasil_prediksi = model.predict(X_test)

    mae = mean_absolute_error(y_test, hasil_prediksi)

    prediksi_baseline = X_test["lag_1"]

    mae_baseline = mean_absolute_error(
        y_test,
        prediksi_baseline
    )

    print("\n=== HASIL PELATIHAN MODEL ===")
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

    return model


if __name__ == "__main__":
    latih_model()
