# Proyek Kasir AI

Aplikasi kasir berbasis Python dengan database MySQL, REST API menggunakan FastAPI, analisis penjualan, Machine Learning, dan AI Assistant menggunakan Ollama.

Aplikasi operasional memiliki dua role: `admin` dan `cashier`. Frontend
menampilkan dashboard dan navigasi sesuai role; backend memeriksa sesi, role,
serta CSRF pada setiap operasi sensitif. Database aplikasi saat ini dikunci
ke `db_kasir`; koneksi dengan `DB_NAME` lain ditolak.

## Fitur Utama

### 1. Sistem Kasir
- Menampilkan daftar produk.
- Melakukan transaksi penjualan.
- Menghitung total belanja, uang pembayaran, dan kembalian.
- Menyimpan transaksi ke database MySQL.
- Mengelola stok produk.
- Riwayat kasir dibatasi pada transaksi milik akun yang sedang masuk.

### 2. Dashboard Admin dan Produk
- KPI aktual: produk aktif, stok rendah (≤ 5), jumlah transaksi, omzet, dan
  rata-rata transaksi.
- Pengelolaan produk aktif/nonaktif, harga, stok, dan penonaktifan yang menjaga
  histori transaksi.
- Grafik omzet, jumlah transaksi harian, dan produk terlaris menggunakan
  Chart.js dari CDN versi 4.4.7.
- Filter periode untuk analisis dan pencarian/filter tanggal riwayat transaksi.

### 3. Manajemen Pengguna
- Pembuatan akun admin melalui formulir admin; manajemen kasir khusus dengan
  nama, email, password awal, pencarian, filter status, edit, aktivasi, dan
  reset password.
- Role akun kasir ditetapkan backend; operasi kasir tidak mengizinkan perubahan
  role atau penghapusan fisik.
- Hash Argon2id sesuai implementasi aplikasi; perubahan password atau
  penonaktifan mencabut sesi.
- Tidak ada penghapusan fisik akun dari UI. Admin tidak dapat menonaktifkan
  dirinya sendiri atau admin aktif terakhir.

### 4. Analisis Penjualan
- Menampilkan produk terlaris.
- Menampilkan ringkasan penjualan.
- Menghitung pendapatan produk.
- Menganalisis omzet harian.
- Menghitung rata-rata penjualan.
- Menganalisis kebutuhan stok berdasarkan rata-rata penjualan, lead time, dan safety stock.

### 5. Machine Learning
- Mempersiapkan dataset penjualan.
- Memprediksi jumlah penjualan per produk menggunakan moving average tiga hari.
- Menampilkan MAE walk-forward dan baseline naive jika tersedia data evaluasi.
- Memberikan rekomendasi produk menggunakan algoritma Apriori.

### 6. AI Assistant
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
| Chart.js 4.4.7 | Grafik dashboard dan analisis melalui CDN pinned |
| Git & GitHub | Version control |

## Struktur Proyek

```text
proyek-kasir-ai/
│
├── analisis_penjualan.py
├── api.py
├── cek_database.py
├── cek_riwayat.py
├── cek_stok.py
├── database.py
├── main.py
├── auth.py
├── password_hashing.py
├── user_management.py
├── provision_admin.py
├── provision_cashier.py
├── requirements.txt
├── test_api.py
├── test_admin_features.py
├── test_machine_learning_pos.py
├── test_user_management.py
├── test_provision_cashier.py
├── test_utils.py
├── test_validasi_database.py
├── test_validasi_transaksi.py
├── utils.py
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── migrations/
│   └── 002_admin_cashier_final.sql
│
├── machine_learning/
│   ├── persiapan_data.py
│   ├── prediksi_penjualan.py
│   ├── prediksi_produk.py
│   └── rekomendasi_produk.py
│
└── README.md
```

`migrations/002_admin_cashier_final.sql` adalah prosedur lama yang dikunci ke
`db_kasir_auth_test`; jangan jalankan pada `db_kasir`. Rancangan baru
`migrations/003_auth_schema_db_kasir.sql` menyiapkan tabel auth kosong dan
relasi nullable transaksi khusus `db_kasir`, tetapi belum dijalankan. Metadata
yang diberikan operator menunjukkan `app_users`, `app_sessions`, dan
`transaksi.user_id` belum ada. `001_auth_role_migration.sql` adalah draft yang
disupersesi dan tidak boleh digunakan.

