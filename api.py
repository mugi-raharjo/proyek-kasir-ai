import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from database import (
    get_products,
    get_product_by_id,
    get_data_analisis_produk,
    get_ringkasan_penjualan,
    get_data_penjualan_produk,
    get_omzet_harian,
    tambah_produk as simpan_produk,
    update_produk,
    produk_memiliki_transaksi,
    hapus_produk,
    nonaktifkan_produk,
    simpan_transaksi,
    get_riwayat_transaksi,
    get_detail_transaksi
)

class ProdukInput(BaseModel):
    nama: str
    harga: int = Field(gt=0)
    stok: int = Field(ge=0)

    @field_validator("nama")
    @classmethod
    def validasi_nama(cls, nilai):
        if not nilai.strip():
            raise ValueError("Nama produk tidak boleh kosong.")

        return nilai.strip()

class DetailTransaksiInput(BaseModel):
    produk_id: int
    jumlah: int = Field(gt=0)

class TransaksiInput(BaseModel):
    items: list[DetailTransaksiInput] = Field(min_length=1)
    uang_dibayar: int = Field(ge=0)

class PertanyaanAI(BaseModel):
    pertanyaan: str = Field(min_length=1, max_length=1000)

    @field_validator("pertanyaan")
    @classmethod
    def validasi_pertanyaan(cls, nilai):
        if not nilai.strip():
            raise ValueError("Pertanyaan tidak boleh kosong.")
        return nilai.strip()

app = FastAPI()
OLLAMA_URL = os.getenv(
    "OLLAMA_URL",
    "http://172.30.240.1:11434/api/chat"
)

@app.get("/")
def halaman_utama():
    return {
        "pesan": "API Kasir AI berhasil dijalankan!"
    }

@app.get("/produk")
def tampilkan_produk():
    produk = get_products()
    return produk

@app.get("/produk/{produk_id}")
def tampilkan_produk_berdasarkan_id(produk_id: int):
    produk = get_product_by_id(produk_id)

    if produk is None:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    return produk

@app.post("/produk", status_code=201)
def tambah_produk(produk: ProdukInput):
    produk_id = simpan_produk(
        produk.nama,
        produk.harga,
        produk.stok
    )

    produk_baru = get_product_by_id(produk_id)

    return {
        "pesan": "Produk berhasil ditambahkan",
        "data": produk_baru
    }

@app.put("/produk/{produk_id}")
def ubah_produk(produk_id: int, produk: ProdukInput):
    produk_lama = get_product_by_id(produk_id)

    if produk_lama is None:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")

    update_produk(
        produk_id,
        produk.nama,
        produk.harga,
        produk.stok
    )

    produk_diperbarui = get_product_by_id(produk_id)

    return {
        "pesan": "Produk berhasil diperbarui",
        "data": produk_diperbarui
    }

@app.delete("/produk/{produk_id}")
def hapus_produk_api(produk_id: int):
    produk = get_product_by_id(produk_id)

    if produk is None:
        raise HTTPException(
            status_code=404,
            detail="Produk tidak ditemukan"
        )

    memiliki_transaksi = produk_memiliki_transaksi(produk_id)

    if memiliki_transaksi:
        nonaktifkan_produk(produk_id)

        return {
            "pesan": "Produk memiliki riwayat transaksi dan berhasil dinonaktifkan",
            "aksi": "dinonaktifkan",
            "id": produk_id
        }

    hapus_produk(produk_id)

    return {
        "pesan": "Produk berhasil dihapus permanen",
        "aksi": "dihapus permanen",
        "id": produk_id
    }

