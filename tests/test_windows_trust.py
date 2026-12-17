from pathlib import Path

import pytest

from scripts.windows_trust import release_allowed, safe_member


@pytest.mark.parametrize("name", ["../escape.dll", "C:\\escape.dll", "\\escape.dll", "a:stream"])
def test_archive_paths_cannot_escape_audit_folder(name):
    with pytest.raises(ValueError):
        safe_member(name)


def test_archive_path_preserves_nested_binary():
    assert safe_member("numpy\\core\\module.pyd") == Path("numpy/core/module.pyd")


def test_unsigned_payload_blocks_even_with_signed_wrapper():
    rows = [
        {"name": "Factory-Intelligence-AI.exe", "status": "Valid"},
        {"name": "payload/module.pyd", "status": "NotSigned"},
    ]
    assert not release_allowed(rows)
    rows[1]["status"] = "HashMismatch"
    assert not release_allowed(rows)
    rows[1]["status"] = "Valid"
    assert release_allowed(rows)
    assert not release_allowed(rows[:1])
    assert not release_allowed([])