Keterangan:
- `main.py`: Program utama aplikasi kasir.
- `database.py`: Koneksi database dan operasi data.
- `api.py`: REST API dan integrasi AI Assistant.
- `analisis_penjualan.py`: Analisis penjualan dan kebutuhan stok.
- `utils.py`: Fungsi pendukung aplikasi.
- `machine_learning/`: Modul persiapan data, prediksi, dan rekomendasi produk.
- `frontend/index.html`: Halaman login dan dashboard admin/kasir.
- `frontend/style.css`: Tampilan dan tata letak website.
- `frontend/script.js`: Memuat produk, mengelola keranjang dan checkout, mencetak struk, serta berkomunikasi dengan API untuk transaksi dan AI Assistant.
- `test_api.py`: Pengujian API berbasis mock; tes lama yang membutuhkan MySQL dilewati.
- `test_utils.py`: Pengujian otomatis fungsi utilitas.
- `test_validasi_database.py`: Skrip pengujian validasi database.
- `test_validasi_transaksi.py`: Skrip pengujian validasi transaksi.
- `cek_database.py`, `cek_riwayat.py`, dan `cek_stok.py`: Skrip untuk memeriksa data database.
- `requirements.txt`: Daftar dependencies Python.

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

Target aplikasi adalah `db_kasir`. Aplikasi menolak `DB_NAME` yang kosong atau
bukan `db_kasir`; tidak ada fallback ke `db_kasir_auth_test` atau
`db_kasir_test`.

Metadata skema yang diberikan menunjukkan tabel bisnis `produk`, `transaksi`,
dan `detail_transaksi` tersedia, tetapi tabel autentikasi `app_users` dan
`app_sessions` serta `transaksi.user_id` belum ada. Pekerjaan ini tidak membuka
koneksi database. Jangan membuat data contoh, menganggap fitur login siap,
atau menjalankan provisioning sebelum skema auth dipersiapkan dan diverifikasi
manual. Jangan memindahkan atau menghapus riwayat transaksi.

Buat file `.env` di direktori utama proyek:

```env
DB_HOST=<host-mysql>
DB_PORT=3306
DB_USER=<username>
DB_PASSWORD=<password>
DB_NAME=db_kasir
OLLAMA_URL=http://<host-ollama-yang-dapat-dijangkau>:11434/api/chat
OLLAMA_MODEL=qwen2.5:3b
```

Ganti nilai dalam tanda `<...>` dengan konfigurasi lokal yang sesuai. Backend
hanya mengizinkan `DB_NAME=db_kasir`. `OLLAMA_URL` adalah alamat API
Ollama yang dapat dijangkau oleh backend.

File `.env` berisi konfigurasi lokal. Jangan memasukkan kredensial nyata ke dokumentasi atau mengunggah file `.env` ke GitHub.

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

### Menjalankan Frontend Website

Pastikan backend FastAPI sudah aktif, lalu jalankan server frontend dari direktori utama proyek:

```bash
python -m http.server 5500 --directory frontend
```

Buka website melalui:

```text
http://127.0.0.1:5500
```

Frontend mengambil produk, mengirim transaksi, dan mengirim pertanyaan AI ke backend di `http://127.0.0.1:8000`. Karena itu, backend harus tetap berjalan saat website digunakan. Jalankan backend dan server frontend di terminal terpisah.

Grafik memakai Chart.js 4.4.7 dari jsDelivr CDN. Browser harus dapat mengakses
CDN tersebut; bila tidak, panel tetap menampilkan metrik dan status, tetapi
grafik tidak dirender.

### Daftar Endpoint API

