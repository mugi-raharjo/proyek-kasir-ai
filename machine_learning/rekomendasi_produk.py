
import pandas as pd

from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import apriori

from database import get_data_transaksi_produk

MINIMUM_SUPPORT = 0.1
MINIMUM_CONFIDENCE = 0.3


def _aturan_apriori(basket):
    itemsets = apriori(
        basket,
        min_support=MINIMUM_SUPPORT,
        use_colnames=True,
    )
    if itemsets.empty:
        return []

    supports = {
        frozenset(row.itemsets): float(row.support)
        for row in itemsets.itertuples(index=False)
    }
    rules = []
    for pair, pair_support in supports.items():
        if len(pair) != 2:
            continue
        for antecedent in pair:
            consequent = next(item for item in pair if item != antecedent)
            antecedent_support = supports.get(frozenset({antecedent}), 0)
            consequent_support = supports.get(frozenset({consequent}), 0)
            if not antecedent_support or not consequent_support:
                continue
            confidence = pair_support / antecedent_support
            if confidence < MINIMUM_CONFIDENCE:
                continue
            rules.append({
                "antecedent": antecedent,
                "consequent": consequent,
                "support": pair_support,
                "confidence": confidence,
                "lift": confidence / consequent_support,
            })
    return rules


def analisis_semua_rekomendasi(batas=20, antecedent=None):
    data = get_data_transaksi_produk()
    if not data:
        return {
            "hasil": [],
            "transaksi_dianalisis": 0,
            "pesan": "Belum ada data transaksi.",
        }

    df = pd.DataFrame(data).dropna(subset=["nama"]).copy()
    df["nama"] = df["nama"].astype(str).str.strip()
    df["_nama_key"] = df["nama"].str.casefold()
    df = df[df["_nama_key"].ne("")]
    label_produk = {}
    for _, row in df.iterrows():
        label_produk.setdefault(row["_nama_key"], row["nama"])
    df["_nama_label"] = df["_nama_key"].map(label_produk)
    transaksi = (
        df.groupby("transaksi_id")["_nama_label"]
        .apply(lambda nama: sorted(set(nama), key=str.casefold))
        .tolist()
    )
    if len(transaksi) < 3:
        return {
            "hasil": [],
            "transaksi_dianalisis": len(transaksi),
            "pesan": "Minimal 3 transaksi diperlukan untuk menghitung pola.",
        }

    encoder = TransactionEncoder()
    hasil_encoder = encoder.fit(transaksi).transform(transaksi)
    basket = pd.DataFrame(hasil_encoder, columns=encoder.columns_)
    rules = _aturan_apriori(basket)
    ada_aturan = bool(rules)
    if antecedent is not None:
        antecedent_normalized = antecedent.strip().casefold()
        rules = [
            rule
            for rule in rules
            if rule["antecedent"].casefold() == antecedent_normalized
        ]
    rules.sort(
        key=lambda rule: (rule["confidence"], rule["lift"], rule["support"]),
        reverse=True,
    )
    hasil = [
        {
            "antecedent": rule["antecedent"],
            "consequent": rule["consequent"],
            "support": round(rule["support"], 3),
            "confidence": round(rule["confidence"], 3),
            "lift": round(rule["lift"], 3),
        }
        for rule in (rules[:batas] if batas is not None else rules)
    ]
    return {
        "hasil": hasil,
        "transaksi_dianalisis": len(transaksi),
        "pesan": (
            "Aturan dihitung dari transaksi aktual."
            if hasil
            else (
                (
                    "Tidak ditemukan aturan untuk produk ini yang memenuhi "
                    "support minimum 10% dan confidence minimum 30%."
                )
                if antecedent is not None and ada_aturan
                else (
                    "Tidak ditemukan aturan asosiasi dari transaksi aktual "
                    "yang memenuhi support minimum 10% dan confidence "
                    "minimum 30%."
                )
            )
        ),
    }


def analisis_rekomendasi(nama_produk, jumlah_rekomendasi=3):
    all_rules = analisis_semua_rekomendasi(
        batas=jumlah_rekomendasi,
        antecedent=nama_produk,
    )
    hasil_rekomendasi = [
        {"produk": rule["consequent"], **rule}
        for rule in all_rules["hasil"]
    ]

    return {
        "hasil": hasil_rekomendasi,
        "transaksi_dianalisis": all_rules["transaksi_dianalisis"],
        "pesan": (
            "Rekomendasi dihitung dari transaksi aktual."
            if hasil_rekomendasi
            else all_rules["pesan"]
        ),
    }


def buat_rekomendasi(nama_produk, jumlah_rekomendasi=3):
    return analisis_rekomendasi(nama_produk, jumlah_rekomendasi)["hasil"]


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
