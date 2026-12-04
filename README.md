# Proyek Kasir AI

Aplikasi kasir berbasis Python dengan database MySQL, REST API menggunakan FastAPI, analisis penjualan, Machine Learning, dan AI Assistant menggunakan Ollama.

## Fitur Utama

### 1. Sistem Kasir
- Menampilkan daftar produk.
- Melakukan transaksi penjualan.
- Menghitung total belanja, uang pembayaran, dan kembalian.
- Menyimpan transaksi ke database MySQL.
- Mengelola stok produk.

### 2. Analisis Penjualan
- Menampilkan produk terlaris.
- Menampilkan ringkasan penjualan.
- Menghitung pendapatan produk.
- Menganalisis omzet harian.
- Menghitung rata-rata penjualan.
- Menganalisis kebutuhan stok berdasarkan rata-rata penjualan, lead time, dan safety stock.

### 3. Machine Learning
- Mempersiapkan dataset penjualan.
- Memprediksi jumlah penjualan menggunakan Random Forest.
- Membandingkan hasil model dengan metode baseline.
- Memprediksi penjualan produk.
- Memberikan rekomendasi produk menggunakan algoritma Apriori.

### 4. AI Assistant
- Menjawab pertanyaan mengenai data penjualan.
- Menggunakan data aktual dari database sebagai konteks jawaban.
- Menggunakan model Qwen 2.5 3B melalui Ollama.
- Terintegrasi dengan REST API melalui endpoint `/assistant`.

## Teknologi yang Digunakan

| Teknologi | Kegunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| MySQL | Database |
| FastAPI | REST API |
| Pydantic | Validasi data API |
| Pandas | Pengolahan data |
| Matplotlib | Visualisasi data |
| Scikit-learn | Machine Learning |
| MLxtend | Algoritma Apriori |
| Ollama | Menjalankan model AI lokal |
| Qwen 2.5 3B | Model bahasa untuk AI Assistant |
| Git & GitHub | Version control |

## Struktur Proyek

```text
proyek-kasir-ai/
│
├── machine_learning/
│   ├── persiapan_data.py
│   ├── prediksi_penjualan.py
│   ├── prediksi_produk.py
│   └── rekomendasi_produk.py
│
├── .gitignore
├── .README.md
├── analisis_penjualan.py
├── api.py
├── cek_database.py
├── cek_riwayat.py
├── cek_stok.py
├── database.py
├── main.py
├── requirements.txt
├── utils.py
│
├── test_api.py
├── test_utils.py
├── test_validasi_database.py
└── test_validasi_transaksi.py
```

Keterangan:
- `main.py`: Program utama aplikasi kasir.
- `database.py`: Koneksi database dan operasi data.
- `api.py`: REST API dan integrasi AI Assistant.
- `analisis_penjualan.py`: Analisis penjualan dan kebutuhan stok.
- `utils.py`: Fungsi pendukung aplikasi.
- `machine_learning/`: Modul persiapan data, prediksi, dan rekomendasi produk.
- `test_api.py`: Pengujian otomatis API.
- `test_utils.py`: Pengujian otomatis fungsi utilitas.
- `test_validasi_database.py`: Skrip pengujian validasi database.
- `test_validasi_transaksi.py`: Skrip pengujian validasi transaksi.
- `cek_database.py`, `cek_riwayat.py`, dan `cek_stok.py`: Skrip untuk memeriksa data database.

## Persiapan dan Instalasi

### 1. Clone Repository

```bash
git clone https://github.com/mugi-raharjo/proyek-kasir-ai.git
cd proyek-kasir-ai
```

### 2. Buat Virtual Environment

```bash
python -m venv .venv
```

Aktifkan virtual environment.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Linux / WSL:

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Daftar dependencies:

```text
mysql-connector-python
python-dotenv
pandas
matplotlib
fastapi[standard]
scikit-learn
mlxtend
```

### 4. Konfigurasi Database

Buat database MySQL dengan nama:

```sql
CREATE DATABASE db_kasir;
```

