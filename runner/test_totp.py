"""TOTP codes against the RFC 6238 test values (SHA-1). Uses only code_at: no state file, no waiting."""
import pytest

from runner import totp

# RFC 6238 appendix B test secret ("12345678901234567890" in base32). Public test value, not a real secret.
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


@pytest.mark.parametrize("unix_time, code", [
    (59, "287082"),
    (1111111109, "081804"),
    (1234567890, "005924"),
])
def test_rfc6238_values(unix_time, code):
    assert totp.code_at(RFC_SECRET, unix_time // totp.PERIOD) == code


def test_secret_spaces_lowercase_and_padding_are_ignored():
    messy = "gezd gnbv gy3t qojq gezd gnbv gy3t qojq===="
    assert totp.code_at(messy, 59 // totp.PERIOD) == "287082"


def test_invalid_secret():
    with pytest.raises(ValueError, match="not valid base32"):
        totp.code_at("not base32!", 1)
