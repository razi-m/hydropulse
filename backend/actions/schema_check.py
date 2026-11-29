"""A validator for the JSON Schema keywords the action catalog schema uses.

``jsonschema`` is not a project dependency. Any keyword outside the supported
set raises, so a schema change can never be silently ignored.
"""

import re

ANNOTATIONS = {"$schema", "$id", "$defs", "title", "description"}
KEYWORDS = {"$ref", "type", "const", "enum", "required", "properties", "additionalProperties",
            "items", "minItems", "minLength", "pattern", "minimum", "maximum", "anyOf"}


class SchemaError(ValueError):
    pass


def _is(value, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, {"string": str, "array": list, "object": dict}[name])


def _same(a, b) -> bool:
    # JSON keeps true and 1 apart; Python does not.
    return type(a) is type(b) and a == b


def validate(instance, schema: dict, root: dict | None = None, path: str = "$") -> None:
    root = schema if root is None else root
    unknown = set(schema) - KEYWORDS - ANNOTATIONS
    if unknown:
        raise NotImplementedError(f"unsupported schema keywords: {sorted(unknown)}")

    def fail(message: str):
        raise SchemaError(f"{path}: {message}")

    if "$ref" in schema:
        target = root
        for part in schema["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        validate(instance, target, root, path)
    if "anyOf" in schema:
        for option in schema["anyOf"]:
            try:
                validate(instance, option, root, path)
                break
            except SchemaError:
                continue
        else:
            fail("matches none of the allowed forms")
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is(instance, name) for name in names):
            fail(f"expected {' or '.join(names)}")
    if "const" in schema and not _same(instance, schema["const"]):
        fail(f"must be {schema['const']!r}")
    if "enum" in schema and not any(_same(instance, item) for item in schema["enum"]):
        fail(f"{instance!r} is not one of {schema['enum']}")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            fail("too short")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            fail(f"does not match {schema['pattern']}")
    if _is(instance, "number"):
        if "minimum" in schema and instance < schema["minimum"]:
            fail("below the minimum")
        if "maximum" in schema and instance > schema["maximum"]:
            fail("above the maximum")
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            fail("too few items")
        if "items" in schema:
            for index, item in enumerate(instance):
                validate(item, schema["items"], root, f"{path}[{index}]")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                fail(f"missing {key}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                validate(value, properties[key], root, f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                fail(f"unexpected {key}")
