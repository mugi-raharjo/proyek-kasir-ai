import os
import mysql.connector
from dotenv import load_dotenv
from datetime import datetime, time, timedelta

load_dotenv()

AUTH_DATABASE_NAME = "db_kasir"


class AdminStatusUnavailable(RuntimeError):
    """Safe, non-sensitive failure while reading admin database status."""


def _get_database_credentials():
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASSWORD")

    if not user or not password:
        raise RuntimeError(
            "DB_USER dan DB_PASSWORD harus dikonfigurasi sebelum koneksi database."
        )

    return user, password


def get_connection():
    database_name = os.getenv("DB_NAME")
    if not database_name:
        raise RuntimeError(
            "DB_NAME harus dikonfigurasi; target database implisit ditolak."
        )
    if database_name != AUTH_DATABASE_NAME:
        raise RuntimeError(
            "Aplikasi hanya diizinkan menggunakan db_kasir."
        )

    user, password = _get_database_credentials()
    koneksi = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database=database_name
    )
    return koneksi


def get_connection_without_database():
    user, password = _get_database_credentials()
    koneksi = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database=None
    )
    return koneksi


def get_test_connection():
    user, password = _get_database_credentials()
    koneksi = mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database="db_kasir_auth_test"
    )
    return koneksi


def get_admin_system_status():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT DATABASE() AS database_name")
        database_row = cursor.fetchone()
        if not isinstance(database_row, dict):
            raise AdminStatusUnavailable(
                "Pemeriksaan nama database memberikan hasil yang tidak valid."
            )
        database_name = database_row.get("database_name")
        if database_name != AUTH_DATABASE_NAME:
            raise AdminStatusUnavailable(
                "Koneksi tidak menunjuk ke database autentikasi yang diizinkan."
            )

        required_tables = (
            "produk",
            "transaksi",
            "detail_transaksi",
            "app_users",
            "app_sessions",
        )
        placeholders = ", ".join(["%s"] * len(required_tables))
        cursor.execute(
            f"""
            SELECT TABLE_NAME AS table_name
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
              AND TABLE_TYPE = 'BASE TABLE'
              AND TABLE_NAME IN ({placeholders})
            """,
            (database_name, *required_tables),
        )
        table_rows = cursor.fetchall()
        if not isinstance(table_rows, (list, tuple)) or any(
            not isinstance(row, dict) or "table_name" not in row
            for row in table_rows
        ):
            raise AdminStatusUnavailable(
                "Pemeriksaan tabel database memberikan hasil yang tidak valid."
            )
        available_tables = {row["table_name"] for row in table_rows}
        table_status = {
            table_name: table_name in available_tables
            for table_name in required_tables
        }

        required_columns = {
            "produk": {"id", "nama", "harga", "stok", "aktif"},
            "transaksi": {
                "id",
                "tanggal",
                "total",
                "uang_diterima",
                "kembalian",
                "user_id",
            },
            "detail_transaksi": {
                "id",
                "transaksi_id",
                "produk_id",
                "harga",
                "jumlah",
                "subtotal",
            },
            "app_users": {
                "id",
                "full_name",
                "email",
                "password_hash",
                "role",
                "is_active",
                "created_at",
                "updated_at",
            },
            "app_sessions": {
                "token_hash",
                "user_id",
                "csrf_token_hash",
                "created_at",
                "expires_at",
                "last_seen_at",
                "revoked_at",
            },
        }
        cursor.execute(
            f"""
            SELECT TABLE_NAME AS table_name, COLUMN_NAME AS column_name
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s
              AND TABLE_NAME IN ({placeholders})
            """,
            (database_name, *required_tables),
        )
        column_rows = cursor.fetchall()
        if not isinstance(column_rows, (list, tuple)) or any(
            not isinstance(row, dict)
            or "table_name" not in row
            or "column_name" not in row
            for row in column_rows
        ):
            raise AdminStatusUnavailable(
                "Pemeriksaan kolom database memberikan hasil yang tidak valid."
            )
        available_columns = {table_name: set() for table_name in required_tables}
        for row in column_rows:
            if row["table_name"] in available_columns:
                available_columns[row["table_name"]].add(row["column_name"])
        column_status = {
            table_name: expected_columns.issubset(
                available_columns[table_name]
            )
            for table_name, expected_columns in required_columns.items()
        }

        active_products = None
        if table_status["produk"]:
            cursor.execute(
                "SELECT COUNT(*) AS jumlah FROM produk WHERE aktif = 1"
            )
            product_row = cursor.fetchone()
            if not isinstance(product_row, dict) or product_row.get("jumlah") is None:
                raise AdminStatusUnavailable(
                    "Pemeriksaan jumlah produk memberikan hasil yang tidak valid."
                )
            active_products = product_row["jumlah"]

        transaction_count = None
        latest_transaction = None
        if table_status["transaksi"]:
            cursor.execute(
                """
                SELECT COUNT(*) AS jumlah, MAX(tanggal) AS terakhir
                FROM transaksi
                """
            )
            transaction_row = cursor.fetchone()
            if (
                not isinstance(transaction_row, dict)
                or transaction_row.get("jumlah") is None
            ):
                raise AdminStatusUnavailable(
                    "Pemeriksaan jumlah transaksi memberikan hasil yang tidak valid."
                )
            transaction_count = transaction_row["jumlah"]
            latest_transaction = transaction_row.get("terakhir")

        return {
            "database_connection": "connected",
            "database_name": database_name,
            "tables": table_status,
            "required_columns": column_status,
            "schema_complete": all(table_status.values())
            and all(column_status.values()),
            "jumlah_produk_aktif": active_products,
            "jumlah_transaksi": transaction_count,
            "transaksi_terakhir": latest_transaction,
        }
    except AdminStatusUnavailable:
        raise
    except (mysql.connector.Error, RuntimeError) as error:
        raise AdminStatusUnavailable(
            "Pemeriksaan status database tidak tersedia."
        ) from error
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def get_products():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute("""
        SELECT id, nama, harga, stok
        FROM produk
        WHERE aktif = 1
    """)

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_all_products():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute("""
        SELECT id, nama, harga, stok, aktif
        FROM produk
        ORDER BY nama ASC, id ASC
    """)

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_product_by_id(produk_id):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, nama, harga, stok, aktif FROM produk WHERE id = %s",
            (produk_id,)
        )

        return cursor.fetchone()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

