from pathlib import Path

import pytest

from app.core.errors import InvalidInput
from app.playbooks.files import read_playbooks


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"key: a\nactions: [1]\nactions: []\n", "repeated key"),
        (b"key: [unclosed", "not valid YAML"),
        (b"key: !unknown a", "not valid YAML"),
        (b"key: a\n---\nkey: b\n", "not valid YAML"),
        (b"\xff\xfe\x00", "not valid YAML"),
        (b"key: order-desk", "name: Field required"),
        (None, "no playbook files found"),
    ],
)
def test_unreadable_files_are_refused_with_a_reason(
    tmp_path: Path, content: bytes | None, reason: str
) -> None:
    if content is not None:
        (tmp_path / "broken.yaml").write_bytes(content)
    with pytest.raises(InvalidInput, match=reason):
        read_playbooks(tmp_path)
