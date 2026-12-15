# Kasir AI Store

**Aplikasi point of sale berbasis web dengan analisis penjualan, machine learning, dan AI Assistant.**

Kasir AI Store menggabungkan alur kasir dan pengelolaan toko dalam satu aplikasi. Backend FastAPI melayani frontend HTML, CSS, dan JavaScript, menyimpan data pada MySQL `db_kasir`, serta menyediakan analisis berbasis transaksi aktual. Fitur AI generatif menggunakan Ollama secara terpisah dari database.

## Ringkasan

Proyek ini ditujukan untuk membantu operasional toko: kasir dapat memproses penjualan dan melihat transaksi miliknya, sedangkan admin dapat mengelola produk, stok, pengguna, dan memantau kinerja penjualan. Implementasi juga menjadi portofolio penerapan API, autentikasi berbasis role, pemrosesan data, prediksi, association-rule mining, dan integrasi model bahasa lokal.

## Tampilan aplikasi

Screenshot berikut berasal dari aplikasi dan disusun berdasarkan area fitur. Gambar ditampilkan dengan rasio aslinya dan mengikuti lebar konten README.

### Dashboard Admin

Ringkasan operasional dan tampilan dashboard Admin.

![Dashboard Admin](docs/screenshots/dashboard-admin.png)

![Dashboard Admin — grafik dan ringkasan analisis](docs/screenshots/dashboard-admin2.png)

### Manajemen Produk, Stok, dan Pengguna

Tampilan pengelolaan katalog, persediaan, serta akun pengguna dan kasir.

![Manajemen produk](docs/screenshots/manajemen-produk.png)

![Manajemen stok](docs/screenshots/manajement-stok.png)

![Manajemen pengguna — tampilan 1](docs/screenshots/manajemen-pengguna1.png)

![Manajemen pengguna — tampilan 2](docs/screenshots/manajemen-pengguna2.png)

### Analisis dan Prediksi Penjualan

Visualisasi analisis penjualan dan hasil estimasi penjualan.

![Analisis penjualan](docs/screenshots/analisis-penjualan.png)

![Prediksi penjualan](docs/screenshots/prediksi-penjualan.png)

### Rekomendasi Produk

Hasil rekomendasi produk berdasarkan pola transaksi.

![Rekomendasi produk](docs/screenshots/rekomendasi-produk.png)

### AI Assistant

Antarmuka AI Assistant pada area Admin dan kasir.

![AI Assistant Admin](docs/screenshots/ai-assistant-admin.png)

![AI Assistant kasir](docs/screenshots/ai-assistant-kasir.png)

### Aplikasi Kasir dan Transaksi

Urutan tampilan kasir dari katalog produk, keranjang dan pembayaran, checkout berhasil beserta struk, hingga riwayat transaksi.

![Katalog produk kasir](docs/screenshots/transaksi-kasir1.png)

![Keranjang kasir: Pensil, total Rp3.000, pembayaran Rp5.000](docs/screenshots/transaksi-kasir2.png)

![Checkout berhasil dan struk transaksi](docs/screenshots/tampilan-kasir-co.png)

![Riwayat transaksi](docs/screenshots/riwayat-transaksi.png)

![Riwayat transaksi kasir](docs/screenshots/riwayat-transaksi-kasir.png)

## Fitur

### Admin

- Dashboard dengan ringkasan operasional, statistik penjualan, dan grafik dari data backend.
- Manajemen produk: tambah, edit, cari, aktifkan/nonaktifkan, dan hapus dengan mempertahankan produk yang memiliki riwayat transaksi.
- Manajemen stok: ringkasan dan kondisi stok serta penyesuaian melalui endpoint backend.
- Riwayat dan detail transaksi dengan pencarian dan filter tanggal.
- Analisis penjualan berdasarkan rentang tanggal.
- Prediksi unit penjualan per produk.
- Rekomendasi produk berdasarkan pola transaksi.
- Manajemen akun admin dan kasir, termasuk status akun dan reset password.
- AI Assistant dengan konteks analisis yang dibatasi sesuai role.

