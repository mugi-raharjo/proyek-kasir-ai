from datetime import datetime, timezone

from mysql.connector import IntegrityError

from database import get_connection
from password_hashing import hash_password


class UserManagementError(ValueError):
    pass


def _validate_full_name(full_name):
    if not isinstance(full_name, str):
        raise UserManagementError("Nama lengkap harus berupa teks.")
    normalized_name = full_name.strip()
    if not normalized_name or len(normalized_name) > 150:
        raise UserManagementError(
            "Nama lengkap wajib diisi dan maksimal 150 karakter."
        )
    return normalized_name


def list_users(search=None):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        if search:
            cursor.execute(
                """
                SELECT id, full_name, email, role, is_active, created_at, updated_at
                FROM app_users
                WHERE full_name LIKE %s
                   OR email LIKE %s
                   OR CAST(id AS CHAR) = %s
                ORDER BY role ASC, email ASC
                """,
                (
                    f"%{search.strip()}%",
                    f"%{search.strip()}%",
                    search.strip(),
                ),
            )
        else:
            cursor.execute(
                """
                SELECT id, full_name, email, role, is_active, created_at, updated_at
                FROM app_users
                ORDER BY role ASC, email ASC
                """
            )
        return cursor.fetchall()
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def list_cashiers(search=None, is_active=None):
    conditions = ["role = %s"]
    parameters = ["cashier"]
    if search:
        search_pattern = f"%{search.strip()}%"
        conditions.append("(full_name LIKE %s OR email LIKE %s)")
        parameters.extend((search_pattern, search_pattern))
    if is_active is not None:
        if not isinstance(is_active, bool):
            raise UserManagementError("Filter status akun tidak valid.")
        conditions.append("is_active = %s")
        parameters.append(int(is_active))

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            f"""
            SELECT id, full_name, email, is_active, created_at, updated_at
            FROM app_users
            WHERE {" AND ".join(conditions)}
            ORDER BY full_name ASC, email ASC, id ASC
            """,
            tuple(parameters),
        )
        return cursor.fetchall()
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def create_cashier(full_name, email, password):
    full_name = _validate_full_name(full_name)
    password_hash = hash_password(password)
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO app_users (
                full_name, email, password_hash, role, is_active,
                created_at, updated_at
            )
            VALUES (%s, %s, %s, 'cashier', 1, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """,
            (full_name, email, password_hash),
        )
        cashier_id = cursor.lastrowid
        connection.commit()
        return cashier_id
    except IntegrityError as error:
        if connection is not None:
            connection.rollback()
        if getattr(error, "errno", None) == 1062:
            raise UserManagementError("Email sudah digunakan.") from error
        raise
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def update_cashier(user_id, full_name, email):
    full_name = _validate_full_name(full_name)
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, role FROM app_users WHERE id = %s FOR UPDATE",
            (user_id,),
        )
        account = cursor.fetchone()
        if account is None:
            connection.rollback()
            return False
        if account["role"] != "cashier":
            raise UserManagementError(
                "Fitur ini hanya dapat mengubah akun kasir."
            )
        cursor.execute(
            """
            UPDATE app_users
            SET full_name = %s, email = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s AND role = 'cashier'
            """,
            (full_name, email, user_id),
        )
        connection.commit()
        return True
    except IntegrityError as error:
        if connection is not None:
            connection.rollback()
        if getattr(error, "errno", None) == 1062:
            raise UserManagementError("Email sudah digunakan.") from error
        raise
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def set_cashier_active(user_id, active):
    if not isinstance(active, bool):
        raise UserManagementError("Status akun tidak valid.")

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, role FROM app_users WHERE id = %s FOR UPDATE",
            (user_id,),
        )
        account = cursor.fetchone()
        if account is None:
            connection.rollback()
            return False
        if account["role"] != "cashier":
            raise UserManagementError(
                "Fitur ini hanya dapat mengubah akun kasir."
            )

        cursor.execute(
            """
            UPDATE app_users
            SET is_active = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s AND role = 'cashier'
            """,
            (int(active), user_id),
        )
        if not active:
            cursor.execute(
                """
                UPDATE app_sessions
                SET revoked_at = %s
                WHERE user_id = %s AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).replace(tzinfo=None), user_id),
            )
        connection.commit()
        return True
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def reset_cashier_password(user_id, password):
    password_hash = hash_password(password)
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, role FROM app_users WHERE id = %s FOR UPDATE",
            (user_id,),
        )
        account = cursor.fetchone()
        if account is None:
            connection.rollback()
            return False
        if account["role"] != "cashier":
            raise UserManagementError(
                "Fitur ini hanya dapat mereset akun kasir."
            )

        cursor.execute(
            """
            UPDATE app_users
            SET password_hash = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s AND role = 'cashier'
            """,
            (password_hash, user_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return False
        cursor.execute(
            """
            UPDATE app_sessions
            SET revoked_at = %s
            WHERE user_id = %s AND revoked_at IS NULL
            """,
            (datetime.now(timezone.utc).replace(tzinfo=None), user_id),
        )
        connection.commit()
        return True
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def create_user(email, password, role):
    if role not in {"admin", "cashier"}:
        raise UserManagementError("Role akun tidak valid.")
    password_hash = hash_password(password)
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO app_users (
                email, password_hash, role, is_active, created_at, updated_at
            )
            VALUES (%s, %s, %s, 1, UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """,
            (email, password_hash, role),
        )
        user_id = cursor.lastrowid
        connection.commit()
        return user_id
    except IntegrityError as error:
        if connection is not None:
            connection.rollback()
        if getattr(error, "errno", None) == 1062:
            raise UserManagementError("Email sudah digunakan.") from error
        raise
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def update_user_email(user_id, email):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT id FROM app_users WHERE id = %s", (user_id,))
        if cursor.fetchone() is None:
            connection.rollback()
            return False
        cursor.execute(
            """
            UPDATE app_users
            SET email = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s
            """,
            (email, user_id),
        )
        connection.commit()
        return True
    except IntegrityError as error:
        if connection is not None:
            connection.rollback()
        if getattr(error, "errno", None) == 1062:
            raise UserManagementError("Email sudah digunakan.") from error
        raise
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def set_user_active(user_id, active, acting_user_id):
    if not isinstance(active, bool):
        raise UserManagementError("Status akun tidak valid.")
    if not active and user_id == acting_user_id:
        raise UserManagementError("Admin tidak dapat menonaktifkan akunnya sendiri.")

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id, role, is_active FROM app_users WHERE id = %s FOR UPDATE",
            (user_id,),
        )
        user = cursor.fetchone()
        if user is None:
            connection.rollback()
            return False

        if not active and user["role"] == "admin" and user["is_active"]:
            cursor.execute(
                """
                SELECT id
                FROM app_users
                WHERE role = 'admin' AND is_active = 1
                FOR UPDATE
                """
            )
            active_admins = cursor.fetchall()
            if len(active_admins) <= 1:
                raise UserManagementError(
                    "Admin terakhir yang aktif tidak dapat dinonaktifkan."
                )

        cursor.execute(
            """
            UPDATE app_users
            SET is_active = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s
            """,
            (int(active), user_id),
        )
        if not active:
            cursor.execute(
                """
                UPDATE app_sessions
                SET revoked_at = %s
                WHERE user_id = %s AND revoked_at IS NULL
                """,
                (datetime.now(timezone.utc).replace(tzinfo=None), user_id),
            )
        connection.commit()
        return True
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def reset_user_password(user_id, password):
    password_hash = hash_password(password)

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE app_users
            SET password_hash = %s, updated_at = UTC_TIMESTAMP(6)
            WHERE id = %s
            """,
            (password_hash, user_id),
        )
        if cursor.rowcount != 1:
            connection.rollback()
            return False
        cursor.execute(
            """
            UPDATE app_sessions
            SET revoked_at = %s
            WHERE user_id = %s AND revoked_at IS NULL
            """,
            (datetime.now(timezone.utc).replace(tzinfo=None), user_id),
        )
        connection.commit()
        return True
    except Exception:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()
