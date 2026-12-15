# Superseded Test Plan: Migrasi Role dan Autentikasi 001

> Dokumen ini hanya mendukung draft `001_auth_role_migration.sql` yang telah
> disupersesi. Jangan gunakan prosedur atau urutannya. Migrasi manual terbaru
> adalah [`002_admin_cashier_final.sql`](./002_admin_cashier_final.sql).

## Status dan tujuan

Dokumen ini menyiapkan pengujian terkontrol untuk
[`001_auth_role_migration.sql`](./001_auth_role_migration.sql), bukan menyatakan
migrasi telah dijalankan atau aman untuk produksi. Pengujian hanya boleh
dilakukan pada database terisolasi bernama tepat `db_kasir_auth_test`, setelah
semua prasyarat di bawah dibuktikan operator.

Perilaku yang diuji:

- Role akhir hanya `admin` dan `cashier`.
- Setiap akun `customer` menjadi `cashier` dengan `is_active = 0`.
- Session customer yang belum dicabut dan belum kedaluwarsa dicabut.
- Akun serta session admin tidak berubah.
- Histori transaksi dipertahankan, termasuk `transaksi.user_id` yang sudah
  `NULL`.
- Tidak ada penghapusan akun, DML langsung pada tabel transaksi, atau perubahan
  hash kredensial/session yang disengaja oleh migrasi.

Pengujian ini tidak menggantikan backup, pemeriksaan trigger, atau verifikasi
isi histori baris demi baris.

## Fakta statis dan batas pengetahuan

Saat dokumen ini disusun, workspace berisi file migrasi dan `README.md`, tetapi
tidak ditemukan export SQL `db_kasir_auth_test` atau dokumentasi skema/migrasi
lain. Karena itu definisi aktual trigger, skema aktual, privilege, data, versi
server, dan kondisi migrasi parsial belum terbukti. Migrasi sekarang menolak
berjalan bila metadata trigger menunjukkan trigger pada `app_users`,
`app_sessions`, `transaksi`, atau `detail_transaksi`.

Tidak ada koneksi database yang berhasil, query yang dijalankan, atau SQL yang
diuji untuk menyusun dokumen ini. Percobaan koneksi baca-saja sebelumnya ditolak
oleh MySQL dengan `1045 Access denied` karena tidak ada password yang diberikan;
tidak ada kredensial yang dibaca. Semua query/perintah di bawah adalah instruksi
bagi operator, bukan hasil pemeriksaan database.

## 1. Prasyarat lingkungan

Sebelum mengubah apa pun:

1. Gunakan instance/clone terisolasi untuk pengujian terkontrol. Jangan gunakan
   `db_kasir`, `db_kasir_test`, atau database produksi.
2. Versi target yang dilaporkan adalah MySQL 8.0.30, tetapi belum diverifikasi
   dari database; pastikan `VERSION()` tepat sesuai lingkungan yang disetujui.
   Pastikan juga klien MySQL mendukung `DELIMITER`, stored procedure, dan `CALL`.
   Migrasi memeriksa ketersediaan field metadata `IS_VISIBLE` dan `EXPRESSION`
   pada `INFORMATION_SCHEMA.STATISTICS`; bila tidak tersedia, prosedur harus
   berhenti sebelum perubahan.
3. Tinjau file migrasi lengkap dan pastikan revisi yang diuji sama dengan
   revisi yang disetujui. File hanya mendefinisikan procedure; tidak boleh ada
   `CALL` atau `DROP PROCEDURE` otomatis.
4. Siapkan operator DBA yang dapat memeriksa `SHOW CREATE PROCEDURE`, trigger,
   tabel, dan privilege. Routine memakai `SQL SECURITY INVOKER`.
5. Gunakan koneksi baru yang khusus untuk migrasi, tanpa transaksi aktif,
   temporary table snapshot, prepared statement, atau session variable yang
   bertabrakan. Jangan gunakan ulang koneksi aplikasi.
6. Siapkan jendela maintenance. Hentikan aplikasi, API, worker, scheduler,
   koneksi tulis lain, dan deployment yang dapat menulis ke database sebelum
   pemeriksaan final. Pertahankan penghentian sampai seluruh verifikasi lulus.
   `SELECT ... FOR UPDATE` dalam routine bukan pengganti penghentian writer.
7. Jangan menaruh kredensial, password, token, isi `.env`, atau nilai hash pada
   dokumen, command line, log bersama, atau output yang dibagikan.

## 2. Buktikan target database

Hubungkan klien secara eksplisit ke target yang disetujui, lalu jalankan
pemeriksaan berikut secara manual. Hentikan proses bila hasil tidak tepat:

```sql
SELECT DATABASE() AS active_database, @@hostname AS server_host,
       @@port AS server_port, VERSION() AS server_version;

SELECT SCHEMA_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'db_kasir_auth_test';
```

`active_database` wajib tepat `db_kasir_auth_test`, schema harus ada, dan
operator wajib mencocokkan host/instance dengan catatan lingkungan pengujian.
Jangan lanjut hanya berdasarkan nama koneksi di GUI.

## 3. Backup dan pemulihan

1. Hentikan writer sebelum mengambil backup. Buat backup konsisten yang
   mencakup skema, data, trigger, routine, dan event. Simpan di lokasi aman di
   luar repository/workspace; jangan memasukkan kredensial dalam command.
2. Pastikan metode backup sesuai dengan engine seluruh tabel. `--single-transaction`
   hanya memberi snapshot konsisten untuk tabel transaksional dan tidak
   melindungi dari DDL bersamaan; bila tidak semua tabel InnoDB, gunakan metode
   backup terkunci/teruji yang disetujui DBA.
3. Verifikasi ukuran, kelengkapan, dan integritas artefak backup. Sebelum
   pengujian, uji pemulihan backup ke instance/schema disposable yang berbeda
   dari sumber.
4. Catat lokasi backup dan identitas instance secara aman, bukan kredensial.
5. Pemulihan dilakukan hanya setelah writer tetap dihentikan, target restore
   diverifikasi ulang, dan keputusan DBA dicatat. Pulihkan ke clone disposable
   terlebih dahulu. Jangan menimpa database sumber sebagai langkah recovery
   otomatis; kegagalan setelah commit memerlukan penilaian manual.

## 4. Pemeriksaan trigger aktual

Periksa trigger aktual pada empat tabel berikut dan simpan hasil secara privat:

```sql
SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING, EVENT_MANIPULATION,
       ACTION_STATEMENT
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'db_kasir_auth_test'
  AND EVENT_OBJECT_TABLE IN
      ('app_users', 'app_sessions', 'transaksi', 'detail_transaksi')
ORDER BY EVENT_OBJECT_TABLE, TRIGGER_NAME;

SHOW TRIGGERS FROM db_kasir_auth_test
WHERE `Table` IN ('app_users', 'app_sessions', 'transaksi', 'detail_transaksi');
```

Untuk setiap trigger yang ditemukan, periksa definisi lengkap satu per satu:

```sql
SHOW CREATE TRIGGER db_kasir_auth_test.nama_trigger;
```

Jangan menganggap export SQL mewakili database aktual. Cari perubahan terhadap
`password_hash`, `token_hash`, `csrf_token_hash`, `role`, `is_active`,
`revoked_at`, serta tabel transaksi/detail. Pastikan privilege pelaksana cukup
untuk melihat metadata trigger (migrasi memerlukan privilege `TRIGGER` untuk
pemeriksaan ini). Versi migrasi saat ini fail-closed: bila ada trigger pada
salah satu dari empat tabel tersebut, **jangan bypass guard dan jangan jalankan
CALL**. Sebelum query trigger dianggap lengkap, migrasi juga mensyaratkan akun
invoker tepat `kasir_auth_test@localhost` dan grant `TRIGGER` langsung pada
keempat tabel; ia memeriksa baris grant tersebut sebelum membaca
`INFORMATION_SCHEMA.TRIGGERS`. DBA tetap harus memeriksa definisi aktual secara
independen. Minta DBA menilai trigger dan menyiapkan revisi migrasi yang
ditinjau ulang bila memang diperlukan.

## 5. Periksa skema, privilege, dan data awal

Sebelum membuat procedure, rekam secara privat hasil pemeriksaan:

- `SHOW CREATE TABLE` untuk `app_users`, `app_sessions`, `transaksi`,
  `detail_transaksi`, dan tabel yang menjadi referensi FK.
- Index dan foreign key penuh pada `app_users`, `app_sessions`, `produk`,
  `transaksi`, serta `detail_transaksi`.
- Engine `app_users` dan `app_sessions` harus InnoDB.
- Definisi awal `app_users.id`, `role`, dan `is_active`; tipe/nullability
  `app_sessions.user_id` dan `transaksi.user_id`; serta kolom waktu session.
- Kolom di `app_users`/`app_sessions` yang memiliki atribut `ON UPDATE` atau
  merupakan generated column. Migrasi berhenti sebelum perubahan bila ada,
  karena UPDATE akun/session dapat mengubah nilai otomatis atau nilai turunan.
  Jangan bypass guard.
- Foreign key `app_sessions.user_id` ke `app_users.id` dengan aturan
  `ON DELETE CASCADE`, dan `transaksi.user_id` ke `app_users.id` dengan aturan
  `ON DELETE RESTRICT`; update rule harus sesuai precondition migrasi.