| Method | Endpoint | Keterangan |
|---|---|---|
| GET | `/` | Informasi API |
| POST | `/auth/login` | Membuat sesi admin atau kasir |
| GET | `/auth/me` | Menampilkan identitas dari sesi aktif |
| POST | `/auth/logout` | Mencabut sesi aktif |
| GET | `/produk` | Menampilkan produk aktif kepada staff yang login |
| GET | `/produk/{produk_id}` | Menampilkan produk kepada staff yang login |
| GET | `/admin/status` | Status koneksi, tabel/kolom wajib, jumlah produk/transaksi, dan waktu transaksi terbaru (admin-only) |
| GET | `/admin/produk` | Daftar semua produk, termasuk nonaktif |
| PATCH | `/admin/produk/{produk_id}/status?aktif=true|false` | Mengaktifkan/menonaktifkan produk |
| GET | `/admin/dashboard` | KPI dan tren aktual khusus admin |
| GET | `/admin/analisis?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD` | Analisis aktual terfilter khusus admin |
| GET/POST | `/admin/pengguna` | Daftar akun dan membuat akun admin |
| PATCH | `/admin/pengguna/{user_id}/email` | Mengubah email |
| PATCH | `/admin/pengguna/{user_id}/status` | Mengaktifkan/menonaktifkan dan mencabut sesi |
| POST | `/admin/pengguna/{user_id}/reset-password` | Reset password Argon2id dan cabut sesi |
| GET | `/admin/kasir?q=...&is_active=true|false` | Pencarian/filter dan daftar akun kasir tanpa data rahasia |
| POST | `/admin/kasir` | Membuat akun kasir; role `cashier` ditetapkan server-side |
| PATCH | `/admin/kasir/{user_id}` | Mengubah nama dan email akun kasir |
| PATCH | `/admin/kasir/{user_id}/status` | Soft-deactivate/activate dan mencabut sesi saat dinonaktifkan |
| POST | `/admin/kasir/{user_id}/reset-password` | Reset Argon2id dan mencabut sesi |
| GET | `/admin/prediksi` | Prediksi moving average khusus admin |
| POST | `/admin/rekomendasi` | Rekomendasi Apriori khusus admin dengan CSRF |
| POST | `/produk` | Menambahkan produk |
| PUT | `/produk/{produk_id}` | Memperbarui produk |
| DELETE | `/produk/{produk_id}` | Menghapus atau menonaktifkan produk |
| POST | `/produk/{produk_id}/stok` | Menambah atau mengurangi stok |
| POST | `/transaksi` | Membuat transaksi oleh kasir dengan CSRF |
| GET | `/transaksi?from_date=...&to_date=...&q=...` | Riwayat dan pencarian khusus admin |
| GET | `/transaksi/milik-saya?from_date=...&to_date=...` | Riwayat kasir yang login |
| GET | `/transaksi/milik-saya/{transaksi_id}` | Detail transaksi milik kasir |
| GET | `/transaksi/{transaksi_id}` | Detail transaksi khusus admin |
| POST | `/assistant` | AI Assistant dengan konteks sesuai role |

Dashboard memuat data aktual dari database dan memiliki empty state jika belum
ada transaksi/produk. Grafik omzet dan transaksi harian, produk terlaris, serta
kontribusi pendapatan dirender oleh Chart.js. Prediksi moving average tidak
ditampilkan bila riwayat per produk kurang dari tiga hari; MAE dan baseline
memerlukan setidaknya satu observasi walk-forward. Apriori meminta setidaknya
tiga transaksi. AI admin dan kasir mendapat konteks sesuai otorisasi masing-
masing; kegagalan Ollama dilaporkan ke pengguna.

### Validasi API

API menerapkan validasi untuk menjaga konsistensi data, antara lain:

- Nama produk tidak boleh kosong.
- Harga produk harus lebih dari nol.
- Stok tidak boleh negatif.
- Jumlah produk dalam transaksi harus lebih dari nol.
- Pembayaran harus mencukupi total transaksi.
- Transaksi harus menggunakan produk yang valid dan memiliki stok mencukupi.

Penghapusan produk juga mempertimbangkan riwayat transaksi. Produk yang sudah memiliki riwayat transaksi akan dinonaktifkan, bukan dihapus secara permanen.

### Menjalankan test aman

Test berikut memakai dependency override, mock, atau koneksi tiruan. Jalankan
dari PowerShell agar `python-dotenv` tidak membaca `.env`; test database nyata,
migrasi, dan provisioning tidak termasuk dalam perintah ini:

```powershell
$env:PYTHON_DOTENV_DISABLED = "1"
python -m unittest test_admin_features test_user_management test_machine_learning_pos test_auth test_password_hashing test_database_config test_validasi_transaksi test_validasi_database test_utils test_api test_provision_admin test_provision_cashier
python -m compileall -q .
git diff --check
```

Test yang memerlukan MySQL tidak dijalankan dalam validasi aman ini. Jangan
menjalankan provisioning atau migrasi sebagai bagian dari test.

