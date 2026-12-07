from __future__ import annotations

import base64
import hashlib
import hmac

import pytest

from setlister.api.passwords import hash_password, verify_password

pytestmark = pytest.mark.unit


def test_password_hash_format_salts_and_constant_time_verification(monkeypatch: pytest.MonkeyPatch) -> None:
    password = "abc12345"
    stored = hash_password(password)
    other = hash_password(password)
    algorithm, n, r, p, salt, digest = stored.split("$")
    assert [algorithm, n, r, p] == ["scrypt", "16384", "8", "1"]
    assert stored != other
    assert salt != other.split("$")[4]
    salt_bytes = base64.b64decode(salt, validate=True)
    digest_bytes = base64.b64decode(digest, validate=True)
    assert len(salt_bytes) == 16
    assert len(digest_bytes) == 32
    assert digest_bytes == hashlib.scrypt(password.encode(), salt=salt_bytes, n=16384, r=8, p=1, dklen=32)

    comparisons: list[tuple[bytes, bytes]] = []
    compare = hmac.compare_digest

    def compare_spy(left: bytes, right: bytes) -> bool:
        comparisons.append((left, right))
        return compare(left, right)

    monkeypatch.setattr("setlister.api.passwords.hmac.compare_digest", compare_spy)
    assert verify_password(password, stored)
    assert not verify_password("wrong12345", stored)
    assert len(comparisons) == 2
    assert comparisons[0][0] == comparisons[0][1] == digest_bytes
    assert comparisons[1][0] != comparisons[1][1]
    assert verify_password("한글12345", hash_password("한글12345"))


@pytest.mark.parametrize(
    "stored",
    [
        "scrypt$x",
        "",
        "scrypt$16384$8$1$not base64!$not base64!",
        "other$16384$8$1$c2FsdA==$aGFzaA==",
        "scrypt$x$8$1$c2FsdA==$aGFzaA==",
        "scrypt$16383$8$1$c2FsdA==$aGFzaA==",
        "scrypt$16384$8$1$c2FsdA==$aGFzaA==",
        "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$aGFzaA==",
        "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$not base64!",
        "scrypt$16384$8$1$é$aGFzaA==",
        "scrypt$16384$8$1$c2FsdA==$aGFzaA==$extra",
    ],
)
def test_verify_password_rejects_malformed_hash(stored: str) -> None:
    assert verify_password("abc12345", stored) is False