- Index single-column `user_id` yang diwajibkan migrasi.
- `SHOW GRANTS` untuk akun pelaksana dan cakupan tiap grant. Akun invoker wajib
  tepat `kasir_auth_test@localhost`. Hak yang diberikan pada tabel lain atau
  pada level global tidak boleh diasumsikan memenuhi kebutuhan target tanpa
  verifikasi.

### Pemetaan privilege minimum

- **A. Membuat helper:** `CREATE ROUTINE` pada schema target. Privilege `CREATE`
  biasa bukan penggantinya.
- **B. Menjalankan helper:** `EXECUTE` pada procedure; `SELECT` pada
  `app_users`, `app_sessions`, `transaksi`, `detail_transaksi`, dan `produk`
  untuk data/metadata yang dibaca; `UPDATE` pada `app_users` dan
  `app_sessions`; `ALTER` pada `app_users`; serta `CREATE TEMPORARY TABLES`
  pada schema. Procedure mensyaratkan `TRIGGER` langsung pada masing-masing
  dari empat tabel `app_users`, `app_sessions`, `transaksi`, dan
  `detail_transaksi`.
- **C. Menghapus helper:** `ALTER ROUTINE` pada procedure untuk `DROP
  PROCEDURE`. Dengan `automatic_sp_privileges = 1`, MySQL memberi creator
  `EXECUTE` dan `ALTER ROUTINE`; tetap periksa grant aktual sesudah helper
  dibuat.
- **D. Pemeriksaan metadata independen:** DBA harus dapat memeriksa trigger,
  definisi tabel, FK, dan index. Pemeriksaan trigger bukan sekadar menganggap
  hasil kosong dari `INFORMATION_SCHEMA.TRIGGERS` berarti tidak ada trigger.

Privilege yang sudah tersedia menurut konteks (SELECT, INSERT, CREATE,
REFERENCES, INDEX, ALTER) belum memiliki cakupan yang dibuktikan. Rekam kondisi
grant sebelum perubahan. Untuk menghindari asumsi tentang grant global/role,
procedure mensyaratkan grant table-level langsung untuk operasi tabel yang
diperlukan dan grant schema-level `CREATE TEMPORARY TABLES`; grant global yang
ada tidak menggantikan pemeriksaan positif tersebut. Ini memang lebih ketat
daripada evaluasi privilege efektif MySQL: `TABLE_PRIVILEGES` bersumber dari
`mysql.tables_priv` dan pemeriksaan migrasi hanya menerima grant tabel langsung;
grant schema/global atau role yang mungkin sudah mengizinkan operasi tetap
tidak memenuhi guard itu. Untuk privilege temporary-table, guard menerima grant
schema-level melalui `SCHEMA_PRIVILEGES`. Karena itu grant tambahan tabel
mungkin redundan secara efektif bila cakupan yang lebih luas telah ada, tetapi
diperlukan agar pemeriksaan langsung migrasi lulus. Jangan grant ulang atau
revoke privilege lama tanpa membandingkannya dengan baseline. Migration tidak
memerlukan `INSERT`, `DELETE`, `CREATE` biasa, `REFERENCES`, atau `INDEX`
sebagai privilege baru.

Blok berikut adalah usulan DBA manual. Rekam output awal `SHOW GRANTS` dan
query cakupan privilege secara privat sebelum perubahan. Untuk setiap statement
grant, catat apakah privilege dengan cakupan persis itu sudah ada pada baseline
atau baru ditambahkan untuk pengujian. Jalankan hanya grant yang belum ada
pada cakupan yang diminta routine; jika grant di bawah digabungkan kembali,
pisahkan agar baseline dan grant baru tetap dapat dibedakan. Pastikan target
dan persetujuan DBA sebelum menerapkan:

```sql
SELECT @@GLOBAL.automatic_sp_privileges;
SHOW GRANTS FOR 'kasir_auth_test'@'localhost';

GRANT CREATE ROUTINE
ON db_kasir_auth_test.* TO 'kasir_auth_test'@'localhost';
GRANT CREATE TEMPORARY TABLES
ON db_kasir_auth_test.* TO 'kasir_auth_test'@'localhost';

GRANT SELECT ON db_kasir_auth_test.app_users
TO 'kasir_auth_test'@'localhost';
GRANT UPDATE ON db_kasir_auth_test.app_users
TO 'kasir_auth_test'@'localhost';
GRANT ALTER ON db_kasir_auth_test.app_users
TO 'kasir_auth_test'@'localhost';
GRANT SELECT ON db_kasir_auth_test.app_sessions
TO 'kasir_auth_test'@'localhost';
GRANT UPDATE ON db_kasir_auth_test.app_sessions
TO 'kasir_auth_test'@'localhost';
GRANT SELECT ON db_kasir_auth_test.transaksi
TO 'kasir_auth_test'@'localhost';
GRANT SELECT ON db_kasir_auth_test.detail_transaksi
TO 'kasir_auth_test'@'localhost';
GRANT SELECT ON db_kasir_auth_test.produk
TO 'kasir_auth_test'@'localhost';

GRANT TRIGGER ON db_kasir_auth_test.app_users
TO 'kasir_auth_test'@'localhost';
GRANT TRIGGER ON db_kasir_auth_test.app_sessions
TO 'kasir_auth_test'@'localhost';
GRANT TRIGGER ON db_kasir_auth_test.transaksi
TO 'kasir_auth_test'@'localhost';
GRANT TRIGGER ON db_kasir_auth_test.detail_transaksi
TO 'kasir_auth_test'@'localhost';
```

Setelah procedure dibuat, verifikasi sebelum `CALL`:

```sql
SHOW GRANTS FOR 'kasir_auth_test'@'localhost';

SELECT CURRENT_USER(), GRANTEE, TABLE_SCHEMA, TABLE_NAME, PRIVILEGE_TYPE
FROM information_schema.TABLE_PRIVILEGES
WHERE GRANTEE = '''kasir_auth_test''@''localhost'''
  AND TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN
      ('app_users', 'app_sessions', 'transaksi', 'detail_transaksi')
  AND PRIVILEGE_TYPE = 'TRIGGER'
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, PRIVILEGE_TYPE
FROM information_schema.TABLE_PRIVILEGES
WHERE GRANTEE = '''kasir_auth_test''@''localhost'''
  AND TABLE_SCHEMA = 'db_kasir_auth_test'
  AND (
       (TABLE_NAME = 'app_users'
        AND PRIVILEGE_TYPE IN ('SELECT', 'UPDATE', 'ALTER'))
    OR (TABLE_NAME = 'app_sessions'
        AND PRIVILEGE_TYPE IN ('SELECT', 'UPDATE'))
    OR (TABLE_NAME IN ('transaksi', 'detail_transaksi', 'produk')
        AND PRIVILEGE_TYPE = 'SELECT')
  )
ORDER BY TABLE_NAME, PRIVILEGE_TYPE;

SELECT GRANTEE, TABLE_SCHEMA, PRIVILEGE_TYPE
FROM information_schema.SCHEMA_PRIVILEGES
WHERE GRANTEE = '''kasir_auth_test''@''localhost'''
  AND TABLE_SCHEMA = 'db_kasir_auth_test'
  AND PRIVILEGE_TYPE = 'CREATE TEMPORARY TABLES';

SHOW CREATE PROCEDURE
  db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;
```

Harus terlihat empat grant table-level `TRIGGER`, delapan grant table-level
`SELECT`/`UPDATE`/`ALTER` pada tabel yang ditentukan, satu grant schema-level
`CREATE TEMPORARY TABLES`, `CURRENT_USER()` tepat `kasir_auth_test@localhost`,
dan `SHOW GRANTS` menunjukkan `EXECUTE` serta `ALTER ROUTINE` pada helper. Jika
grant routine otomatis tidak muncul, **jangan CALL**; DBA dapat secara manual
memberikan:

```sql
GRANT EXECUTE, ALTER ROUTINE
ON PROCEDURE db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e
TO 'kasir_auth_test'@'localhost';
```

`@@GLOBAL.automatic_sp_privileges` wajib bernilai `1` sebelum helper dibuat.
Jika tidak, hentikan dan minta DBA menilai kebijakan grant sebelum melanjutkan.

Setelah seluruh verifikasi selesai, helper dihapus manual, dan tidak ada proses
yang masih memakai grant sementara, DBA dapat mencabut hanya privilege yang
benar-benar baru ditambahkan untuk pekerjaan ini. Untuk setiap privilege di
bawah, jalankan `REVOKE` hanya jika grant langsung dengan cakupan itu tidak ada
pada baseline dan memang ditambahkan di atas. Jangan mencabut grant yang sudah
ada pada baseline; lewati pernyataan terkait satu per satu:

```sql
REVOKE CREATE ROUTINE
ON db_kasir_auth_test.* FROM 'kasir_auth_test'@'localhost';
REVOKE CREATE TEMPORARY TABLES
ON db_kasir_auth_test.* FROM 'kasir_auth_test'@'localhost';

REVOKE SELECT ON db_kasir_auth_test.app_users
FROM 'kasir_auth_test'@'localhost';
REVOKE UPDATE ON db_kasir_auth_test.app_users
FROM 'kasir_auth_test'@'localhost';
REVOKE ALTER ON db_kasir_auth_test.app_users
FROM 'kasir_auth_test'@'localhost';
REVOKE SELECT ON db_kasir_auth_test.app_sessions
FROM 'kasir_auth_test'@'localhost';
REVOKE UPDATE ON db_kasir_auth_test.app_sessions
FROM 'kasir_auth_test'@'localhost';
REVOKE SELECT ON db_kasir_auth_test.transaksi
FROM 'kasir_auth_test'@'localhost';
REVOKE SELECT ON db_kasir_auth_test.detail_transaksi
FROM 'kasir_auth_test'@'localhost';
REVOKE SELECT ON db_kasir_auth_test.produk
FROM 'kasir_auth_test'@'localhost';

REVOKE TRIGGER ON db_kasir_auth_test.app_users
FROM 'kasir_auth_test'@'localhost';
REVOKE TRIGGER ON db_kasir_auth_test.app_sessions
FROM 'kasir_auth_test'@'localhost';
REVOKE TRIGGER ON db_kasir_auth_test.transaksi
FROM 'kasir_auth_test'@'localhost';
REVOKE TRIGGER ON db_kasir_auth_test.detail_transaksi
FROM 'kasir_auth_test'@'localhost';

SHOW GRANTS FOR 'kasir_auth_test'@'localhost';
```

Privilege routine-level untuk helper yang sudah di-drop harus diperiksa pada
hasil `SHOW GRANTS`; jangan mencoba revoke privilege pada object yang sudah
tidak ada. Catat dan cabut secara manual hanya grant eksplisit yang masih
tertinggal dan memang ditambahkan khusus untuk pengujian.

Gunakan query agregat ini tanpa menampilkan credential/hash:

```sql
SELECT role, is_active, COUNT(*) AS account_count
FROM db_kasir_auth_test.app_users
GROUP BY role, is_active
ORDER BY role, is_active;

SELECT COUNT(*) AS invalid_active_values
FROM db_kasir_auth_test.app_users
WHERE is_active IS NULL OR is_active NOT IN (0, 1);

SELECT COUNT(*) AS customer_sessions_to_revoke
FROM db_kasir_auth_test.app_sessions AS s
JOIN db_kasir_auth_test.app_users AS u ON u.id = s.user_id
WHERE u.role = 'customer'
  AND s.revoked_at IS NULL
  AND s.expires_at > CURRENT_TIMESTAMP(6);

SELECT COUNT(*) AS active_admin_sessions
FROM db_kasir_auth_test.app_sessions AS s
JOIN db_kasir_auth_test.app_users AS u ON u.id = s.user_id
WHERE u.role = 'admin'
  AND s.revoked_at IS NULL
  AND s.expires_at > CURRENT_TIMESTAMP(6);

SELECT COUNT(*) AS transaksi_rows,
       COALESCE(SUM(user_id IS NULL), 0) AS null_user_rows
FROM db_kasir_auth_test.transaksi;

SELECT COUNT(*) AS detail_transaksi_rows
FROM db_kasir_auth_test.detail_transaksi;

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, EXTRA
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'db_kasir_auth_test'
  AND TABLE_NAME IN ('app_users', 'app_sessions')
  AND LOWER(EXTRA) LIKE '%on update%';
```

Query `customer_sessions_to_revoke` di atas hanya snapshot preflight pada waktu
query dijalankan; jangan pakai hasilnya sebagai baseline cutoff yang persis
untuk `CALL` bila ada jeda sebelum migrasi. Routine mengambil satu nilai cutoff
internal (`v_migration_time`) dengan `CURRENT_TIMESTAMP(6)` untuk seleksi dan
pencabutan session. Jangan menyimpulkan nilai cutoff dari waktu query preflight
atau hanya dari posisi assignment di dalam routine. Tanpa mengubah migrasi,
catat waktu server tepat sebelum `CALL` dan segera setelah `CALL` selesai pada
koneksi khusus yang sama:

```sql
SELECT CURRENT_TIMESTAMP(6) AS server_time_before_call;
-- Jalankan CALL migrasi satu kali.
SELECT CURRENT_TIMESTAMP(6) AS server_time_after_call;
```

Sebelum `CALL`, simpan baseline privat seluruh session milik akun customer
(ID session, user ID, `revoked_at`, dan `expires_at`), bukan hanya hasil filter
`expires_at > CURRENT_TIMESTAMP(6)`. Setelah `CALL`, jika ada session yang
dicabut, gunakan nilai `revoked_at` yang sama pada session-session tersebut
sebagai waktu acuan persis migrasi. Pastikan timestamp itu seragam dan berada
di antara waktu server sebelum/sesudah `CALL` dengan seluruh presisi mikrodetik
dipertahankan; lalu hitung set yang diharapkan dari baseline:
`revoked_at` awal `NULL` dan `expires_at` lebih besar daripada timestamp
tersebut. Set ID session itu harus sama persis dengan ID yang berubah pada
migrasi.