@app.post("/transaksi", status_code=201)
def buat_transaksi(transaksi: TransaksiInput):
    daftar_barang = []
    total = 0
    
    for item in transaksi.items:
        produk = get_product_by_id(item.produk_id)

        if produk is None:
            raise HTTPException(
                status_code=404,
                detail=f"Produk dengan ID {item.produk_id} tidak ditemukan."
            )

        if produk["aktif"] == 0:
            raise HTTPException(
                status_code=400,
                detail=f"Produk {produk['nama']} sudah tidak aktif."
            )

        if item.jumlah <= 0:
            raise HTTPException(
                status_code=400,
                detail="Jumlah barang harus lebih dari 0."
            )

        harga = produk["harga"]
        jumlah = item.jumlah
        subtotal = harga * jumlah

        barang = {
            "produk_id": produk["id"],
            "nama": produk["nama"],
            "harga": harga,
            "jumlah": jumlah,
            "subtotal": subtotal
        }

        daftar_barang.append(barang)
        total += subtotal

    uang_diterima = transaksi.uang_dibayar

    if uang_diterima < total:
        raise HTTPException(
            status_code=400,
            detail="Uang pembayaran kurang."
        )

    kembalian = uang_diterima - total

    try:
        transaksi_id = simpan_transaksi(
            daftar_barang,
            total,
            uang_diterima,
            kembalian
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    return {
        "pesan": "Transaksi berhasil disimpan",
        "transaksi_id": transaksi_id,
        "total": total,
        "uang_diterima": uang_diterima,
        "kembalian": kembalian
    }

@app.get("/transaksi")
def baca_riwayat_transaksi():
    riwayat = get_riwayat_transaksi()

    return riwayat

@app.get("/transaksi/{transaksi_id}")
def baca_detail_transaksi(transaksi_id: int):
    detail = get_detail_transaksi(transaksi_id)

    if not detail:
        raise HTTPException(
            status_code=404,
            detail="Transaksi tidak ditemukan."
        )

    return detail


@app.post("/assistant")
def tanya_ai(data: PertanyaanAI):
    ringkasan = get_ringkasan_penjualan()
    analisis_produk = get_data_analisis_produk()
    penjualan_7_hari = get_data_penjualan_produk(7)
    omzet_harian = get_omzet_harian()

    produk_terlaris = max(
        analisis_produk,
        key=lambda produk: produk["total_terjual"],
        default=None
    )

    produk_pendapatan_tertinggi = max(
        analisis_produk,
        key=lambda produk: produk["total_pendapatan"],
        default=None
    )

    ada_penjualan_7_hari = any(
        produk["total_terjual"] > 0
        for produk in penjualan_7_hari
    )

    if ada_penjualan_7_hari:
        status_penjualan_7_hari = (
            "Ada penjualan dalam 7 hari terakhir."
        )
    else:
        status_penjualan_7_hari = (
            "Tidak ada penjualan dalam 7 hari terakhir."
        )

    konteks = {
        "ringkasan_penjualan_sepanjang_waktu": ringkasan,
        "analisis_produk_sepanjang_waktu": analisis_produk,
        "produk_terlaris_sepanjang_waktu": produk_terlaris,
        "produk_pendapatan_tertinggi_sepanjang_waktu": (
            produk_pendapatan_tertinggi
        ),
        "penjualan_7_hari_terakhir": penjualan_7_hari,
        "status_penjualan_7_hari": status_penjualan_7_hari,
        "omzet_harian": omzet_harian
    }

    instruksi = """
    Kamu adalah asisten AI untuk aplikasi kasir.

    Jawab semua pertanyaan menggunakan bahasa Indonesia.

    ATURAN PENTING:
    1. Gunakan hanya informasi dari data yang diberikan.
    2. Jangan mengarang angka, nama produk, atau informasi penjualan.
    3. Jangan menukar jumlah produk terjual dengan pendapatan.
    4. Jumlah produk terjual menggunakan total_terjual.
    5. Pendapatan produk menggunakan total_pendapatan.
    6. Produk paling laris ditentukan berdasarkan jumlah unit terjual.
    7. Produk dengan pendapatan terbesar ditentukan berdasarkan
        total pendapatan, bukan jumlah unit terjual.
    8. Gunakan hasil produk_terlaris_sepanjang_waktu sebagai
        acuan utama ketika ditanya produk paling laris.
    9. Gunakan hasil produk_pendapatan_tertinggi_sepanjang_waktu
        ketika ditanya produk dengan pendapatan terbesar.
    10. Bedakan data sepanjang waktu dengan data 7 hari terakhir.
    11. Jika tidak ada penjualan dalam 7 hari terakhir,
        katakan bahwa tidak ada penjualan pada periode tersebut.
        Jangan membuat rekomendasi stok berdasarkan penjualan
        yang tidak tersedia.
    12. Jika informasi tidak tersedia, katakan bahwa data
        tidak tersedia.
    13. Jangan mengubah angka yang terdapat dalam data.
    14. Berikan jawaban yang jelas, singkat, dan mudah dipahami.
    15. Jangan pernah menyamakan total_terjual dengan stok.
        total_terjual adalah jumlah unit yang terjual dalam periode tertentu.
        stok adalah jumlah persediaan produk yang tersedia saat ini.
        Keduanya merupakan informasi yang berbeda.
    """

    pesan_pengguna = (
        f"Berikut data penjualan dari database:\n"
        f"{json.dumps(konteks, default=str, ensure_ascii=False)}\n\n"
        f"Pertanyaan pengguna: {data.pertanyaan}"
    )

    payload = {
        "model": "qwen2.5:3b",
        "messages": [
            {"role": "system", "content": instruksi},
            {"role": "user", "content": pesan_pengguna}
        ],
        "stream": False
    }

    permintaan = Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(permintaan, timeout=120) as respons:
            hasil = json.loads(
                respons.read().decode("utf-8")
            )

        jawaban = hasil.get("message", {}).get("content", "")

        if not jawaban:
            raise HTTPException(
                status_code=502,
                detail="AI tidak memberikan jawaban."
            )

        return {
            "pertanyaan": data.pertanyaan,
            "jawaban": jawaban
        }

    except HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama memberikan HTTP error: {error.code}"
        )

    except URLError:
        raise HTTPException(
            status_code=503,
            detail="Tidak dapat terhubung ke Ollama. Pastikan Ollama berjalan."
        )

    except TimeoutError:
        raise HTTPException(
            status_code=504,
            detail="Waktu tunggu respons AI habis."
        )