def tambah_produk(nama, harga, stok):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()
        cursor.execute(
            "INSERT INTO produk (nama, harga, stok) VALUES (%s, %s, %s)",
            (nama, harga, stok)
        )

        koneksi.commit()

        produk_id = cursor.lastrowid

        return produk_id

    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        if koneksi is not None:
            koneksi.close()


def update_produk(produk_id, nama, harga):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()
        cursor.execute(
            "SELECT id FROM produk WHERE id = %s FOR UPDATE",
            (produk_id,)
        )

        if cursor.fetchone() is None:
            koneksi.rollback()
            return False

        cursor.execute(
            """
            UPDATE produk
            SET nama = %s, harga = %s
            WHERE id = %s
            """,
            (nama, harga, produk_id)
        )
        koneksi.commit()
        return True

    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        if koneksi is not None:
            koneksi.close()


def produk_memiliki_transaksi(produk_id):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM detail_transaksi WHERE produk_id = %s",
            (produk_id,)
        )

        hasil = cursor.fetchone()

        return hasil[0] > 0

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

def hapus_produk(produk_id):
    koneksi = get_connection()
    cursor = koneksi.cursor()

    try:
        cursor.execute(
            "DELETE FROM produk WHERE id = %s",
            (produk_id,)
        )

        koneksi.commit()

        return True

    except Exception:
        koneksi.rollback()
        raise

    finally:
        cursor.close()
        koneksi.close()