Jika tidak ada session yang dicabut, nilai waktu internal tidak tersimpan pada
baris session. Dalam hal ini, untuk setiap session customer awal yang
`revoked_at`-nya `NULL`, pastikan `expires_at` tidak melewati waktu server
sebelum `CALL`. Jika `expires_at` lebih besar daripada waktu server setelah
`CALL`, session itu seharusnya dicabut sehingga hasil nol pencabutan adalah
gagal. Bila `expires_at` berada di antara dua batas waktu tersebut sehingga
eligibility tidak dapat dipastikan, hasil perbandingan session tidak konklusif;
jangan nyatakan lulus. Ulangi pengujian hanya pada clone yang dipulihkan bersih
dengan baseline/waktu yang dapat dibuktikan; jangan retry migration pada target.
Jangan mengubah jam server atau perilaku migrasi untuk memaksakan kecocokan.

Catat jumlah akun customer/admin/cashier, kondisi aktif, dan seluruh primary
key akun customer sebelum migrasi. Setelahnya, set primary key yang role-nya
berubah menjadi cashier nonaktif harus sama persis dengan set customer awal;
tidak cukup membandingkan jumlah akun. Catat session customer
eligible berdasarkan metode waktu di atas, session admin, jumlah transaksi/detail, dan jumlah `user_id IS NULL`.
Periksa juga semua role dan nilai `is_active` yang tidak valid. Harapan routine
saat ini adalah tidak ada cashier awal; bila sudah ada, ia berhenti. Pastikan
data memenuhi semua precondition migrasi sebelum melanjutkan.

Simpan baseline privat yang dapat dipakai untuk perbandingan exact setelah
migrasi, termasuk identitas/status akun admin, session admin, nilai
`password_hash`, `token_hash`, `csrf_token_hash` bila kolom tersebut ada, dan
seluruh baris transaksi/detail. Jangan mencetak atau mengirim nilai hash/token.
Baseline hitungan saja tidak membuktikan isi histori identik.

## 5A. Matriks skenario pada clone disposable

Lakukan setiap skenario pada clone disposable yang dipulihkan ulang dari backup
yang sama. Karena procedure mengunci nama schema `db_kasir_auth_test`, clone
harus berada pada instance MySQL terisolasi yang memang boleh memakai nama
schema tersebut; jangan menguji procedure ini dengan sekadar mengganti nama
schema pada server yang sama. Skenario ini belum dijalankan.

| Skenario | Fixture dan hasil yang wajib diperiksa |
|---|---|
| Tanpa customer | Pertahankan akun admin; migrasi harus selesai dengan nol customer dikonversi dan tanpa perubahan sesi/admin/histori. |
| Satu customer | Jalankan untuk customer aktif dan nonaktif pada clone terpisah; ID dipertahankan, role menjadi cashier, dan status akhirnya nonaktif. |
| Beberapa customer | Semua ID awal customer harus tepat menjadi cashier nonaktif; akun admin tetap identik. |
| Session customer | Siapkan session aktif, expired, dan sudah revoked; hanya yang `revoked_at IS NULL` serta `expires_at > v_migration_time` boleh berubah. Verifikasi exact set ID dan timestamp. |
| Tidak ada session yang eligible | Hasil nol hanya lulus bila baseline/waktu membuktikan tidak ada session customer yang eligible pada cutoff; kondisi batas yang tidak dapat dibuktikan adalah tidak konklusif. |
| Histori transaksi | Sertakan transaksi dengan `user_id IS NULL` dan terisi serta detail transaksi; perbandingan exact seluruh kolom/ID harus identik sesudah migrasi. |
| Precondition gagal | Clone dengan cashier awal atau trigger pada tabel yang dijaga harus berhenti sebelum ALTER; simpan error dan pastikan skema/data tidak berubah. |
| Kolom otomatis/turunan | Clone dengan kolom `ON UPDATE` atau generated column pada `app_users`/`app_sessions` harus berhenti sebelum ALTER. |
| Error setelah ALTER pertama | Pada salinan test-only procedure, sisipkan `SIGNAL` setelah ALTER pertama yang berhasil dan sebelum transaksi DML. Pastikan enum ekspansi committed, akun/session belum berubah, helper tetap ada, dan tidak terjadi cleanup otomatis. |
| Error sebelum commit DML | Pada salinan test-only procedure, sisipkan `SIGNAL` setelah perubahan akun/session tetapi sebelum COMMIT. Pastikan handler rollback DML, enum ekspansi tetap committed, dan helper tetap ada. |
| Error setelah ALTER final | Pada salinan test-only procedure, sisipkan `SIGNAL` setelah ALTER final berhasil. Pastikan perubahan akun/session dan enum final sudah committed; error tidak dianggap rollback atau bukti tanpa perubahan. |

