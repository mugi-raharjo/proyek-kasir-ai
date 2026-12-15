import hashlib
import hmac
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterator, Protocol

from mysql.connector import Error as MySQLError

from password_hashing import verify_password


SESSION_COOKIE_NAME = "kasir_session"
SESSION_MAX_AGE_SECONDS = 8 * 60 * 60
SESSION_LIFETIME = timedelta(seconds=SESSION_MAX_AGE_SECONDS)
STAFF_ROLES = frozenset({"admin", "cashier"})


class AuthStorageUnavailable(RuntimeError):
    pass


class PasswordHashFormatUnknown(AuthStorageUnavailable):
    pass


@dataclass(frozen=True)
class AuthUser:
    user_id: int
    email: str
    role: str
    is_active: bool


@dataclass(frozen=True)
class StoredSession:
    user_id: int
    csrf_token_hash: bytes
    expires_at: datetime
    revoked_at: datetime | None = None


@dataclass(frozen=True)
class LoginSession:
    user: AuthUser
    session_token: str
    csrf_token: str
    expires_at: datetime


@dataclass(frozen=True)
class AuthenticatedSession:
    user: AuthUser
    session_hash: bytes
    csrf_token_hash: bytes
    expires_at: datetime


class AuthRepository(Protocol):
    """Persistence contract; credentials and sessions are never implemented here."""

    def authenticate_credentials(
        self,
        email: str,
        password: str,
    ) -> AuthUser | None: ...

    def create_session(
        self,
        user_id: int,
        session_hash: bytes,
        csrf_token_hash: bytes,
        expires_at: datetime,
    ) -> None: ...

    def get_session(self, session_hash: bytes) -> StoredSession | None: ...

    def get_user(self, user_id: int) -> AuthUser | None: ...

    def revoke_session(
        self,
        session_hash: bytes,
        revoked_at: datetime,
    ) -> None: ...


PasswordVerifier = Callable[[str, str], bool | None]


