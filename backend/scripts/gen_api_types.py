"""Write the API's response models, read from FastAPI's OpenAPI schema, as TypeScript (contract tests, rule 5).

    python -m scripts.gen_api_types          # from backend/: rewrites frontend/src/types/api.gen.ts

tests/test_contract.py fails when the committed file is stale, and frontend/src/types/contract.ts fails the
frontend type check when a page type uses a field the API does not send.
"""

from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.gen.ts"
HEADER = "// Generated from the FastAPI OpenAPI schema by backend/scripts/gen_api_types.py. Do not edit.\n"


def _ts(schema: dict[str, Any]) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "const" in schema:
        return repr(schema["const"]).replace("'", '"') if isinstance(schema["const"], str) else str(schema["const"])
    if "enum" in schema:
        return " | ".join(f'"{v}"' if isinstance(v, str) else str(v) for v in schema["enum"])
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return " | ".join(dict.fromkeys(_ts(s) for s in schema[key]))
    kind = schema.get("type")
    if kind == "array":
        inner = _ts(schema.get("items", {}))
        return f"({inner})[]" if "|" in inner else f"{inner}[]"
    if kind == "object":
        extra = schema.get("additionalProperties")
        return f"Record<string, {_ts(extra)}>" if isinstance(extra, dict) and extra else "Record<string, unknown>"
    return {"string": "string", "integer": "number", "number": "number", "boolean": "boolean", "null": "null"}.get(
        kind, "unknown"
    )


def render(openapi: dict[str, Any]) -> str:
    parts = [HEADER]
    for name, schema in sorted(openapi.get("components", {}).get("schemas", {}).items()):
        if schema.get("type") != "object" or "properties" not in schema:
            parts.append(f"\nexport type {name} = {_ts(schema)}\n")
            continue
        required = set(schema.get("required", []))
        lines = [f"  {field}{'' if field in required else '?'}: {_ts(prop)}" for field, prop in schema["properties"].items()]
        parts.append(f"\nexport interface {name} {{\n" + "\n".join(lines) + "\n}\n")
    return "".join(parts)


def generate() -> str:
    from app.main import app

    return render(app.openapi())


if __name__ == "__main__":
    OUT.write_text(generate(), encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")