Untuk tiga uji injeksi kegagalan, gunakan hanya salinan yang jelas diberi label
test-only, di instance disposable, setelah tinjauan DBA. Jangan mengubah file
migrasi yang disetujui untuk menambahkan fault injection dan jangan gunakan
routine test-only pada target pengujian. Setiap uji dimulai dari restore bersih;
jangan retry pada keadaan parsial.

## 6. Jalankan migrasi secara manual dan bertahap

Migrasi memiliki dua tahap operator: pembuatan helper, lalu satu pemanggilan
terkontrol. Isi procedure menjalankan beberapa tahap internal dan **tidak dapat
dihentikan untuk inspeksi operator di antara setiap DDL/DML**. Karena itu
backup, trigger review, dan preflight harus sudah lulus sebelum `CALL`.

### Tahap A — buat helper saja

1. Pastikan nama routine
   `_draft_auth_role_mig_001_20261213_a7c91e` belum digunakan. Jika sudah ada,
   hentikan; jangan drop routine yang tidak dikenal.
2. Di klien dengan target database yang telah diverifikasi, jalankan file
   migrasi satu kali sebagai script. Script hanya mendefinisikan procedure;
   jangan menambahkan atau menjalankan `CALL`/`DROP`.
3. Jika pembuatan gagal, simpan error dan hentikan. Jangan berasumsi routine
   parsial/tidak dikenal aman untuk dihapus.
4. Setelah berhasil, periksa:

   ```sql
   SHOW CREATE PROCEDURE
     db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;
   ```

   DBA harus meninjau definisi lengkap, target schema, parameter, execution
   guard, precondition, `SQL SECURITY INVOKER`, handler, serta tidak adanya
   `CALL`/`DROP` tersembunyi. Jika definisi tidak dapat dilihat atau tidak
   persis sesuai file yang disetujui, jangan lanjut.

### Tahap B — satu kali `CALL`

1. Ulangi `SELECT DATABASE()` dan pastikan hasil tepat
   `db_kasir_auth_test`; pastikan writer masih dihentikan dan preflight belum
   berubah.
2. Simpan seluruh output dan error dari client. Jalankan hanya satu kali:

   ```sql
   CALL db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e(
       DATABASE(),
       'a7c91e-role-migration-20261213'
   );
   ```

3. Jangan menjalankan `CALL` kedua kali, jangan mengeksekusi statement dari
   dalam procedure secara terpisah, dan jangan melakukan retry otomatis.
4. Tunggu sampai client menyatakan `CALL` selesai. Periksa semua result set:
   ringkasan akun/session/histori, selisih index/FK (wajib nol), serta daftar
   index/FK sebelum dan sesudah. Error setelah salah satu commit tetap dapat
   meninggalkan perubahan permanen.

## 7. Pemeriksaan hasil

Saat writer masih dihentikan:

1. **Role dan akun:** role hanya `admin`/`cashier`; customer tersisa nol;
   jumlah admin sama dengan baseline; jumlah akun customer yang berubah sama
   dengan baseline customer; setiap akun hasil konversi adalah cashier
   nonaktif. Verifikasi identitas akun hasil konversi, bukan hanya total.
2. **Admin:** bandingkan ID, role, `is_active`, serta session admin sebelum dan
   sesudah. Tidak ada session admin yang boleh dicabut atau berubah.
3. **Session customer:** bandingkan baseline eligible customer session dengan
   hasil. Setiap session yang sebelumnya belum dicabut dan belum kedaluwarsa
   harus memiliki `revoked_at`; session customer yang sudah expired atau sudah
   dicabut sebelumnya bukan target update. Pastikan hanya session yang
   dimaksudkan yang berubah.
4. **Hash dan kolom lain:** bandingkan `password_hash`, `token_hash`, dan
   `csrf_token_hash` (jika ada) secara privat berdasarkan primary key. Nilainya
   harus identik sebelum/sesudah. Bandingkan pula kolom akun/session lain yang
   tidak termasuk `role`, `is_active`, dan `revoked_at`. Kolom dengan atribut
   `ON UPDATE` harus sesuai efek yang sudah dicatat dan disetujui saat preflight;
   jika efeknya tidak diharapkan atau belum diketahui, nyatakan gagal.
