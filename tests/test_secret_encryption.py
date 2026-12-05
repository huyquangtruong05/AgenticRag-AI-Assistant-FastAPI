import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cryptography.fernet import Fernet

from app.services.secret_encryption import decrypt_secret, encrypt_secret


class SecretEncryptionTests(unittest.TestCase):
    def test_secret_is_encrypted_and_can_be_decrypted(self):
        plaintext = "credential value that must not be stored as text"
        settings = SimpleNamespace(
            integration_encryption_key=Fernet.generate_key().decode("ascii")
        )

        with patch("app.services.secret_encryption.get_settings", return_value=settings):
            encrypted = encrypt_secret(plaintext)
            self.assertNotIn(plaintext, encrypted)
            self.assertEqual(decrypt_secret(encrypted), plaintext)

    def test_invalid_encryption_key_fails_explicitly(self):
        settings = SimpleNamespace(integration_encryption_key="invalid")
        with patch("app.services.secret_encryption.get_settings", return_value=settings):
            with self.assertRaises(RuntimeError):
                encrypt_secret("credential")


if __name__ == "__main__":
    unittest.main()
