
import pandas as pd

from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori, association_rules

from database import get_data_transaksi_produk


def buat_rekomendasi(nama_produk, jumlah_rekomendasi=3):
    data = get_data_transaksi_produk()

    if not data:
        print("Data transaksi belum tersedia.")
        return []

    df = pd.DataFrame(data)

    transaksi = (
        df.groupby("transaksi_id")["nama"]
        .apply(list)
        .tolist()
    )

    encoder = TransactionEncoder()

    hasil_encoder = encoder.fit(transaksi).transform(transaksi)

    basket = pd.DataFrame(
        hasil_encoder,
        columns=encoder.columns_
    )

    itemsets = apriori(
        basket,
        min_support=0.1,
        use_colnames=True
    )

    if itemsets.empty:
        print("Tidak ditemukan pola pembelian.")
        return []

    aturan = association_rules(
        itemsets,
        metric="confidence",
        min_threshold=0.3
    )

    if aturan.empty:
        print("Belum ditemukan aturan rekomendasi.")
        return []

    aturan_produk = aturan[
        (aturan["antecedents"] == frozenset([nama_produk]))
        & (aturan["consequents"].apply(len) == 1)
    ].copy()

    aturan_produk = aturan_produk.sort_values(
        by=["confidence", "lift"],
        ascending=False
    )

    hasil_rekomendasi = []

    for _, baris in aturan_produk.head(jumlah_rekomendasi).iterrows():
        produk = next(iter(baris["consequents"]))

        hasil_rekomendasi.append({
            "produk": produk,
            "support": round(baris["support"], 3),
            "confidence": round(baris["confidence"], 3),
            "lift": round(baris["lift"], 3)
        })

    return hasil_rekomendasi


if __name__ == "__main__":
    print("\n===== REKOMENDASI PRODUK =====")

    nama_produk = input("Masukkan nama produk: ").strip()

    rekomendasi = buat_rekomendasi(nama_produk)

    if rekomendasi:
        print(f"\nProduk yang direkomendasikan untuk {nama_produk}:")

        for hasil in rekomendasi:
            print("\nNama Produk:", hasil["produk"])
            print("Support:", hasil["support"])
            print("Confidence:", hasil["confidence"])
            print("Lift:", hasil["lift"])
    else:
        print("Belum ada rekomendasi untuk produk tersebut.")