class DatabaseAuthRepository:
    """MySQL adapter for the supplied app_users/app_sessions columns."""

    def __init__(
        self,
        connection_factory: Callable | None = None,
        password_verifier: PasswordVerifier | None = None,
    ):
        self.connection_factory = (
            connection_factory or self._default_connection_factory
        )
        self.password_verifier = password_verifier

    @staticmethod
    def _default_connection_factory():
        from database import get_connection

        return get_connection()

    @contextmanager
    def _cursor(self, dictionary: bool = False) -> Iterator[tuple]:
        connection = None
        cursor = None
        try:
            connection = self.connection_factory()
            cursor = connection.cursor(dictionary=dictionary)
        except (MySQLError, RuntimeError, ValueError) as error:
            if cursor is not None:
                cursor.close()
            if connection is not None:
                connection.close()
            raise AuthStorageUnavailable(
                "Penyimpanan autentikasi tidak tersedia."
            ) from error

        try:
            yield connection, cursor
        except MySQLError as error:
            try:
                connection.rollback()
            except MySQLError as rollback_error:
                raise AuthStorageUnavailable(
                    "Transaksi autentikasi gagal dan rollback gagal."
                ) from rollback_error
            raise AuthStorageUnavailable(
                "Operasi penyimpanan autentikasi gagal."
            ) from error
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None:
                connection.close()

    @staticmethod
    def _hash_bytes(value: bytes) -> bytes:
        if not isinstance(value, bytes) or len(value) != 32:
            raise ValueError("Hash sesi harus tepat 32 byte.")
        return value

    @staticmethod
    def _to_database_datetime(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Waktu sesi harus memiliki zona waktu.")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _from_database_datetime(value: datetime) -> datetime:
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc)
        return value.replace(tzinfo=timezone.utc)

    def authenticate_credentials(
        self,
        email: str,
        password: str,
    ) -> AuthUser | None:
        if self.password_verifier is None:
            raise PasswordHashFormatUnknown(
                "Verifikasi format password belum dikonfigurasi."
            )
        if not isinstance(password, str) or not password.strip():
            return None

        with self._cursor(dictionary=True) as (_, cursor):
            cursor.execute(
                """
                SELECT id, email, password_hash, role, is_active
                FROM app_users
                WHERE email = %s
                LIMIT 1
                """,
                (email,),
            )
            row = cursor.fetchone()

        if row is None:
            return None

        if not bool(row["is_active"]) or row["role"] not in STAFF_ROLES:
            return None

        password_hash = row["password_hash"]
        if not isinstance(password_hash, str):
            raise PasswordHashFormatUnknown(
                "Format hash password tidak dikenali."
            )
        hasil_verifikasi = self.password_verifier(password, password_hash)
        if hasil_verifikasi is None:
            raise PasswordHashFormatUnknown(
                "Format hash password tidak didukung."
            )
        if not hasil_verifikasi:
            return None

        return AuthUser(
            user_id=row["id"],
            email=row["email"],
            role=row["role"],
            is_active=bool(row["is_active"]),
        )

    def create_session(
        self,
        user_id: int,
        session_hash: bytes,
        csrf_token_hash: bytes,
        expires_at: datetime,
    ) -> None:
        session_hash = self._hash_bytes(session_hash)
        csrf_token_hash = self._hash_bytes(csrf_token_hash)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        expires_at = self._to_database_datetime(expires_at)

        with self._cursor() as (connection, cursor):
            cursor.execute(
                """
                INSERT INTO app_sessions (
                    token_hash, user_id, csrf_token_hash, created_at,
                    expires_at, last_seen_at, revoked_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NULL)
                """,
                (
                    session_hash,
                    user_id,
                    csrf_token_hash,
                    now,
                    expires_at,
                    now,
                ),
            )
            connection.commit()

    def get_session(self, session_hash: bytes) -> StoredSession | None:
        session_hash = self._hash_bytes(session_hash)
        with self._cursor(dictionary=True) as (connection, cursor):
            cursor.execute(
                """
                UPDATE app_sessions
                SET last_seen_at = UTC_TIMESTAMP(6)
                WHERE token_hash = %s
                  AND revoked_at IS NULL
                  AND expires_at > UTC_TIMESTAMP(6)
                """,
                (session_hash,),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return None

            cursor.execute(
                """
                SELECT user_id, csrf_token_hash, expires_at, revoked_at
                FROM app_sessions
                WHERE token_hash = %s
                """,
                (session_hash,),
            )
            row = cursor.fetchone()
            if row is None:
                connection.rollback()
                return None
            connection.commit()

        csrf_token_hash = row["csrf_token_hash"]
        if not isinstance(csrf_token_hash, bytes) or len(csrf_token_hash) != 32:
            raise AuthStorageUnavailable(
                "Hash CSRF di penyimpanan tidak valid."
            )
        expires_at = self._from_database_datetime(row["expires_at"])
        revoked_at = row["revoked_at"]
        if revoked_at is not None:
            revoked_at = self._from_database_datetime(revoked_at)
        return StoredSession(
            user_id=row["user_id"],
            csrf_token_hash=csrf_token_hash,
            expires_at=expires_at,
            revoked_at=revoked_at,
        )

    def get_user(self, user_id: int) -> AuthUser | None:
        with self._cursor(dictionary=True) as (_, cursor):
            cursor.execute(
                """
                SELECT id, email, role, is_active
                FROM app_users
                WHERE id = %s
                LIMIT 1
                """,
                (user_id,),
            )
            row = cursor.fetchone()

        if row is None:
            return None
        return AuthUser(
            user_id=row["id"],
            email=row["email"],
            role=row["role"],
            is_active=bool(row["is_active"]),
        )

    def revoke_session(
        self,
        session_hash: bytes,
        revoked_at: datetime,
    ) -> None:
        session_hash = self._hash_bytes(session_hash)
        revoked_at = self._to_database_datetime(revoked_at)
        with self._cursor() as (connection, cursor):
            cursor.execute(
                """
                UPDATE app_sessions
                SET revoked_at = %s
                WHERE token_hash = %s
                  AND revoked_at IS NULL
                """,
                (revoked_at, session_hash),
            )
            connection.commit()


def get_auth_repository() -> AuthRepository:
    return DatabaseAuthRepository(password_verifier=verify_password)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def create_login_session(
    repository: AuthRepository,
    email: str,
    password: str,
) -> LoginSession | None:
    user = repository.authenticate_credentials(email, password)
    if (
        user is None
        or not user.is_active
        or user.role not in STAFF_ROLES
    ):
        return None

    session_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + SESSION_LIFETIME

    repository.create_session(
        user.user_id,
        hash_token(session_token),
        hash_token(csrf_token),
        expires_at,
    )
    return LoginSession(
        user=user,
        session_token=session_token,
        csrf_token=csrf_token,
        expires_at=expires_at,
    )


def resolve_session(
    repository: AuthRepository,
    session_token: str | None,
) -> AuthenticatedSession | None:
    if not session_token:
        return None

    session_hash = hash_token(session_token)
    session = repository.get_session(session_hash)
    if session is None or session.revoked_at is not None:
        return None

    if (
        session.expires_at.tzinfo is None
        or session.expires_at.utcoffset() is None
        or session.expires_at <= datetime.now(timezone.utc)
    ):
        return None

    user = repository.get_user(session.user_id)
    if (
        user is None
        or not user.is_active
        or user.role not in STAFF_ROLES
    ):
        return None

    return AuthenticatedSession(
        user=user,
        session_hash=session_hash,
        csrf_token_hash=session.csrf_token_hash,
        expires_at=session.expires_at,
    )


def verify_csrf_token(
    identity: AuthenticatedSession,
    csrf_token: str | None,
) -> bool:
    if not csrf_token:
        return False
    return hmac.compare_digest(
        identity.csrf_token_hash,
        hash_token(csrf_token),
    )
