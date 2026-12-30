from decimal import Decimal
from pathlib import Path

import pytest
from app.config import ConfigError, load_config

ROOT = Path(__file__).resolve().parents[2]


def test_example_has_five_accounts_and_decimal_tolerance():
    config = load_config(ROOT / "accounts.example.yaml")
    assert len(config.accounts) == 5
    assert config.tolerance == Decimal("0.005")
    assert [item.mode for item in config.accounts if item.exchange == "bitget"] == [
        "classic",
        "unified",
    ]


@pytest.mark.parametrize(
    "replacement",
    [
        "mode: wrong",
        "key_ref: keychain:other/bybit",
        "id: ../../escape",
        "api_secret: dont-print-this",
        "exchange: unsupported",
    ],
)
def test_rejects_invalid_account_without_echoing_input(tmp_path, replacement):
    source = """accounts:
  - id: bybit
    exchange: bybit
    label: Bybit
    mode: unified
    key_ref: keychain:exchange-dashboard/bybit
"""
    key = replacement.split(":", 1)[0]
    if key == "api_secret":
        source += f"    {replacement}\n"
    else:
        source = "\n".join(
            line.replace(line.strip().removeprefix("- "), replacement)
            if line.strip().removeprefix("- ").startswith(key + ":")
            else line
            for line in source.splitlines()
        )
    path = tmp_path / "accounts.yaml"
    path.write_text(source)
    with pytest.raises(ConfigError) as error:
        load_config(path)
    assert "dont-print-this" not in str(error.value)
    assert "../../escape" not in str(error.value)


def test_duplicate_yaml_keys_are_rejected(tmp_path):
    path = tmp_path / "accounts.yaml"
    path.write_text("accounts: []\naccounts: []\n")
    with pytest.raises(ConfigError, match="unique"):
        load_config(path)


def test_unsafe_yaml_constructor_is_rejected(tmp_path):
    path = tmp_path / "accounts.yaml"
    path.write_text("!!python/object/apply:os.system ['never-run']")
    with pytest.raises(ConfigError):
        load_config(path)


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-0.1", "0", "0.9"])
def test_invalid_decimal_tolerance(tmp_path, value):
    source = (ROOT / "accounts.example.yaml").read_text().replace('"0.005"', f'"{value}"')
    path = tmp_path / "accounts.yaml"
    path.write_text(source)
    with pytest.raises(ConfigError):
        load_config(path)


def test_manual_holdings_parse_and_reject_bad_entries(tmp_path):
    valid = """accounts:
  - id: bitget-2
    exchange: bitget
    label: Bitget-2
    mode: unified
    key_ref: keychain:exchange-dashboard/bitget-2
    manual_holdings:
      - asset: rGOOGL
        amount: "12.5"
        label: 双币赢理财
"""
    path = tmp_path / "accounts.yaml"
    path.write_text(valid)
    cfg = load_config(path)
    assert len(cfg.accounts[0].manual_holdings) == 1
    item = cfg.accounts[0].manual_holdings[0]
    assert item.asset == "rGOOGL"
    assert item.amount == Decimal("12.5")
    assert item.label == "双币赢理财"

    for bad_amount in ['"0"', '"-5"', '"NaN"', "true"]:
        path.write_text(valid.replace('"12.5"', bad_amount))
        with pytest.raises(ConfigError):
            load_config(path)
