import argparse
import getpass
import hmac
import os
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Generator, Protocol, Sequence

from mysql.connector import Error as MySQLError
from mysql.connector import IntegrityError

from password_hashing import PasswordHashingError, PasswordInputError, hash_password


TARGET_DATABASE = "db_kasir"
_LOCAL_ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
_EMAIL_PATTERN = re.compile(
    rf"^{_LOCAL_ATOM}(?:\.{_LOCAL_ATOM})*@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$"
)
_AUTH_CLAUSE_PATTERN = re.compile(
    r"\s+IDENTIFIED\b.*$",
    re.IGNORECASE | re.DOTALL,
)
_MYSQL_SAFE_MESSAGES = {
    1044: "Akun database tidak memiliki izin untuk memilih database.",
    1045: "Akses database ditolak; periksa konfigurasi koneksi dan hak akses.",
    1049: "Database yang diminta tidak ditemukan.",
    1054: "Kolom yang diperlukan tidak ditemukan.",
    1062: "Nilai unik sudah digunakan.",
    1142: "Akun database tidak memiliki izin yang diperlukan.",
    1146: "Tabel yang diperlukan tidak ditemukan.",
    1205: "Transaksi mencapai batas waktu lock.",
    1213: "Transaksi dibatalkan karena deadlock.",
    2002: "Server MySQL tidak dapat dijangkau melalui socket.",
    2003: "Server MySQL tidak dapat dijangkau.",
    2005: "Nama host database tidak dapat di-resolve.",
    2006: "Koneksi ke server MySQL terputus.",
    2013: "Koneksi MySQL terputus saat operasi.",
}


class ProvisioningError(RuntimeError):
    pass


class InvalidEmail(ProvisioningError):
    pass


class EmailAlreadyExists(ProvisioningError):
    pass


class AdminAccountNotFound(ProvisioningError):
    pass


class UnsafeDatabaseTarget(ProvisioningError):
    pass


class ResetConfirmationRequired(ProvisioningError):
    pass


class PasswordConfirmationMismatch(ProvisioningError):
    pass


class InteractiveInputRequired(ProvisioningError):
    pass


class ProvisioningStorageError(ProvisioningError):
    pass


@dataclass(frozen=True)
class DatabaseDiagnostic:
    user: str | None
    current_user: str | None
    database: str | None
    grants: tuple[str, ...]


def _safe_exception_diagnostic(error: Exception) -> str:
    exception_type = type(error).__name__
    if isinstance(error, MySQLError):
        error_code = getattr(error, "errno", None)
        code_label = (
            str(error_code) if isinstance(error_code, int) else "tidak tersedia"
        )
        safe_message = _MYSQL_SAFE_MESSAGES.get(
            error_code,
            "Kesalahan MySQL; pesan server disembunyikan.",
        )
        return f"{exception_type} (MySQL {code_label}): {safe_message}"

    if isinstance(error, RuntimeError):
        safe_message = (
            "Operasi runtime provisioning gagal; detail internal disembunyikan."
        )
    elif isinstance(error, ValueError):
        safe_message = (
            "Input atau konfigurasi tidak valid; detail internal disembunyikan."
        )
    else:
        safe_message = "Kesalahan internal; detail disembunyikan."
    return f"{exception_type}: {safe_message}"


class _Cursor(Protocol):
    rowcount: int

    def execute(
        self,
        operation: str,
        params: tuple[object, ...] | None = None,
    ) -> None: ...

    def fetchone(self) -> tuple[object, ...] | None: ...

    def fetchall(self) -> list[tuple[object, ...]]: ...

    def close(self) -> None: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...

    def start_transaction(self) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...

    def close(self) -> None: ...


ConnectionFactory = Callable[[], _Connection]


class _SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message: str) -> None:
        del _message
        self.print_usage(sys.stderr)
        self.exit(2, f"{self.prog}: invalid arguments\n")


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise InvalidEmail("Format email tidak valid.")

    normalized_email = email.strip().lower()
    if (
        len(normalized_email) > 254
        or not _EMAIL_PATTERN.fullmatch(normalized_email)
    ):
        raise InvalidEmail("Format email tidak valid.")

    local_part, domain = normalized_email.rsplit("@", 1)
    if len(local_part) > 64 or len(domain) > 253:
        raise InvalidEmail("Format email tidak valid.")

    return normalized_email