### Cashier

- Melihat katalog produk aktif.
- Mengelola keranjang, menghitung pembayaran dan kembalian, melakukan checkout, serta menampilkan struk.
- Melihat riwayat dan detail transaksi milik akun yang sedang masuk.
- Menggunakan AI Assistant dengan konteks yang dibatasi sesuai otorisasi kasir.

### Fitur analitik dan AI

- **AI Assistant:** data kontekstual berasal dari backend dan database aplikasi. Pertanyaan operasional tertentu dijawab dengan perhitungan deterministik; pertanyaan lain dapat diteruskan ke model lokal Ollama. Ketersediaan jawaban generatif bergantung pada layanan Ollama yang dapat dijangkau backend.
- **Prediksi penjualan:** endpoint Admin menggunakan moving average tiga hari dari penjualan harian per produk. Prediksi hanya tersedia jika data produk mencukupi, tidak menghasilkan nilai negatif, dan tanggal prediksi adalah satu hari setelah tanggal data terakhir. MAE dan baseline naive ditampilkan jika tersedia cukup data evaluasi. Hasilnya merupakan estimasi, bukan jaminan penjualan.
- **Rekomendasi produk:** aturan asosiasi Apriori dihitung dari transaksi aktual. Implementasi mensyaratkan sedikitnya tiga transaksi, support minimum 10%, dan confidence minimum 30%; hasil menyertakan support, confidence, dan lift. Jika tidak ada aturan yang memenuhi syarat, API mengembalikan alasan—bukan rekomendasi buatan.

## Teknologi

| Teknologi | Penggunaan |
|---|---|
| Python | Backend, utilitas, analisis, dan machine learning |
| FastAPI | REST API dan dokumentasi OpenAPI |
| MySQL | Penyimpanan produk, stok, transaksi, pengguna, dan sesi |
| `mysql-connector-python` | Koneksi MySQL |
| Pandas | Persiapan dan agregasi data |
| scikit-learn | Eksperimen model pada modul prediksi terpisah |
| MLxtend | Frequent itemsets untuk Apriori |
| Matplotlib | Visualisasi pada modul analisis Python |
| HTML, CSS, JavaScript | Antarmuka web |
| Chart.js 4.4.7 | Grafik dashboard dan analisis melalui jsDelivr CDN |
| Ollama, Qwen 2.5 3B | AI Assistant lokal |
| Argon2id | Hash password |

## Arsitektur dan alur data

```text
Browser (frontend)
       │ HTTP + session cookie + CSRF token
       ▼
FastAPI (api.py)
       ├── autentikasi, role, dan otorisasi
       ├── logika transaksi, analisis, dan AI
       ├── modul machine_learning/
       └── database.py ──► MySQL db_kasir
                         ├── produk
                         ├── transaksi / detail_transaksi
                         ├── app_users
                         └── app_sessions

AI Assistant ──► Ollama yang dapat dijangkau backend (opsional untuk jawaban generatif)
```

Frontend web disajikan sebagai berkas statis dan berkomunikasi dengan FastAPI. Backend membaca dan memperbarui database melalui helper di `database.py`; konfigurasi aplikasi hanya mengizinkan `DB_NAME=db_kasir`. Analisis, prediksi, dan rekomendasi memakai data yang diperoleh dari database, bukan dataset contoh aplikasi.

## Struktur repository

Daftar berikut mencerminkan file yang dilacak Git:

