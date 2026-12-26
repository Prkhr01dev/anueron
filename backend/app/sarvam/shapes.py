"""The JSON schema that Sarvam's strict mode is sent for one of our shapes."""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel

# The only keywords in Sarvam's own examples. Its docs do not list what strict mode accepts, so
# limits and references are left out of the request and checked by us instead. With references the
# model gave empty answers to clear questions (measured on 26 Dec 2026).
_DOCUMENTED = frozenset({"type", "enum", "required", "additionalProperties"})


def schema_of(shape: type[BaseModel]) -> dict[str, Any]:
    schema = shape.model_json_schema()
    return _plain(schema, schema.get("$defs", {}))


def _plain(schema: Mapping[str, Any], definitions: Mapping[str, Any]) -> dict[str, Any]:
    if reference := schema.get("$ref"):
        return _plain(definitions[reference.rpartition("/")[2]], definitions)
    if options := schema.get("anyOf"):
        # We only ever write "something, or null".
        [something] = [each for each in options if each.get("type") != "null"]
        plain = _plain(something, definitions)
        if "enum" in plain:
            plain["enum"] = [*plain["enum"], None]
        return {**plain, "type": [plain["type"], "null"]}
    kept = {key: value for key, value in schema.items() if key in _DOCUMENTED}
    if "const" in schema:
        kept["enum"] = [schema["const"]]
    if "properties" in schema:
        kept["properties"] = {
            name: _plain(each, definitions) for name, each in schema["properties"].items()
        }
    if "items" in schema:
        kept["items"] = _plain(schema["items"], definitions)
    return kept