def nonaktifkan_produk(produk_id):
    koneksi = get_connection()
    cursor = koneksi.cursor()

    try:
        cursor.execute(
            "UPDATE produk SET aktif = 0 WHERE id = %s",
            (produk_id,)
        )

        koneksi.commit()

        return True

    except Exception:
        koneksi.rollback()
        raise

    finally:
        cursor.close()
        koneksi.close()


def ubah_stok_produk(produk_id, jumlah, operasi):
    if not isinstance(jumlah, int) or isinstance(jumlah, bool) or jumlah <= 0:
        raise ValueError("Jumlah perubahan stok harus lebih dari 0.")

    if operasi not in {"tambah", "kurangi"}:
        raise ValueError("Operasi stok tidak valid.")

    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()
        cursor.execute(
            "SELECT stok FROM produk WHERE id = %s FOR UPDATE",
            (produk_id,)
        )
        hasil = cursor.fetchone()

        if hasil is None:
            koneksi.rollback()
            return None

        stok_sekarang = hasil[0]
        if operasi == "kurangi" and jumlah > stok_sekarang:
            raise ValueError("Jumlah pengurangan melebihi stok tersedia.")

        if operasi == "tambah":
            stok_baru = stok_sekarang + jumlah
        else:
            stok_baru = stok_sekarang - jumlah

        cursor.execute(
            "UPDATE produk SET stok = %s WHERE id = %s",
            (stok_baru, produk_id)
        )

        if cursor.rowcount != 1:
            raise RuntimeError("Perubahan stok tidak memperbarui satu produk.")

        koneksi.commit()
        return stok_baru

    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        if koneksi is not None:
            koneksi.close()


def ubah_status_produk(produk_id, aktif):
    if not isinstance(aktif, bool):
        raise ValueError("Status produk tidak valid.")

    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()
        cursor.execute(
            "SELECT id FROM produk WHERE id = %s FOR UPDATE",
            (produk_id,),
        )
        if cursor.fetchone() is None:
            koneksi.rollback()
            return False

        cursor.execute(
            "UPDATE produk SET aktif = %s WHERE id = %s",
            (int(aktif), produk_id),
        )
        koneksi.commit()
        return True
    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if koneksi is not None:
            koneksi.close()


