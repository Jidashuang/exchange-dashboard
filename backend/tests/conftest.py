"""All test credentials and API responses are synthetic, not captured from an account."""

import pytest
from app.config import Account
from app.secrets import Credentials


@pytest.fixture
def account():
    return Account("bybit", "bybit", "Bybit", "unified", "keychain:exchange-dashboard/bybit")


@pytest.fixture
def credentials():
    return Credentials("synthetic-key", "synthetic-secret", "synthetic-passphrase")