Operasi admin memerlukan sesi admin; checkout hanya untuk sesi kasir. Checkout,
mutasi produk, manajemen akun, rekomendasi admin, AI assistant, dan logout
memerlukan token CSRF.
Riwayat kasir difilter menggunakan pemilik transaksi dari sesi backend.
Cookie sesi menggunakan `HttpOnly`, `Secure`, dan `SameSite=Strict`.
Assistant kasir hanya menerima konteks katalog aktif dan, saat ditanya tentang
transaksi, riwayat yang dimiliki oleh sesi kasir tersebut. Assistant admin
memakai konteks analisis, prediksi, atau aturan Apriori aktual sesuai pertanyaan.

Repository autentikasi dan manajemen akun memetakan tabel `app_users` dan
`app_sessions`; API manajemen pengguna hanya dapat diakses admin.
`password_hashing.py` menyediakan pembuatan dan verifikasi hash dengan Argon2id
dari profil RFC 9106 LOW_MEMORY pada `argon2-cffi` (3 iterasi, 65536 KiB,
paralelisme 4, salt 16 byte, hash 32 byte). Login memakai verifier ini dan
hanya menerima hash Argon2id dengan profil tersebut. Hash lama, rusak, atau
dengan format/parameter lain ditolak; tidak ada fallback atau migrasi otomatis.
Akun admin perlu diprovisikan atau di-reset menggunakan hash Argon2id ini agar
dapat login. Endpoint terlindungi menolak tanpa sesi. Tes menginjeksikan
repository tiruan hanya melalui dependency override di test.

### Provisioning admin dan kasir

Password dimasukkan dua kali melalui prompt `getpass`; password tidak diterima
sebagai argumen. Target database dikunci ke `db_kasir` dan diverifikasi sebelum
transaksi. Jangan jalankan provisioning sebelum skema auth tersedia dan telah
diverifikasi manual. Buat akun baru dengan:

```text
python provision_admin.py create --email admin@example.test
```

Provision akun kasir dengan:

```text
python provision_cashier.py create --email cashier@example.test
```

Password admin/kasir diminta dua kali secara interaktif; password tidak diterima
sebagai argumen. Provisioning memverifikasi database aktif dan hanya menerima
`db_kasir`; email yang telah digunakan ditolak.

Reset hanya berjalan dengan flag eksplisit dan konfirmasi email interaktif:

```text
python provision_admin.py reset --email admin@example.test --confirm-reset
```

Periksa akun koneksi, database aktif, dan grants tanpa memilih database atau
mengubah data dengan:

```text
python provision_admin.py diagnose
```

Diagnostik hanya menjalankan `SELECT USER(), CURRENT_USER(), DATABASE()` dan
`SHOW GRANTS`. Klausa autentikasi yang mungkin ikut muncul pada keluaran grant
disamarkan.

Provisioning menolak email yang sudah ada. Reset hanya memperbarui akun ber-role
admin dan mencabut sesi yang belum dicabut; role dan status akun tidak diubah.
Jangan jalankan perintah ini sebelum memastikan konfigurasi database uji yang
dipakai.

### Persiapan skema dan uji login

Rancangan `migrations/003_auth_schema_db_kasir.sql` telah dibuat tetapi belum
dijalankan. Semua perintah mutasi di dalamnya dikomentari; mengeksekusi seluruh
file hanya menjalankan preflight read-only dan session-variable assignments.
Operator harus menyalin dan menjalankan blok DDL secara manual, satu tahap
setelah hasil tahap sebelumnya ditinjau. File lama `002_admin_cashier_final.sql`
khusus `db_kasir_auth_test` dan tidak kompatibel untuk target utama.

Urutan pelaksanaan setelah persetujuan operator:

1. Hentikan backend, worker, dan seluruh proses yang menulis ke `db_kasir`.
2. Buat backup penuh dengan akun database yang berizin baca, simpan di lokasi
   terenkripsi/terbatas di luar repository, lalu verifikasi hash dan uji restore
   ke sandbox sebelum migrasi. Contoh PowerShell (tidak dijalankan oleh aplikasi):

   ```powershell
   mysqldump --host=<host> --port=3306 --user=<user> --password `
     --single-transaction --routines --triggers --events --databases db_kasir `
     --result-file="C:\secure-backups\db_kasir_before_auth.sql"
   ```

   Opsi `--password` meminta password secara interaktif; jangan menaruh password
   di argumen atau menyimpan dump di repository.