def hapus_atau_nonaktifkan_produk(produk_id):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()
        cursor.execute(
            "SELECT id FROM produk WHERE id = %s FOR UPDATE",
            (produk_id,)
        )

        if cursor.fetchone() is None:
            koneksi.rollback()
            return None

        cursor.execute(
            """
            SELECT 1
            FROM detail_transaksi
            WHERE produk_id = %s
            LIMIT 1
            """,
            (produk_id,)
        )
        memiliki_riwayat = cursor.fetchone() is not None

        if memiliki_riwayat:
            cursor.execute(
                "UPDATE produk SET aktif = 0 WHERE id = %s",
                (produk_id,)
            )
            aksi = "dinonaktifkan"
        else:
            cursor.execute(
                "DELETE FROM produk WHERE id = %s",
                (produk_id,)
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Penghapusan produk tidak berhasil.")
            aksi = "dihapus permanen"

        koneksi.commit()
        return aksi

    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()
        if koneksi is not None:
            koneksi.close()


def simpan_transaksi(
    daftar_barang,
    total,
    uang_diterima,
    kembalian,
    *,
    kasir_user_id=None,
):

    if not isinstance(daftar_barang, list) or not daftar_barang:
        raise ValueError("Keranjang transaksi tidak boleh kosong.")

    if not all(
        isinstance(nilai, int) and not isinstance(nilai, bool)
        for nilai in [total, uang_diterima, kembalian]
    ):
        raise ValueError(
            "Total, pembayaran, dan kembalian harus berupa bilangan bulat."
        )

    total_validasi = 0

    for barang in daftar_barang:
        if not isinstance(barang, dict):
            raise ValueError("Setiap barang harus berupa dictionary.")

        kolom_wajib = [
            "produk_id",
            "nama",
            "harga",
            "jumlah",
            "subtotal"
        ]

        if not all(kolom in barang for kolom in kolom_wajib):
            raise ValueError("Data barang tidak lengkap.")
        produk_id = barang["produk_id"]
        harga = barang["harga"]
        jumlah = barang["jumlah"]
        subtotal = barang["subtotal"]

        if not all(
            isinstance(nilai, int) and not isinstance(nilai, bool)
            for nilai in [produk_id, harga, jumlah, subtotal]
        ):
            raise ValueError("Data barang harus berupa bilangan bulat.")

        if produk_id <= 0 or harga <= 0 or jumlah <= 0:
            raise ValueError("ID, harga, dan jumlah harus lebih dari 0.")

        subtotal_validasi = harga * jumlah

        if subtotal != subtotal_validasi:
            raise ValueError(
                f"Subtotal barang {barang['nama']} tidak sesuai."
            )

        total_validasi += subtotal_validasi

    if total != total_validasi:
        raise ValueError("Total transaksi tidak sesuai dengan detail barang.")

    if uang_diterima < total_validasi:
        raise ValueError("Uang pembayaran tidak mencukupi.")

    if kembalian != uang_diterima - total_validasi:
        raise ValueError("Perhitungan kembalian tidak sesuai.")

    if kasir_user_id is not None and (
        not isinstance(kasir_user_id, int)
        or isinstance(kasir_user_id, bool)
        or kasir_user_id <= 0
    ):
        raise ValueError("ID kasir harus berupa bilangan bulat positif.")

    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()

        for barang in daftar_barang:
            cursor.execute(
                """
                SELECT harga, stok, aktif
                FROM produk
                WHERE id = %s
                FOR UPDATE
                """,
                (barang["produk_id"],)
            )

            produk = cursor.fetchone()

            if produk is None:
                raise ValueError(
                    f"Produk {barang['nama']} tidak ditemukan."
                )

            harga_database, stok_database, aktif_database = produk

            if aktif_database == 0:
                raise ValueError(
                    f"Produk {barang['nama']} sudah tidak aktif."
                )

            if barang["harga"] != harga_database:
                raise ValueError(
                    f"Harga produk {barang['nama']} telah berubah."
                )

            if barang["jumlah"] > stok_database:
                raise ValueError(
                    f"Stok produk {barang['nama']} tidak mencukupi."
                )

        if kasir_user_id is None:
            cursor.execute(
                """
                INSERT INTO transaksi (total, uang_diterima, kembalian)
                VALUES (%s, %s, %s)
                """,
                (total, uang_diterima, kembalian)
            )
        else:
            cursor.execute(
                """
                INSERT INTO transaksi (
                    user_id, total, uang_diterima, kembalian
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    kasir_user_id,
                    total,
                    uang_diterima,
                    kembalian,
                )
            )

        transaksi_id = cursor.lastrowid

        for barang in daftar_barang:
            cursor.execute(
                """
                UPDATE produk
                SET stok = stok - %s
                WHERE id = %s AND stok >= %s
                """,
                (
                    barang["jumlah"],
                    barang["produk_id"],
                    barang["jumlah"]
                )
            )

            if cursor.rowcount == 0:
                raise ValueError(
                    f"Stok produk {barang['nama']} tidak mencukupi."
                )

            cursor.execute(
                """
                INSERT INTO detail_transaksi
                (transaksi_id, produk_id, harga, jumlah, subtotal)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    transaksi_id,
                    barang["produk_id"],
                    barang["harga"],
                    barang["jumlah"],
                    barang["subtotal"]
                )
            )

        koneksi.commit()
        return transaksi_id

    except Exception:
        if koneksi is not None:
            koneksi.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        if koneksi is not None:
            koneksi.close()

def _transaction_filter_clause(
    alias,
    from_date=None,
    to_date=None,
    search=None,
):
    conditions = []
    parameters = []
    if from_date is not None:
        conditions.append(f"{alias}.tanggal >= %s")
        parameters.append(datetime.combine(from_date, time.min))
    if to_date is not None:
        conditions.append(f"{alias}.tanggal < %s")
        parameters.append(
            datetime.combine(to_date + timedelta(days=1), time.min)
        )
    if search:
        conditions.append(
            f"(CAST({alias}.id AS CHAR) LIKE %s "
            "OR COALESCE(produk.nama, '') LIKE %s)"
        )
        pattern = f"%{search.strip()}%"
        parameters.extend((pattern, pattern))
    return conditions, parameters