```text
proyek-kasir-ai/
├── .gitignore
├── README.md
├── analisis_penjualan.py
├── api.py
├── auth.py
├── cek_database.py
├── cek_riwayat.py
├── cek_stok.py
├── database.py
├── main.py
├── password_hashing.py
├── provision_admin.py
├── provision_cashier.py
├── requirements.txt
├── user_management.py
├── utils.py
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
├── machine_learning/
│   ├── persiapan_data.py
│   ├── prediksi_penjualan.py
│   ├── prediksi_produk.py
│   └── rekomendasi_produk.py
├── migrations/
│   ├── 001_auth_role_migration.sql
│   ├── 001_auth_role_test_plan.md
│   ├── 002_admin_cashier_final.sql
│   └── 003_auth_schema_db_kasir.sql
├── test_admin_features.py
├── test_api.py
├── test_auth.py
├── test_database_config.py
├── test_machine_learning_pos.py
├── test_migration_db_kasir.py
├── test_password_hashing.py
├── test_provision_admin.py
├── test_provision_cashier.py
├── test_user_management.py
├── test_utils.py
├── test_validasi_database.py
└── test_validasi_transaksi.py
```

Folder `docs/screenshots/` berisi 17 gambar yang tersedia di worktree, tetapi saat ini belum dilacak Git. README menampilkan 16 di antaranya; `transaksi-kasir3.png` tidak ditampilkan karena memperlihatkan keranjang kosong dan tidak menambahkan informasi berbeda. Karena daftar di atas khusus file terlacak, folder tersebut tidak dicantumkan sebagai bagian dari pohon tracked. Agar gambar juga tersedia saat README dibuka di GitHub, aset screenshot perlu ikut ditambahkan ke repository.

`main.py` menyediakan alur kasir berbasis terminal; UI web menggunakan `frontend/` dan `api.py`. Modul `machine_learning/prediksi_penjualan.py` adalah eksperimen Random Forest terpisah; endpoint prediksi aplikasi saat ini memakai moving average di `machine_learning/prediksi_produk.py`.

## Persyaratan sistem

- Linux atau WSL untuk perintah pada panduan ini.
- Python 3.10 atau lebih baru.
- MySQL 8.0 atau lebih baru, dengan skema aplikasi `db_kasir` tersedia.
- Akun MySQL dengan hak minimum yang diperlukan aplikasi.
- Ollama dan model `qwen2.5:3b` jika ingin memakai jawaban AI generatif.
- Browser modern. Browser memerlukan akses ke jsDelivr CDN agar Chart.js dapat dimuat.

## Instalasi

Clone repository, lalu masuk ke direktori proyek:

```bash
git clone https://github.com/mugi-raharjo/proyek-kasir-ai.git
cd proyek-kasir-ai
```

Buat dan aktifkan virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

Pasang dependensi yang tercantum di `requirements.txt`:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

File requirements saat ini mencantumkan `mysql-connector-python`, `python-dotenv`, `argon2-cffi>=23.1.0`, `pandas`, `matplotlib`, `fastapi[standard]`, `scikit-learn`, dan `mlxtend`. Versi selain batas minimum Argon2id belum dipatok dalam file dependensi.

## Konfigurasi lokal

Buat `.env` di direktori root proyek. Contoh berikut berisi placeholder; ganti sesuai lingkungan lokal:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=<username-mysql>
DB_PASSWORD=<password-mysql>
DB_NAME=db_kasir

