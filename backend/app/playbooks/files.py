"""Reads playbooks from YAML. The result goes through the same service as an API request."""

import re
from collections.abc import Hashable
from pathlib import Path

import yaml
from pydantic import ValidationError

from app.core.errors import InvalidInput, describe_validation
from app.playbooks.spec import PlaybookSpec


class _PlaybookLoader(yaml.SafeLoader):
    """YAML 1.1 reads the key `on` as true. Playbooks use `on`, so only true and false are flags."""

    def construct_mapping(
        self, node: yaml.MappingNode, deep: bool = False
    ) -> dict[Hashable, object]:
        # YAML would silently keep the last of two equal keys, and so drop an approval rule.
        keys = [self.construct_object(key, deep=True) for key, _ in node.value]
        if len({str(key) for key in keys}) != len(keys):
            raise yaml.constructor.ConstructorError(None, None, "repeated key", node.start_mark)
        return super().construct_mapping(node, deep)


_PlaybookLoader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if not tag.endswith(":bool")]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_PlaybookLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf")
)


def read_playbooks(directory: Path) -> dict[str, PlaybookSpec]:
    paths = sorted(directory.glob("*.y*ml"))
    if not paths:
        raise InvalidInput(f"{directory}: no playbook files found")
    return {path.name: _read(path) for path in paths}


def _read(path: Path) -> PlaybookSpec:
    try:
        data = _PlaybookLoader(path.read_text(encoding="utf-8")).get_single_data()
        return PlaybookSpec.model_validate(data)
    except ValidationError as error:
        raise InvalidInput(f"{path.name}: {describe_validation(error.errors())}") from error
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise InvalidInput(f"{path.name}: is not valid YAML: {error}") from error
