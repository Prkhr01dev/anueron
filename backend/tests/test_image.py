"""How the live server is started, which only the Dockerfile says."""

import json

from uvicorn.main import main

from app.calls.messages import MAX_BROWSER_MESSAGE
from app.core.config import REPO_ROOT


def test_a_live_call_cannot_fill_the_servers_memory() -> None:
    dockerfile = (REPO_ROOT / "Dockerfile").read_text().replace("\\\n", "")
    command = next(line for line in dockerfile.splitlines() if line.startswith('CMD ["uvicorn"'))
    _, *arguments = json.loads(command.removeprefix("CMD "))
    options = main.make_context("uvicorn", arguments).params
    # In UTF-8 a character takes at most four bytes, so nothing the relay accepts is cut off.
    assert options["ws_max_size"] == 4 * MAX_BROWSER_MESSAGE
    assert options["ws_per_message_deflate"] is False