OLLAMA_URL=http://<host-ollama-yang-dapat-dijangkau-backend>:11434/api/chat
OLLAMA_MODEL=qwen2.5:3b
```

`DB_USER` dan `DB_PASSWORD` wajib dikonfigurasi. `DB_HOST` dan `DB_PORT` secara default menggunakan `localhost` dan `3306`, tetapi dapat ditetapkan eksplisit. Aplikasi menolak nama database selain `db_kasir`; mengganti `DB_NAME` bukan cara untuk memilih database uji. File `.env` diabaikan oleh `.gitignore` dan tidak boleh dimasukkan ke repository.

`OLLAMA_URL` harus menunjuk ke endpoint `/api/chat` yang benar-benar dapat diakses dari proses backend. Jangan menganggap `localhost` selalu tepat: alamatnya berbeda bila backend dan Ollama berjalan di host, container, atau namespace jaringan yang berbeda. Jangan membuka layanan Ollama ke jaringan yang lebih luas dari kebutuhan.

## Status skema dan migrasi

Pada lingkungan proyek yang didokumentasikan, skema autentikasi telah diterapkan secara manual pada `db_kasir`; tabel `app_users` dan `app_sessions` tersedia. Kolom `transaksi.user_id` bertipe nullable. Riwayat transaksi lama dipertahankan dan tidak otomatis diberi pemilik.

Jangan menjalankan migrasi ulang pada database aplikasi yang sudah memiliki skema tersebut. Repository tidak menjalankan migrasi otomatis:

- [`migrations/003_auth_schema_db_kasir.sql`](migrations/003_auth_schema_db_kasir.sql) adalah rencana migrasi manual khusus `db_kasir`. DDL-nya dikomentari sebagai blok untuk ditinjau; perintah yang tidak dikomentari hanya pemeriksaan dan variabel sesi. File ini merupakan referensi implementasi historis, bukan perintah untuk diterapkan ulang pada database yang sudah disiapkan.
- [`migrations/001_auth_role_migration.sql`](migrations/001_auth_role_migration.sql) adalah draft yang telah disupersesi dan mengarah ke skema uji `db_kasir_auth_test`. Jangan gunakan sebagai migrasi aktif.
- [`migrations/002_admin_cashier_final.sql`](migrations/002_admin_cashier_final.sql) adalah migrasi manual untuk `db_kasir_auth_test`, bukan `db_kasir`. Jangan jalankan pada database aplikasi utama.
- [`migrations/001_auth_role_test_plan.md`](migrations/001_auth_role_test_plan.md) adalah rencana pengujian lama yang terkait draft `001`, bukan prosedur setup saat ini.
- [`test_migration_db_kasir.py`](test_migration_db_kasir.py) memiliki tes integrasi opt-in yang mensyaratkan database disposable bernama tepat `db_kasir_migration_test`. Tes tersebut bukan cara untuk memeriksa atau memigrasikan database utama.

Untuk lingkungan baru, siapkan skema melalui proses DBA yang ditinjau dan sesuai database target sebelum membuat akun atau menjalankan aplikasi. Tinjau backup, hak akses, metadata, serta prosedur pemulihan secara terpisah. Jangan menyalin akun atau sesi dari database uji.

## Menjalankan aplikasi

Jalankan backend dari root repository pada terminal pertama:

```bash
source .venv/bin/activate
python -m uvicorn api:app --reload
```

Backend tersedia di `http://127.0.0.1:8000`; dokumentasi interaktif FastAPI tersedia di `http://127.0.0.1:8000/docs`.

Jalankan server frontend pada terminal kedua, juga dari root repository:

```bash
source .venv/bin/activate
python -m http.server 5500 --directory frontend
```

Buka `http://127.0.0.1:5500/`. Backend mengizinkan origin frontend pengembangan ini; gunakan host dan port yang sama seperti di atas. Grafik menggunakan Chart.js dari CDN sehingga memerlukan akses browser ke jsDelivr.

## Menyiapkan Ollama

Unduh model yang digunakan aplikasi:

```bash
ollama pull qwen2.5:3b
```

Pastikan service Ollama berjalan dan `OLLAMA_URL` mengarah ke API chat yang dapat dijangkau backend. Cara menjalankan service bergantung pada sistem operasi dan instalasi; jalankan `ollama serve` hanya jika service belum berjalan dan instalasi Anda memang memerlukannya. Nama model default aplikasi adalah `qwen2.5:3b`, dan dapat dikonfigurasi melalui `OLLAMA_MODEL`.

Sebagian pertanyaan analitik yang didukung dapat dijawab backend tanpa model generatif. Pertanyaan lain memerlukan Ollama; jika layanan tidak tersedia, aplikasi melaporkan kegagalan dan tidak menjamin jawaban generatif.