def _get_transaction_rows(
    *,
    user_id=None,
    from_date=None,
    to_date=None,
    search=None,
):
    koneksi = None
    cursor = None
    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)
        conditions, parameters = _transaction_filter_clause(
            "transaksi",
            from_date,
            to_date,
            search,
        )
        if user_id is not None:
            conditions.insert(0, "transaksi.user_id = %s")
            parameters.insert(0, user_id)
        where_clause = (
            f"WHERE {' AND '.join(conditions)}" if conditions else ""
        )
        cursor.execute(
            f"""
            SELECT
                transaksi.id,
                transaksi.tanggal,
                transaksi.total,
                transaksi.uang_diterima,
                transaksi.kembalian,
                detail_transaksi.produk_id,
                produk.nama,
                detail_transaksi.harga,
                detail_transaksi.jumlah,
                detail_transaksi.subtotal
            FROM transaksi
            LEFT JOIN detail_transaksi
                ON transaksi.id = detail_transaksi.transaksi_id
            LEFT JOIN produk
                ON detail_transaksi.produk_id = produk.id
            {where_clause}
            ORDER BY transaksi.id DESC, produk.nama ASC
            """,
            tuple(parameters),
        )
        return cursor.fetchall()
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_riwayat_transaksi(from_date=None, to_date=None, search=None):
    return _get_transaction_rows(
        from_date=from_date,
        to_date=to_date,
        search=search,
    )


def get_detail_transaksi(id_transaksi):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
            transaksi.id,
            transaksi.tanggal,
            transaksi.total,
            transaksi.uang_diterima,
            transaksi.kembalian,
            produk.nama,
            detail_transaksi.harga,
            detail_transaksi.jumlah,
            detail_transaksi.subtotal
            FROM transaksi
            LEFT JOIN detail_transaksi
            ON transaksi.id = detail_transaksi.transaksi_id
            LEFT JOIN produk
            ON detail_transaksi.produk_id = produk.id
            WHERE transaksi.id = %s
            ORDER BY produk.nama ASC
            """,
            (id_transaksi,)
        )

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_riwayat_transaksi_user(
    user_id,
    from_date=None,
    to_date=None,
    search=None,
):
    return _get_transaction_rows(
        user_id=user_id,
        from_date=from_date,
        to_date=to_date,
        search=search,
    )


def get_detail_transaksi_user(id_transaksi, user_id):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
                transaksi.id,
                transaksi.tanggal,
                transaksi.total,
                transaksi.uang_diterima,
                transaksi.kembalian,
                produk.nama,
                detail_transaksi.harga,
                detail_transaksi.jumlah,
                detail_transaksi.subtotal
            FROM transaksi
            LEFT JOIN detail_transaksi
                ON transaksi.id = detail_transaksi.transaksi_id
            LEFT JOIN produk
                ON detail_transaksi.produk_id = produk.id
            WHERE transaksi.id = %s AND transaksi.user_id = %s
            ORDER BY produk.nama ASC
            """,
            (id_transaksi, user_id),
        )
        return cursor.fetchall()
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

def get_data_analisis_produk():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                produk.id AS produk_id,
                produk.nama,
                SUM(detail_transaksi.jumlah) AS total_terjual,
                SUM(detail_transaksi.subtotal) AS total_pendapatan
            FROM detail_transaksi
            JOIN produk
            ON detail_transaksi.produk_id = produk.id
            GROUP BY produk.id, produk.nama
            ORDER BY total_terjual DESC
            """
        )

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

def get_ringkasan_penjualan():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS jumlah_transaksi,
                COALESCE(SUM(total), 0) AS total_omzet,
                COALESCE(AVG(total), 0) AS rata_rata_transaksi
            FROM transaksi
            """
        )

        return cursor.fetchone()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