5. **FK/index:** pastikan seluruh definisi metadata sebelum/sesudah pada lima
   tabel yang dicakup sama, tidak hanya jumlahnya. Hasil pemeriksaan semantic
   FK/index dalam procedure harus memenuhi precondition dan selisih definisi
   harus nol.
6. **Histori transaksi:** jumlah transaksi, jumlah detail, dan jumlah
   `transaksi.user_id IS NULL` harus sama. Selain itu, lakukan perbandingan
   baris demi baris terhadap baseline pada seluruh kolom/primary key tabel
   `transaksi` dan `detail_transaksi`; hitungan yang sama tidak membuktikan
   nilai baris sama. Semua `user_id` historis, termasuk `NULL`, harus tetap.
7. Periksa ulang trigger aktual dan `SHOW CREATE TABLE`, terutama setelah
   procedure selesai. Simpan hasil privat tanpa credential/hash.

Setelah semua pemeriksaan independen lulus dan output telah disimpan, verifikasi
identitas helper sekali lagi lalu hapus secara manual:

```sql
SHOW CREATE PROCEDURE
  db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;

DROP PROCEDURE
  db_kasir_auth_test._draft_auth_role_mig_001_20261213_a7c91e;
```

Jangan menghapus helper bila `CALL` masih berjalan, hasil/error belum dicatat,
atau identitas routine tidak dapat dipastikan.

## 8. Kegagalan dan recovery

Semua kegagalan: pertahankan error asli, hentikan writer, jangan jalankan ulang
procedure, jangan drop routine/temp table/prepared statement secara otomatis,
dan minta DBA memeriksa keadaan aktual. `ALTER TABLE` melakukan implicit
commit; handler hanya dapat me-rollback transaksi akun/session yang masih
aktif. Pada koneksi yang dipertahankan, variabel session
`@auth_role_migration_ddl_a7c91e` juga mungkin masih berisi teks statement.
Pertahankan error terlebih dahulu, lalu inspeksi dan bersihkan hanya setelah
statement/prepared object terkonfirmasi.

| Titik kegagalan | Keadaan yang mungkin | Tindakan |
|---|---|---|
| Sebelum/ketika ALTER pertama | Belum ada DML akun/session; periksa apakah ENUM berubah atau tidak | Simpan error, periksa definisi role dan data sebelum memilih recovery |
| Setelah ENUM diperluas, sebelum transaksi dimulai | ENUM mungkin mencakup `customer` dan `cashier`; akun/session belum berubah oleh procedure | Jangan retry; validasi semua role dan rencanakan kelanjutan manual yang ditinjau DBA |
| Saat transaksi akun/session masih aktif | Handler mencoba rollback DML; ENUM yang sudah diperluas tetap committed | Pastikan rollback efektif dengan membandingkan baseline, periksa pemicu error dan data |
| Setelah commit akun/session, sebelum/ketika ALTER final | Konversi customer dan pencabutan session sudah committed; ENUM mungkin masih diperluas | Jangan rollback/compensating ALTER otomatis; validasi akun, session, FK, index, dan histori sebelum continuation |
| Setelah ALTER final, saat assertion/cleanup | DML dan ENUM final sudah committed; temp table/prepared statement mungkin tertinggal pada koneksi | Verifikasi seluruh postcondition; simpan error asli; tutup koneksi untuk membersihkan temp table atau lakukan cleanup manual setelah identitas terkonfirmasi |

Procedure dapat gagal setelah perubahan yang committed dan error bukan bukti
bahwa tidak ada perubahan. Jika perlu, pulihkan backup yang telah diuji ke
clone disposable dan bandingkan sebelum memutuskan tindakan pada target.
Jangan memulihkan backup ke sumber secara membabi buta.

## 9. Kriteria keputusan

**Lulus untuk pengujian terkontrol** hanya jika semua prasyarat, target,
backup/restore-test, trigger review, privilege, skema, baseline, postcondition,
dan perbandingan exact data di atas lulus serta tidak ada writer aktif.

**Gagal / hentikan** bila target tidak tepat, ada trigger pada empat tabel,
precondition skema/data tidak cocok, output/error tidak lengkap, ada perubahan
admin/hash/session tak terduga, perbedaan FK/index, atau histori tidak identik.
Jangan menafsirkan kegagalan sebagai izin untuk bypass guard atau mencoba ulang.

Aplikasi/API/worker hanya boleh dijalankan kembali setelah migrasi dan semua
verifikasi independen lulus, helper dibersihkan, tidak ada kondisi parsial,
dan operator memastikan versi aplikasi yang akan dijalankan kompatibel dengan
role/schema hasil migrasi. Dokumen ini tidak membuktikan kesiapan aplikasi.
