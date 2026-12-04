
import pandas as pd
from database import get_connection


def ambil_dataset_penjualan():
    koneksi = get_connection()

    query = """
    WITH RECURSIVE rentang_tanggal AS (
        SELECT DATE(MIN(tanggal)) AS tanggal
        FROM transaksi

        UNION ALL

        SELECT DATE_ADD(tanggal, INTERVAL 1 DAY)
        FROM rentang_tanggal
        WHERE tanggal < (
            SELECT DATE(MAX(tanggal))
            FROM transaksi
        )
    ),
    produk_aktif AS (
        SELECT id, nama
        FROM produk
        WHERE aktif = 1
        AND nama NOT LIKE '%Test%'
    ),
    penjualan_harian AS (
        SELECT
            DATE(t.tanggal) AS tanggal,
            dt.produk_id,
            SUM(dt.jumlah) AS total_terjual
        FROM transaksi t
        JOIN detail_transaksi dt
            ON t.id = dt.transaksi_id
        GROUP BY DATE(t.tanggal), dt.produk_id
    )
    SELECT
        rt.tanggal,
        pa.id AS produk_id,
        pa.nama AS nama_produk,
        COALESCE(ph.total_terjual, 0) AS total_terjual
    FROM rentang_tanggal rt
    CROSS JOIN produk_aktif pa
    LEFT JOIN penjualan_harian ph
        ON rt.tanggal = ph.tanggal
        AND pa.id = ph.produk_id
    ORDER BY rt.tanggal ASC, pa.id ASC
    """

    cursor = koneksi.cursor(dictionary=True)

    try:
        cursor.execute(query)
        data = cursor.fetchall()
    finally:
        cursor.close()
        koneksi.close()

    df = pd.DataFrame(data)

    if not df.empty:
        df["tanggal"] = pd.to_datetime(df["tanggal"])
        df["total_terjual"] = pd.to_numeric(
            df["total_terjual"]
        ).astype(int)

    return df



def buat_fitur_penjualan(df):
    df = df.sort_values(
        ["produk_id", "tanggal"]
    ).copy()

    df["hari_dalam_minggu"] = df["tanggal"].dt.day_of_week

    df["lag_1"] = (
        df.groupby("produk_id")["total_terjual"]
        .shift(1)
    )

    df["rata_rata_3_hari"] = (
        df.groupby("produk_id")["total_terjual"]
        .transform(
            lambda data: data.shift(1).rolling(3).mean()
        )
    )

    df = df.dropna(
        subset=["lag_1", "rata_rata_3_hari"]
    ).copy()

    df["lag_1"] = df["lag_1"].astype(int)

    return df


def persiapkan_dataset():
    df = ambil_dataset_penjualan()

    print("\n=== DATASET AWAL ===")
    print(f"Jumlah baris: {len(df)}")

    df_fitur = buat_fitur_penjualan(df)

    print("\n=== DATASET SETELAH FEATURE ENGINEERING ===")
    print(df_fitur.head(12))

    print("\n=== INFORMASI FITUR ===")
    df_fitur.info()

    print("\n=== UKURAN DATASET BARU ===")
    print(f"Jumlah baris: {len(df_fitur)}")
    print(f"Jumlah kolom: {len(df_fitur.columns)}")

    return df_fitur



if __name__ == "__main__":
    persiapkan_dataset()
