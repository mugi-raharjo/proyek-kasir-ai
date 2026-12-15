import unittest

from argon2 import extract_parameters
from argon2.low_level import Type

from password_hashing import (
    PasswordInputError,
    hash_password,
    verify_password,
)


class TestPasswordHashing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password = "synthetic-dummy-password"
        cls.encoded_hash = hash_password(cls.password)

    def test_hash_dummy_argon2id_menerima_password_benar(self):
        self.assertTrue(verify_password(self.password, self.encoded_hash))

    def test_hash_dummy_menolak_password_salah(self):
        self.assertFalse(
            verify_password("different-dummy-password", self.encoded_hash)
        )

    def test_hash_rusak_dan_format_tidak_dikenal_ditolak(self):
        for encoded_hash in (
            "$argon2id$malformed",
            "$2b$not-an-argon2id-hash",
            "unknown-format",
        ):
            with self.subTest(encoded_hash=encoded_hash):
                self.assertFalse(
                    verify_password(self.password, encoded_hash)
                )

    def test_password_kosong_ditolak_saat_hash_dan_verifikasi(self):
        with self.assertRaises(PasswordInputError):
            hash_password("")

        with self.assertRaises(PasswordInputError):
            verify_password("", self.encoded_hash)

    def test_hash_menggunakan_profile_rfc_9106_low_memory(self):
        parameters = extract_parameters(self.encoded_hash)

        self.assertLessEqual(len(self.encoded_hash), 255)
        self.assertEqual(parameters.type, Type.ID)
        self.assertEqual(parameters.time_cost, 3)
        self.assertEqual(parameters.memory_cost, 65536)
        self.assertEqual(parameters.parallelism, 4)
        self.assertEqual(parameters.salt_len, 16)
        self.assertEqual(parameters.hash_len, 32)


if __name__ == "__main__":
    unittest.main()