## Akun Admin dan kasir

Akun Admin pada database proyek yang berjalan telah dibuat. Jangan menjalankan provisioning ulang untuk email yang sudah terdaftar. Pada instalasi baru, setelah skema autentikasi tersedia dan database target diverifikasi, Admin pertama dapat dibuat secara interaktif:

```bash
python provision_admin.py create --email admin@example.test
```

Skrip meminta password dua kali melalui prompt tersembunyi, menyimpan hash Argon2id, dan hanya menerima target `db_kasir`. `admin@example.test` adalah contoh; ganti dengan alamat yang sesuai.

Kasir dapat dibuat dari Manajemen Pengguna setelah Admin masuk atau menggunakan CLI:

```bash
python provision_cashier.py create --email cashier@example.test
```

Password juga diminta secara interaktif. Jangan memasukkan password sebagai argumen, menaruhnya di README, atau membagikan output provisioning. Perintah reset Admin memiliki konfirmasi eksplisit dan mencabut sesi akun; gunakan hanya pada kebutuhan yang disetujui.

## Endpoint API

Endpoint berikut terdaftar di `api.py`. Route yang dibatasi role tetap memerlukan sesi yang sesuai; operasi perubahan juga memerlukan token CSRF.

| Method | Endpoint | Akses / fungsi |
|---|---|---|
| `GET` | `/` | Informasi API |
| `POST` | `/auth/login` | Login Admin atau kasir |
| `GET` | `/auth/me` | Identitas sesi aktif |
| `POST` | `/auth/logout` | Logout dan pencabutan sesi; sesi + CSRF |
| `GET` | `/produk` | Katalog; sesi aktif |
| `GET` | `/produk/{produk_id}` | Detail produk; sesi aktif |
| `POST` | `/produk` | Tambah produk; Admin + CSRF |
| `PUT` | `/produk/{produk_id}` | Edit produk; Admin + CSRF |
| `POST` | `/produk/{produk_id}/stok` | Penyesuaian stok; Admin + CSRF |
| `DELETE` | `/produk/{produk_id}` | Hapus atau nonaktifkan produk sesuai riwayat; Admin + CSRF |
| `GET` | `/admin/status` | Status database dan ketersediaan fitur; Admin |
| `GET` | `/admin/produk` | Daftar produk termasuk nonaktif; Admin |
| `PATCH` | `/admin/produk/{produk_id}/status?aktif=true\|false` | Ubah status produk; Admin + CSRF |
| `GET` | `/admin/dashboard` | Alias ringkasan dan analisis Admin |
| `GET` | `/admin/analisis?from_date=YYYY-MM-DD&to_date=YYYY-MM-DD` | Analisis berdasarkan rentang tanggal; Admin |
| `GET` | `/admin/prediksi` | Prediksi moving average; Admin |
| `POST` | `/admin/rekomendasi` | Rekomendasi Apriori; Admin + CSRF |
| `GET` | `/admin/pengguna?q=...` | Daftar/cari akun; Admin |
| `POST` | `/admin/pengguna` | Buat akun Admin; Admin + CSRF |
| `PATCH` | `/admin/pengguna/{user_id}/email` | Ubah email akun; Admin + CSRF |
| `PATCH` | `/admin/pengguna/{user_id}/status` | Ubah status akun; Admin + CSRF |
| `POST` | `/admin/pengguna/{user_id}/reset-password` | Reset password; Admin + CSRF |
| `GET` | `/admin/kasir?q=...&is_active=true\|false` | Daftar/cari/filter kasir; Admin |
| `POST` | `/admin/kasir` | Buat akun kasir; Admin + CSRF |
| `PATCH` | `/admin/kasir/{user_id}` | Ubah nama/email kasir; Admin + CSRF |
| `PATCH` | `/admin/kasir/{user_id}/status` | Ubah status kasir; Admin + CSRF |
| `POST` | `/admin/kasir/{user_id}/reset-password` | Reset password kasir; Admin + CSRF |
| `POST` | `/transaksi` | Checkout; kasir + CSRF |
| `GET` | `/transaksi?from_date=...&to_date=...&q=...` | Riwayat semua transaksi; Admin |
| `GET` | `/transaksi/{transaksi_id}` | Detail transaksi; Admin |
| `GET` | `/transaksi/milik-saya?from_date=...&to_date=...` | Riwayat milik kasir aktif |
| `GET` | `/transaksi/milik-saya/{transaksi_id}` | Detail transaksi milik kasir aktif |
| `POST` | `/assistant` | Assistant dengan konteks sesuai role; sesi + CSRF |