def _default_connection_factory() -> _Connection:
    from database import get_connection

    if os.getenv("DB_NAME", "db_kasir") != TARGET_DATABASE:
        raise UnsafeDatabaseTarget(
            "Konfigurasi database harus menunjuk ke db_kasir."
        )

    return get_connection()


def _default_diagnostic_connection_factory() -> _Connection:
    from database import get_connection_without_database

    return get_connection_without_database()


def _rollback(connection: _Connection) -> None:
    try:
        connection.rollback()
    except MySQLError as error:
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error


@contextmanager
def _target_transaction(
    connection_factory: ConnectionFactory,
) -> Generator[_Cursor, None, None]:
    connection = None
    cursor = None
    transaction_started = False

    try:
        connection = connection_factory()
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE()")
        selected_database = cursor.fetchone()
        if (
            selected_database is None
            or selected_database[0] != TARGET_DATABASE
        ):
            _rollback(connection)
            raise UnsafeDatabaseTarget(
                "Operasi hanya diizinkan pada database db_kasir."
            )

        connection.start_transaction()
        transaction_started = True
        yield cursor
        connection.commit()
    except ProvisioningError:
        if transaction_started and connection is not None:
            _rollback(connection)
        raise
    except MySQLError as error:
        if transaction_started and connection is not None:
            _rollback(connection)
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error
    except (RuntimeError, ValueError) as error:
        if transaction_started and connection is not None:
            _rollback(connection)
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error
    except Exception:
        if transaction_started and connection is not None:
            connection.rollback()
        raise
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def _create_staff_account(
    email: str,
    password: str,
    role: str,
    *,
    connection_factory: ConnectionFactory | None = None,
) -> None:
    if role not in {"admin", "cashier"}:
        raise ProvisioningError("Role provisioning tidak diizinkan.")
    normalized_email = normalize_email(email)
    encoded_hash = hash_password(password)
    factory = connection_factory or _default_connection_factory
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    with _target_transaction(factory) as cursor:
        cursor.execute(
            """
            SELECT id
            FROM app_users
            WHERE email = %s
            LIMIT 1
            FOR UPDATE
            """,
            (normalized_email,),
        )
        if cursor.fetchone() is not None:
            raise EmailAlreadyExists("Email sudah digunakan.")

        try:
            cursor.execute(
                """
                INSERT INTO app_users (
                    email, password_hash, role, is_active, created_at, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    normalized_email,
                    encoded_hash,
                    role,
                    1,
                    now,
                    now,
                ),
            )
        except IntegrityError as error:
            raise EmailAlreadyExists(
                "Email sudah digunakan. "
                f"{_safe_exception_diagnostic(error)}"
            ) from error


def create_admin_account(
    email: str,
    password: str,
    *,
    connection_factory: ConnectionFactory | None = None,
) -> None:
    _create_staff_account(
        email,
        password,
        "admin",
        connection_factory=connection_factory,
    )


def create_cashier_account(
    email: str,
    password: str,
    *,
    connection_factory: ConnectionFactory | None = None,
) -> None:
    _create_staff_account(
        email,
        password,
        "cashier",
        connection_factory=connection_factory,
    )


def reset_admin_password(
    email: str,
    password: str,
    *,
    confirmed: bool = False,
    connection_factory: ConnectionFactory | None = None,
) -> None:
    if confirmed is not True:
        raise ResetConfirmationRequired(
            "Reset membutuhkan konfirmasi eksplisit."
        )

    normalized_email = normalize_email(email)
    encoded_hash = hash_password(password)
    factory = connection_factory or _default_connection_factory
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    with _target_transaction(factory) as cursor:
        cursor.execute(
            """
            SELECT id
            FROM app_users
            WHERE email = %s AND role = %s
            LIMIT 1
            FOR UPDATE
            """,
            (normalized_email, "admin"),
        )
        account = cursor.fetchone()
        if account is None:
            raise AdminAccountNotFound("Akun admin tidak ditemukan.")

        admin_id = account[0]
        cursor.execute(
            """
            UPDATE app_users
            SET password_hash = %s, updated_at = %s
            WHERE id = %s AND role = %s
            """,
            (encoded_hash, now, admin_id, "admin"),
        )
        if cursor.rowcount != 1:
            raise AdminAccountNotFound("Akun admin tidak ditemukan.")

        cursor.execute(
            """
            UPDATE app_sessions
            SET revoked_at = %s
            WHERE user_id = %s AND revoked_at IS NULL
            """,
            (now, admin_id),
        )


def _sanitize_grant(grant: str) -> str:
    return _AUTH_CLAUSE_PATTERN.sub(" IDENTIFIED <redacted>", grant)


def diagnose_database(
    *,
    connection_factory: ConnectionFactory | None = None,
) -> DatabaseDiagnostic:
    factory = connection_factory or _default_diagnostic_connection_factory
    connection = None
    cursor = None

    try:
        connection = factory()
        cursor = connection.cursor()
        cursor.execute("SELECT USER(), CURRENT_USER(), DATABASE()")
        identity = cursor.fetchone()
        if identity is None or len(identity) != 3:
            raise ProvisioningStorageError(
                "Respons identitas database tidak valid."
            )

        cursor.execute("SHOW GRANTS")
        grants = cursor.fetchall()
        grant_lines = tuple(
            _sanitize_grant(str(row[0]))
            for row in grants
            if row
        )
        return DatabaseDiagnostic(
            user=str(identity[0]) if identity[0] is not None else None,
            current_user=(
                str(identity[1]) if identity[1] is not None else None
            ),
            database=str(identity[2]) if identity[2] is not None else None,
            grants=grant_lines,
        )
    except MySQLError as error:
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error
    except ProvisioningError:
        raise
    except (RuntimeError, ValueError) as error:
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error
    except Exception as error:
        raise ProvisioningStorageError(
            _safe_exception_diagnostic(error)
        ) from error
    finally:
        try:
            if cursor is not None:
                cursor.close()
        finally:
            if connection is not None:
                connection.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = _SafeArgumentParser(
        prog="provision_admin.py",
        description="Provision staff or reset an admin on db_kasir only.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create_command = commands.add_parser("create")
    create_command.add_argument("--email", required=True)

    create_cashier_command = commands.add_parser("create-cashier")
    create_cashier_command.add_argument("--email", required=True)

    reset_command = commands.add_parser("reset")
    reset_command.add_argument("--email", required=True)
    reset_command.add_argument("--confirm-reset", action="store_true")
    commands.add_parser("diagnose")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    connection_factory: ConnectionFactory | None = None,
    input_fn: Callable[[str], str] = input,
    getpass_fn: Callable[[str], str] = getpass.getpass,
    require_tty: bool = True,
) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)

    try:
        if arguments.command == "diagnose":
            diagnostic = diagnose_database(
                connection_factory=connection_factory
            )
            print(f"USER(): {diagnostic.user}")
            print(f"CURRENT_USER(): {diagnostic.current_user}")
            print(f"DATABASE(): {diagnostic.database}")
            for grant in diagnostic.grants:
                print(f"GRANT: {grant}")
            return 0

        email = normalize_email(arguments.email)
        if require_tty and (
            not sys.stdin.isatty() or not sys.stderr.isatty()
        ):
            raise InteractiveInputRequired(
                "Jalankan provisioning dari terminal interaktif."
            )

        if arguments.command == "reset":
            if not arguments.confirm_reset:
                raise ResetConfirmationRequired(
                    "Reset membutuhkan flag --confirm-reset."
                )
            typed_email = input_fn(
                "Ketik ulang email admin untuk mengonfirmasi reset: "
            )
            if not hmac.compare_digest(typed_email.strip().lower(), email):
                raise ResetConfirmationRequired(
                    "Konfirmasi email tidak cocok; reset dibatalkan."
                )

        password = getpass_fn("Password baru: ")
        repeated_password = getpass_fn("Ulangi password baru: ")
        if not hmac.compare_digest(password, repeated_password):
            raise PasswordConfirmationMismatch(
                "Konfirmasi password tidak cocok."
            )

        if arguments.command == "create":
            create_admin_account(
                email,
                password,
                connection_factory=connection_factory,
            )
            print("Akun admin berhasil dibuat.")
        elif arguments.command == "create-cashier":
            create_cashier_account(
                email,
                password,
                connection_factory=connection_factory,
            )
            print("Akun kasir berhasil dibuat.")
        else:
            reset_admin_password(
                email,
                password,
                confirmed=True,
                connection_factory=connection_factory,
            )
            print("Password admin berhasil direset; sesi aktif dicabut.")
    except (ProvisioningError, PasswordInputError, PasswordHashingError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1
    except Exception as error:
        print(_safe_exception_diagnostic(error), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
