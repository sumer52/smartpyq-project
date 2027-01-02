"""Regression guard for the production-readiness dependency stage.

The pinned backend stack had drifted to versions with known CVEs
(python-multipart 0.0.6, jinja2 3.1.2, cryptography 41.0.7, Pillow 10.4.0,
gunicorn 21.2.0, fastapi 0.104.1/starlette 0.27) and still installed
python-jose even though nothing imports it (auth uses PyJWT), which also
pulled in the unmaintained ecdsa package. These floors stop a silent
downgrade back to that set; raise them when the next stage lands.
"""
from importlib import metadata
from pathlib import Path

import pytest

FLOORS = {
    "fastapi": (0, 115, 14),
    "starlette": (0, 40, 0),
    "gunicorn": (23, 0, 0),
    "PyJWT": (2, 10, 1),
    "python-multipart": (0, 0, 20),
    "cryptography": (44, 0, 3),
    "aiohttp": (3, 11, 18),  # 3.11.14 was yanked upstream
    "Pillow": (11, 3, 0),
    "jinja2": (3, 1, 6),
}


def _version_tuple(name):
    parts = []
    for chunk in metadata.version(name).split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


@pytest.mark.parametrize("name,floor", sorted(FLOORS.items()))
def test_dependency_meets_security_floor(name, floor):
    assert _version_tuple(name) >= floor


def test_python_jose_not_required():
    requirements = (
        Path(__file__).resolve().parents[1] / "requirements.txt"
    ).read_text(encoding="utf-8")
    assert "python-jose" not in requirements.replace(
        "# python-jose removed", ""
    )