def get_omzet_harian():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                DATE(tanggal) AS tanggal,
                SUM(total) AS omzet
            FROM transaksi
            GROUP BY DATE(tanggal)
            ORDER BY tanggal ASC
            """
        )

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def _analytics_date_filter(from_date=None, to_date=None):
    conditions = []
    parameters = []
    if from_date is not None:
        conditions.append("transaksi.tanggal >= %s")
        parameters.append(datetime.combine(from_date, time.min))
    if to_date is not None:
        conditions.append("transaksi.tanggal < %s")
        parameters.append(
            datetime.combine(to_date + timedelta(days=1), time.min)
        )
    return (
        f"WHERE {' AND '.join(conditions)}" if conditions else "",
        tuple(parameters),
    )


def get_admin_analytics(from_date=None, to_date=None):
    koneksi = None
    cursor = None
    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)
        date_filter, parameters = _analytics_date_filter(from_date, to_date)

        cursor.execute(
            f"""
            SELECT
                COUNT(*) AS jumlah_transaksi,
                COALESCE(SUM(transaksi.total), 0) AS total_omzet,
                COALESCE(AVG(transaksi.total), 0) AS rata_rata_transaksi
            FROM transaksi
            {date_filter}
            """,
            parameters,
        )
        summary = cursor.fetchone() or {
            "jumlah_transaksi": 0,
            "total_omzet": 0,
            "rata_rata_transaksi": 0,
        }
        period_comparison = None
        if from_date is not None and to_date is not None:
            period_days = (to_date - from_date).days + 1
            previous_start = from_date - timedelta(days=period_days)
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS jumlah_transaksi,
                    COALESCE(SUM(total), 0) AS total_omzet,
                    COALESCE(AVG(total), 0) AS rata_rata_transaksi
                FROM transaksi
                WHERE tanggal >= %s AND tanggal < %s
                """,
                (
                    datetime.combine(previous_start, time.min),
                    datetime.combine(from_date, time.min),
                ),
            )
            previous = cursor.fetchone() or {
                "jumlah_transaksi": 0,
                "total_omzet": 0,
                "rata_rata_transaksi": 0,
            }
            previous_revenue = previous["total_omzet"] or 0
            current_revenue = summary["total_omzet"] or 0
            period_comparison = {
                "sebelumnya": previous,
                "perubahan_omzet_persen": (
                    round(
                        float(
                            (current_revenue - previous_revenue)
                            / previous_revenue
                            * 100
                        ),
                        2,
                    )
                    if previous_revenue
                    else None
                ),
            }

        cursor.execute(
            """
            SELECT
                COUNT(*) AS jumlah_produk_aktif,
                COALESCE(SUM(CASE WHEN stok <= 5 THEN 1 ELSE 0 END), 0)
                    AS jumlah_stok_rendah
            FROM produk
            WHERE aktif = 1
            """
        )
        product_summary = cursor.fetchone() or {
            "jumlah_produk_aktif": 0,
            "jumlah_stok_rendah": 0,
        }

        cursor.execute(
            """
            SELECT id, nama, stok
            FROM produk
            WHERE aktif = 1
            ORDER BY stok ASC, nama ASC, id ASC
            LIMIT 5
            """
        )
        lowest_stock_products = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, nama, stok
            FROM produk
            WHERE aktif = 1
            ORDER BY stok DESC, nama ASC, id ASC
            LIMIT 5
            """
        )
        highest_stock_products = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, tanggal, total
            FROM transaksi
            ORDER BY tanggal DESC, id DESC
            LIMIT 5
            """
        )
        recent_transactions = cursor.fetchall()

        cursor.execute(
            f"""
            SELECT
                DATE(transaksi.tanggal) AS tanggal,
                COUNT(*) AS jumlah_transaksi,
                COALESCE(SUM(transaksi.total), 0) AS omzet
            FROM transaksi
            {date_filter}
            GROUP BY DATE(transaksi.tanggal)
            ORDER BY tanggal ASC
            """,
            parameters,
        )
        daily_trend = cursor.fetchall()

        cursor.execute(
            f"""
            SELECT
                detail_transaksi.produk_id,
                COALESCE(produk.nama, 'Produk nonaktif/tidak tersedia')
                    AS nama,
                COALESCE(SUM(detail_transaksi.jumlah), 0) AS total_terjual,
                COALESCE(SUM(detail_transaksi.subtotal), 0)
                    AS total_pendapatan
            FROM detail_transaksi
            JOIN transaksi
                ON transaksi.id = detail_transaksi.transaksi_id
            LEFT JOIN produk
                ON produk.id = detail_transaksi.produk_id
            {date_filter}
            GROUP BY detail_transaksi.produk_id, produk.nama
            ORDER BY total_terjual DESC, total_pendapatan DESC
            """,
            parameters,
        )
        product_sales = cursor.fetchall()

        summary.update(product_summary)
        summary["total_produk_terjual"] = sum(
            row["total_terjual"] or 0 for row in product_sales
        )
        summary["tren_harian"] = daily_trend
        summary["produk_terlaris"] = product_sales
        summary["pendapatan_per_produk"] = product_sales
        summary["produk_stok_terendah"] = lowest_stock_products
        summary["produk_stok_tertinggi"] = highest_stock_products
        summary["aktivitas_transaksi_terbaru"] = recent_transactions
        summary["perbandingan_periode"] = period_comparison
        return summary
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_rentang_penjualan_hari(jumlah_hari):
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor()

        cursor.execute("SELECT NOW()")
        tanggal_akhir = cursor.fetchone()[0]

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

    tanggal_awal = tanggal_akhir - timedelta(days=jumlah_hari)
    return tanggal_awal, tanggal_akhir


