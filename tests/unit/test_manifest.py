import pytest

from toolops.errors import InvalidInput
from toolops.projection import ProjectionError, apply_projection, compile_projection
from toolops.manifest import parse_manifest

BASE = """
manifest_version: 1
name: echo
version: 1.0.0
owner: alice
description: test manifest
side_effects: read_only
scopes: [fixture.echo]
secret_refs: []
limits:
  timeout_seconds: 5
  retries: 0
  rate_limit:
    requests: 10
    window_seconds: 60
approval:
  required: true
  approvers: [bob]
input_schema:
  $schema: https://json-schema.org/draft/2020-12/schema
  type: object
  properties:
    message: {type: string}
  required: [message]
  additionalProperties: false
output_schema:
  $schema: https://json-schema.org/draft/2020-12/schema
  type: object
  properties:
    message: {type: string}
  required: [message]
  additionalProperties: false
binding:
  type: mcp
  mcp:
    endpoint: fixture-a
    tool_name: echo
    protocol_version: "2025-11-25"
    projection:
      message: message
"""


def test_valid_manifest_digest_is_stable():
    first = parse_manifest(BASE)
    second = parse_manifest(BASE)
    assert first.digest() == second.digest()
    assert len(first.digest()) == 64


def test_digest_changes_with_version():
    changed = BASE.replace("version: 1.0.0", "version: 1.0.1")
    assert parse_manifest(BASE).digest() != parse_manifest(changed).digest()


def test_duplicate_keys_are_rejected():
    duplicated = BASE.replace("owner: alice", "owner: alice\nowner: bob")
    with pytest.raises(InvalidInput, match="valid YAML"):
        parse_manifest(duplicated)


def test_unknown_fields_are_rejected():
    with pytest.raises(InvalidInput):
        parse_manifest(BASE + "\nunexpected: true\n")


def test_exactly_one_binding():
    text = BASE.replace(
        "binding:\n  type: mcp\n",
        "binding:\n  type: mcp\n  cli:\n    profile: verdict\n    profile_revision: '1'\n"
        "    profile_digest: " + "0" * 64 + "\n",
    )
    with pytest.raises(InvalidInput):
        parse_manifest(text)


def test_projection_grammar_rejects_malformed_paths():
    with pytest.raises(ProjectionError):
        compile_projection({"message": "a..b"})
    with pytest.raises(ProjectionError):
        compile_projection({"message": ""})


def test_projection_reads_nested_values():
    compiled = compile_projection({"first": "items[0].text", "plain": "message"})
    raw = {"items": [{"text": "hello"}], "message": "blue"}
    assert apply_projection(raw, compiled) == {"first": "hello", "plain": "blue"}
