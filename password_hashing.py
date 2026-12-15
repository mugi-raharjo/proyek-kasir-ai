from argon2 import PasswordHasher, extract_parameters, profiles
from argon2.exceptions import HashingError, InvalidHashError, VerificationError


_PASSWORD_PROFILE = profiles.RFC_9106_LOW_MEMORY
_PASSWORD_HASHER = PasswordHasher.from_parameters(_PASSWORD_PROFILE)
_MAX_PASSWORD_BYTES = 1024
_MAX_ENCODED_HASH_LENGTH = 512


class PasswordInputError(ValueError):
    pass


class PasswordHashingError(RuntimeError):
    pass


def _validate_password(password: str) -> None:
    if not isinstance(password, str) or not password.strip():
        raise PasswordInputError("Password tidak boleh kosong.")

    try:
        password_length = len(password.encode("utf-8"))
    except UnicodeEncodeError as error:
        raise PasswordInputError("Password bukan teks UTF-8 yang valid.") from error

    if password_length > _MAX_PASSWORD_BYTES:
        raise PasswordInputError("Password melebihi batas panjang.")


def hash_password(password: str) -> str:
    _validate_password(password)

    try:
        return _PASSWORD_HASHER.hash(password)
    except HashingError as error:
        raise PasswordHashingError("Password tidak dapat di-hash.") from error


def _matches_supported_profile(encoded_hash: str) -> bool:
    if (
        not encoded_hash.startswith("$argon2id$")
        or len(encoded_hash) > _MAX_ENCODED_HASH_LENGTH
    ):
        return False

    try:
        parameters = extract_parameters(encoded_hash)
    except InvalidHashError:
        return False

    return all(
        (
            parameters.type == _PASSWORD_PROFILE.type,
            parameters.version == _PASSWORD_PROFILE.version,
            parameters.salt_len == _PASSWORD_PROFILE.salt_len,
            parameters.hash_len == _PASSWORD_PROFILE.hash_len,
            parameters.time_cost == _PASSWORD_PROFILE.time_cost,
            parameters.memory_cost == _PASSWORD_PROFILE.memory_cost,
            parameters.parallelism == _PASSWORD_PROFILE.parallelism,
        )
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    _validate_password(password)

    if not isinstance(encoded_hash, str):
        return False
    if not _matches_supported_profile(encoded_hash):
        return False

    try:
        return _PASSWORD_HASHER.verify(encoded_hash, password)
    except (InvalidHashError, VerificationError):
        return False
