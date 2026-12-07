"""Contract tests (rule 5): the frontend's generated API types match the API's OpenAPI schema.

If this fails, a backend model changed: run `python -m scripts.gen_api_types` from backend/ and commit the result;
the frontend type check (src/types/contract.ts) then shows any page type that reads a field the API dropped.
"""

from scripts import gen_api_types


def test_generated_api_types_are_current() -> None:
    committed = gen_api_types.OUT.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert committed == gen_api_types.generate(), "frontend/src/types/api.gen.ts is stale: run python -m scripts.gen_api_types"


def test_renderer_covers_optional_nullable_and_literal_fields() -> None:
    schema = {"components": {"schemas": {"Q": {
        "type": "object", "required": ["a"],
        "properties": {
            "a": {"type": "string"},
            "b": {"anyOf": [{"type": "number"}, {"type": "null"}]},
            "c": {"anyOf": [{"enum": ["live", "close"], "type": "string"}, {"type": "null"}]},
            "d": {"type": "array", "items": {"$ref": "#/components/schemas/R"}},
            "e": {"type": "object", "additionalProperties": {"type": "number"}},
        },
    }}}}
    out = gen_api_types.render(schema)
    assert "  a: string\n  b?: number | null\n  c?: \"live\" | \"close\" | null\n  d?: R[]\n  e?: Record<string, number>" in out