Buat file `.env` di direktori utama proyek:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=db_kasir
```

Sesuaikan konfigurasi dengan MySQL yang digunakan.

Catatan: File `.env` berisi konfigurasi lokal dan tidak boleh diunggah ke GitHub.

## Menjalankan Aplikasi

### 1. Program Kasir

```bash
python main.py
```

### 2. Analisis Penjualan

```bash
python analisis_penjualan.py
```

### 3. Machine Learning

Persiapan dataset:

```bash
python -m machine_learning.persiapan_data
```

Prediksi penjualan:

```bash
python -m machine_learning.prediksi_penjualan
```

Prediksi produk:

```bash
python -m machine_learning.prediksi_produk
```

Rekomendasi produk:

```bash
python -m machine_learning.rekomendasi_produk
```

## Menjalankan REST API

Jalankan server FastAPI:

```bash
python -m uvicorn api:app --reload
```

API berjalan pada alamat:

```text
http://127.0.0.1:8000
```

Dokumentasi interaktif API:

```text
http://127.0.0.1:8000/docs
```

### Daftar Endpoint API

| Method | Endpoint | Keterangan |
|---|---|---|
| GET | `/` | Informasi API |
| GET | `/produk` | Menampilkan semua produk |
| GET | `/produk/{produk_id}` | Menampilkan produk berdasarkan ID |
| POST | `/produk` | Menambahkan produk |
| PUT | `/produk/{produk_id}` | Memperbarui produk |
| DELETE | `/produk/{produk_id}` | Menghapus atau menonaktifkan produk |
| POST | `/transaksi` | Membuat transaksi |
| GET | `/transaksi` | Menampilkan riwayat transaksi |
| GET | `/transaksi/{transaksi_id}` | Menampilkan detail transaksi |
| POST | `/assistant` | Mengajukan pertanyaan kepada AI Assistant |

### Validasi API

API menerapkan validasi untuk menjaga konsistensi data, antara lain:

- Nama produk tidak boleh kosong.
- Harga produk harus lebih dari nol.
- Stok tidak boleh negatif.
- Jumlah produk dalam transaksi harus lebih dari nol.
- Pembayaran harus mencukupi total transaksi.
- Transaksi harus menggunakan produk yang valid dan memiliki stok mencukupi.

Penghapusan produk juga mempertimbangkan riwayat transaksi. Produk yang sudah memiliki riwayat transaksi akan dinonaktifkan, bukan dihapus secara permanen.

## AI Assistant dengan Ollama

AI Assistant menggunakan Ollama untuk menjalankan model Qwen 2.5 3B secara lokal.

Pastikan Ollama sudah terpasang dan model tersedia:

```bash
ollama pull qwen2.5:3b
```

Jalankan model:

```bash
ollama run qwen2.5:3b
```

Pastikan server Ollama aktif dan dapat diakses oleh aplikasi API.

Jalankan Ollama di terminal terpisah dari server FastAPI. Pastikan server Ollama dapat diakses oleh aplikasi API sebelum menggunakan endpoint /assistant.

Untuk mengajukan pertanyaan, gunakan endpoint:

```text
POST /assistant
```

Contoh request:

```json
{
  "pertanyaan": "Produk apa yang paling banyak terjual sepanjang waktu?"
}
```

Contoh bentuk response:

```json
{
  "pertanyaan": "Produk apa yang paling banyak terjual sepanjang waktu?",
  "jawaban": "Produk Pensil dengan total terjual 30 unit sepanjang waktu."
}
```

AI Assistant menggunakan informasi penjualan yang diperoleh dari database sebagai konteks untuk membantu menjawab pertanyaan.

Catatan: Konfigurasi alamat server Ollama perlu disesuaikan dengan lingkungan tempat aplikasi dijalankan, khususnya jika API berjalan di WSL sedangkan Ollama berjalan di Windows.

## Pengujian

### 1. Menjalankan Pengujian Otomatis

Jalankan seluruh pengujian otomatis dengan perintah:

```bash
python -m unittest discover -v
```

Pengujian otomatis mencakup:
- Pengujian endpoint API.
- Pengujian fungsi utilitas.

### 2. Pengujian Validasi Database dan Transaksi

Skrip pengujian manual:

```bash
python test_validasi_database.py
```

```bash
python test_validasi_transaksi.py
```

### 3. Pemeriksaan Database

Untuk memeriksa isi database, jalankan:

```bash
python cek_database.py
```

```bash
python cek_riwayat.py
```

```bash
python cek_stok.py
```

## Catatan Pengembangan

Proyek ini dikembangkan sebagai proyek portofolio untuk mempelajari dan menerapkan konsep:

- Pemrograman Python.
- Pengelolaan database MySQL dan SQL.
- REST API menggunakan FastAPI.
- Validasi dan pengujian aplikasi.
- Analisis data penjualan.
- Machine Learning untuk prediksi.
- Association Rule Mining menggunakan Apriori.
- Integrasi Large Language Model (LLM) menggunakan Ollama.

Model prediksi masih merupakan prototipe dan perlu dikembangkan serta dievaluasi menggunakan data yang lebih banyak agar hasil prediksinya semakin baik.

---

Repository: https://github.com/mugi-raharjo/proyek-kasir-ai