from database import get_all_products

daftar_produk = get_all_products()

for produk in daftar_produk:
    print(
        produk["id"],
        produk["nama"],
        produk["harga"],
        produk["stok"],
        produk["aktif"]
    )