3. Jalankan hanya Stage 0 read-only pada satu koneksi ke `db_kasir`. Cocokkan
   nama database, engine, kolom, trigger, indeks, FK, dan jumlah baseline.
   Hentikan jika tabel auth atau `transaksi.user_id` sudah ada, atau bila
   struktur aktual berbeda/ambigu.
4. Jalankan DDL pembuatan tabel auth kosong secara manual; tidak ada akun atau
   sesi yang disalin dari `db_kasir_auth_test`.
5. Verifikasi tipe, nullability, unique/index, engine, dan FK `app_sessions`
   sebelum menambahkan relasi transaksi.
6. Tambahkan `transaksi.user_id INT NULL DEFAULT NULL` beserta indeks. Pastikan
   semua transaksi lama tetap memiliki `user_id` NULL.
7. Periksa orphan references; tambahkan FK transaksi hanya jika hitungan orphan
   nol dan definisi indeks/kolom cocok.
8. Jalankan postflight di koneksi yang sama. Jumlah produk, stok total,
   transaksi, dan detail harus sama; tidak ada akun/sesi yang tersalin.
9. Jika seluruh hasil cocok, provision admin baru secara interaktif dengan
   `python provision_admin.py create --email <email>`. Jangan memakai hash atau
   menyalin akun admin dari database uji. Setelah itu buat akun kasir melalui UI
   admin atau provisioning kasir interaktif.
10. Nyalakan aplikasi hanya setelah postflight dan login admin terverifikasi.

DDL MySQL dapat melakukan implicit commit; `ROLLBACK` tidak membatalkan DDL
yang sudah berhasil. Jika tahap gagal, hentikan writer, jangan jalankan ulang
secara membabi buta, dan gunakan forward repair yang ditinjau DBA atau prosedur
restore backup yang telah disetujui. Jangan menjalankan `DROP`/`TRUNCATE` untuk
pemulihan otomatis.

Tes statis untuk file migrasi:

```powershell
python -m unittest -v test_migration_db_kasir
```

Tes integrasi dalam file yang sama hanya berjalan dengan opt-in eksplisit pada
database disposable bernama tepat `db_kasir_migration_test`. DBA harus
menyiapkannya terpisah dengan tabel bisnis InnoDB dan fixture sintetis; tes
menolak target lain, tidak membaca `.env`, dan tidak membersihkan tabel setelah
DDL. Buat ulang sandbox kosong secara manual sebelum pengulangan. Setelah
persiapan sandbox dan persetujuan khusus:

```powershell
$env:KASIR_MIGRATION_TESTS = '1'
$env:DB_NAME = 'db_kasir_migration_test'
python -m unittest -v test_migration_db_kasir
```

Tes integrasi belum dijalankan karena SQL mutasi dilarang pada tahap ini.

Setelah skema disetujui, diterapkan manual, dan diverifikasi, jalankan API dan frontend di
dua terminal:

```text
python -m uvicorn api:app --reload
python -m http.server 5500 --directory frontend
```

Buka `http://127.0.0.1:5500`, pilih **Login Admin** dan uji dashboard admin,
kemudian logout dan pilih **Login Kasir** untuk menguji POS serta riwayat
kasirnya. Pastikan kasir ditolak pada endpoint admin dan AI kasir hanya mendapat
konteks katalog; login admin harus melihat konteks analitik. Migration tidak
mengubah hash admin. Login admin lama hanya tetap bekerja jika hash akun itu
sudah sesuai profil Argon2id yang diterima; hash tak dikenal tetap fail-closed.

## AI Assistant dengan Ollama

AI Assistant menggunakan Ollama untuk menjalankan model Qwen 2.5 3B secara lokal.

Pastikan Ollama sudah terpasang dan model tersedia:

```bash
ollama pull qwen2.5:3b
```

#### Windows

Jalankan aplikasi atau service Ollama di Windows, lalu dari PowerShell jalankan:

```bash
ollama run qwen2.5:3b
```

Pastikan Ollama tetap aktif dan `OLLAMA_URL` pada `.env` mengarah ke endpoint Ollama yang dapat diakses backend.

#### WSL