## Pengujian

Jalankan dari root repository:

```bash
python -m compileall -q .
python -m unittest discover -v
git diff --check
```

Hasil terakhir yang tercatat di lingkungan pengembangan proyek: **216 tes ditemukan, 198 lulus, dan 18 dilewati**. Ini bukan bukti seluruh integrasi pada database produksi telah diuji otomatis.

Tes yang dilewati mencakup tes CRUD lama yang membutuhkan MySQL dan tes integrasi migrasi yang memerlukan database disposable terisolasi. Tes migrasi integrasi tidak dijalankan secara default; jangan mengaktifkannya dengan `db_kasir` atau database aplikasi. Tes unit/API berbasis mock tidak setara dengan uji endpoint terhadap deployment atau data produksi.

## Keamanan dan perlindungan data

- Backend memverifikasi sesi dan role (`admin` atau `cashier`); operasi sensitif juga memverifikasi CSRF.
- Password menggunakan Argon2id. Token sesi disimpan sebagai hash di database; cookie sesi disetel `HttpOnly`, `Secure`, `SameSite=Strict`, dengan masa berlaku delapan jam.
- Penonaktifan akun atau reset password mencabut sesi terkait. Riwayat kasir dibatasi ke transaksi milik sesi tersebut.
- `transaksi.user_id` nullable agar data transaksi lama tetap kompatibel; skema tidak menghapus riwayat transaksi.
- Database aplikasi dikunci ke `db_kasir`. Gunakan hak akses MySQL minimum yang diperlukan dan jangan arahkan aplikasi ke database lain dengan mengganti `DB_NAME`.
- Jangan commit `.env`, kredensial, token, hash password, cookie, dump database, atau data pribadi. Gunakan placeholder pada dokumentasi dan log.
- CORS saat ini dibatasi untuk origin pengembangan `http://127.0.0.1:5500`. Pengujian lokal bukan bukti kesiapan deployment publik.

## Batasan dan catatan pengembangan

- Hasil prediksi merupakan estimasi moving average, bukan jaminan permintaan atau penjualan.
- Kualitas rekomendasi bergantung pada jumlah dan pola transaksi aktual serta ambang Apriori yang diterapkan.
- Jawaban generatif AI bergantung pada model Ollama dan konektivitas dari backend; keberadaan endpoint tidak berarti layanan Ollama selalu tersedia.
- Chart.js dimuat dari CDN; grafik dapat tidak tersedia ketika browser tidak dapat mengakses jsDelivr.
- File `requirements.txt` belum mengunci seluruh versi dependency dan repository tidak menyertakan lockfile.
- Pengujian lokal yang tercatat tidak membuktikan keamanan, ketersediaan, atau performa deployment produksi. Sebelum deployment, tinjau HTTPS, CORS, secrets, backup, hak akses database, logging, pemantauan, dan konfigurasi Ollama sesuai lingkungan.

## Kontribusi dan lisensi

Perbaikan dapat diajukan melalui issue atau pull request dengan deskripsi perubahan dan hasil tes yang relevan. Repository saat ini tidak melacak file `LICENSE`; hak penggunaan ulang belum dinyatakan melalui lisensi proyek.