def get_ringkasan_omzet_7_hari(rentang=None):
    if rentang is None:
        rentang = get_rentang_penjualan_hari(7)

    tanggal_awal, tanggal_akhir = rentang
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS jumlah_transaksi,
                COALESCE(SUM(total), 0) AS total_omzet,
                COALESCE(AVG(total), 0) AS rata_rata_transaksi
            FROM transaksi
            WHERE tanggal >= %s
            AND tanggal < %s
            """,
            (tanggal_awal, tanggal_akhir)
        )

        return cursor.fetchone()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_data_penjualan_produk(
    jumlah_hari,
    rentang=None,
    termasuk_nonaktif=False
):
    if rentang is None:
        rentang = get_rentang_penjualan_hari(jumlah_hari)

    tanggal_awal, tanggal_akhir = rentang

    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                produk.id AS produk_id,
                produk.nama,
                produk.stok,
                COALESCE(
                    SUM(
                        CASE
                            WHEN transaksi.id IS NOT NULL
                            THEN detail_transaksi.jumlah
                            ELSE 0
                        END
                    ), 0
                ) AS total_terjual
            FROM produk
            LEFT JOIN detail_transaksi
            ON produk.id = detail_transaksi.produk_id
            LEFT JOIN transaksi
            ON detail_transaksi.transaksi_id = transaksi.id
            AND transaksi.tanggal >= %s
            AND transaksi.tanggal < %s
            WHERE (%s = 1 OR produk.aktif = 1)
            GROUP BY produk.id, produk.nama, produk.stok
            ORDER BY total_terjual DESC
            """,
            (tanggal_awal, tanggal_akhir, termasuk_nonaktif)
        )

        return cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()


def get_data_transaksi_produk():
    koneksi = None
    cursor = None

    try:
        koneksi = get_connection()
        cursor = koneksi.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT DISTINCT
                detail_transaksi.transaksi_id,
                produk.id AS produk_id,
                produk.nama
            FROM detail_transaksi
            JOIN produk
            ON detail_transaksi.produk_id = produk.id
            ORDER BY detail_transaksi.transaksi_id, produk.id
            """
        )

        data = cursor.fetchall()

    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if koneksi is not None:
                koneksi.close()

    return data