Jika backend dan Ollama sama-sama berjalan di WSL, gunakan alamat localhost Ollama pada WSL, misalnya:

```env
OLLAMA_URL=http://localhost:11434/api/chat
```

Jika backend berjalan di WSL sedangkan Ollama berjalan di Windows, `localhost` hanya dapat digunakan bila konfigurasi jaringan WSL meneruskan koneksi tersebut. Jika tidak, gunakan alamat host Windows yang benar-benar dapat dijangkau dari WSL. Alamatnya bergantung pada konfigurasi jaringan mesin; periksa gateway atau konfigurasi jaringan WSL, jangan menyalin IP dari contoh yang tidak sesuai. Pastikan Ollama menerima koneksi dari WSL dan firewall Windows mengizinkannya, tanpa membuka akses lebih luas dari yang diperlukan.

Jalankan Ollama terpisah dari server FastAPI. Pastikan server Ollama dapat diakses backend sebelum menggunakan endpoint `/assistant`.
Model memakai `OLLAMA_MODEL` (default `qwen2.5:3b`), sehingga model proyek
yang sudah digunakan tetap sama kecuali operator mengonfigurasikannya secara
eksplisit. Request AI dibatasi 60 detik di backend dan 65 detik di browser;
timeout mengembalikan pesan yang jelas dan pertanyaan tetap tersedia untuk
dikirim ulang. Pertanyaan operasional yang sudah didukung oleh jawaban
deterministik tetap dapat dijawab tanpa Ollama; pertanyaan lain tidak diberi
jawaban buatan saat layanan AI gagal.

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

Tes mock autentikasi, provisioning, otorisasi, transaksi, dan AI:

```bash
python -m unittest -v test_auth test_provision_admin test_provision_cashier test_password_hashing test_database_config test_api.TestAdminEndpointsFailClosed test_api.TestAdminProdukDenganOtorisasi test_api.TestTransaksiDatabaseAdmin test_api.TestAssistantAPI test_validasi_transaksi
```

Tes auth, provisioning, otorisasi, transaksi, dan AI yang memakai mock dapat
dijalankan tanpa koneksi database. Untuk validasi aman, jalankan suite dengan
`dotenv.load_dotenv` dinonaktifkan dan `mysql.connector.connect` diblokir;
sertakan hanya kelas API berbasis mock, bukan `TestProdukAPI` yang membutuhkan
database. Tes integrasi menggunakan `get_test_connection()` dan hanya boleh
ditujukan ke `db_kasir_auth_test` sebagai database uji terpisah; jangan gunakan
tes integrasi tersebut untuk memverifikasi `db_kasir`. Jangan menjalankan tes
yang membuka MySQL dalam validasi aman ini. Jangan membuat database, menjalankan
migrasi, atau provisioning dari aplikasi secara otomatis.

### Migrasi role dan atribusi transaksi

`migrations/002_admin_cashier_final.sql` menetapkan role akhir `admin` dan
`cashier`, serta menambahkan `transaksi.user_id INT NULL` dengan foreign key ke
`app_users.id` bila kolom itu belum tersedia. Migrasi tidak menghapus transaksi
atau detailnya dan tidak memperbarui baris admin. Akun `customer` yang ada
menjadi kasir nonaktif; sesi customer aktif dicabut. Jalankan manual dan hanya
setelah backup, preflight, maintenance window, serta review struktur target.
Ikuti stage dan cabang berdasarkan hasil preflight; jangan mengeksekusi seluruh
file sekaligus. Hak yang diperlukan adalah `SELECT`, `UPDATE`, dan `ALTER` pada
tabel terkait serta `REFERENCES` pada `app_users` bila server memerlukannya.
Tidak ada pemberian privilege pada file migrasi.

Migrasi hanya mempertahankan hash admin apa adanya. Login admin setelah migrasi
berhasil jika hash yang tersimpan sudah cocok dengan verifier Argon2id aplikasi.
Hash lama yang formatnya tidak dikenal tetap ditolak; reset password admin
eksplisit mungkin diperlukan dan akan mencabut sesi admin.

Jangan jalankan discovery penuh atau tes integrasi produk tanpa meninjau
konfigurasi tes terlebih dahulu; `TestProdukAPI` memerlukan database uji:

```bash
python -m unittest -v test_api.TestProdukAPI
```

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