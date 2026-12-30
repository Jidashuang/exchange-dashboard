"""Credentials live only in macOS Keychain, with no filesystem fallback."""

import json
import re
import sys
from dataclasses import dataclass, field
from typing import Protocol

from app.config import Account


class CredentialError(RuntimeError):
    """Safe reason code; never include a backend exception or credential content."""


@dataclass(frozen=True, repr=False)
class Credentials:
    api_key: str = field(repr=False)
    secret: str = field(repr=False)
    passphrase: str | None = field(default=None, repr=False)

    def __repr__(self) -> str:
        return "Credentials(<redacted>)"

    def validate(self, exchange: str) -> None:
        for value in (self.api_key, self.secret):
            if not isinstance(value, str) or not value or len(value) > 4096:
                raise CredentialError("invalid_credentials")
            if any(ord(char) < 33 or ord(char) == 127 for char in value):
                raise CredentialError("invalid_credentials")
        if exchange == "ibkr" and not re.fullmatch(r"\d{1,32}", self.secret):
            raise CredentialError("invalid_ibkr_query_id")
        if exchange == "bitget" and (
            not isinstance(self.passphrase, str)
            or not self.passphrase
            or len(self.passphrase) > 4096
            or any(ord(char) < 32 or ord(char) == 127 for char in self.passphrase)
        ):
            raise CredentialError("missing_or_invalid_passphrase")


class CredentialStore(Protocol):
    def get(self, account: Account) -> Credentials: ...


class MacOSKeychain:
    USERNAME = "credentials"

    @staticmethod
    def _backend():
        if sys.platform != "darwin":
            raise CredentialError("macos_keychain_required")
        try:
            from keyring.backends.macOS import Keyring

            return Keyring()
        except Exception:
            raise CredentialError("keychain_unavailable") from None

    def get(self, account: Account) -> Credentials:
        try:
            raw = self._backend().get_password(account.keychain_service, self.USERNAME)
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("keychain_access_failed") from None
        if raw is None:
            raise CredentialError("credentials_missing")
        try:
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) - {"api_key", "secret", "passphrase"}:
                raise ValueError
            credentials = Credentials(**data)
            credentials.validate(account.exchange)
        except (ValueError, TypeError, CredentialError):
            raise CredentialError("invalid_keychain_record") from None
        return credentials

    def set(self, account: Account, credentials: Credentials, *, replace: bool = False) -> None:
        credentials.validate(account.exchange)
        backend = self._backend()
        try:
            if (
                backend.get_password(account.keychain_service, self.USERNAME) is not None
                and not replace
            ):
                raise CredentialError("record_exists_use_explicit_replace")
            backend.set_password(
                account.keychain_service,
                self.USERNAME,
                json.dumps(
                    {
                        "api_key": credentials.api_key,
                        "secret": credentials.secret,
                        "passphrase": credentials.passphrase,
                    }
                ),
            )
            verified = self.get(account)
            if verified != credentials:
                raise CredentialError("keychain_write_unverified")
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("keychain_write_failed") from None
