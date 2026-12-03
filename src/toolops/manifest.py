"""Closed manifest schema, YAML loading and canonical digest."""

from __future__ import annotations

import re
from typing import Any, Literal

import jsonschema
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .canonical import sha256_hex
from .errors import InvalidInput
from .projection import ProjectionError, compile_projection

NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,62}$")
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]{0,63}$")
SUPPORTED_DIALECTS = {
    "https://json-schema.org/draft/2020-12/schema",
    "https://json-schema.org/draft/2019-09/schema",
}


class _ManifestModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=False)


class RateLimit(_ManifestModel):
    requests: int = Field(gt=0, le=100000)
    window_seconds: int = Field(gt=0, le=86400)


class Limits(_ManifestModel):
    timeout_seconds: int = Field(gt=0, le=600)
    retries: int = Field(ge=0, le=3)
    rate_limit: RateLimit


class ApprovalPolicy(_ManifestModel):
    required: bool
    approvers: list[str] = Field(default_factory=list)


class MCPBinding(_ManifestModel):
    endpoint: str = Field(min_length=1, max_length=128)
    tool_name: str = Field(min_length=1, max_length=256)
    protocol_version: str = Field(min_length=1, max_length=32)
    schema_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    projection: dict[str, str] = Field(default_factory=dict)


class CLIBinding(_ManifestModel):
    profile: str = Field(min_length=1, max_length=128)
    profile_revision: str = Field(min_length=1, max_length=64)
    profile_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class Binding(_ManifestModel):
    type: Literal["mcp", "cli"]
    mcp: MCPBinding | None = None
    cli: CLIBinding | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> "Binding":
        configured = [b for b in (self.mcp, self.cli) if b is not None]
        if len(configured) != 1:
            raise ValueError("exactly one of binding.mcp or binding.cli is required")
        if self.type == "mcp" and self.mcp is None:
            raise ValueError("binding.type is mcp but binding.mcp is absent")
        if self.type == "cli" and self.cli is None:
            raise ValueError("binding.type is cli but binding.cli is absent")
        return self


class Manifest(_ManifestModel):
    manifest_version: Literal[1]
    name: str
    version: str
    owner: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=2000)
    side_effects: Literal["read_only", "mutating"]
    scopes: list[str] = Field(default_factory=list)
    secret_refs: list[str] = Field(default_factory=list)
    limits: Limits
    approval: ApprovalPolicy
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    binding: Binding

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        if not NAME_RE.match(value):
            raise ValueError("name must match ^[a-z][a-z0-9-]{1,62}$")
        return value

    @field_validator("version")
    @classmethod
    def valid_version(cls, value: str) -> str:
        if not VERSION_RE.match(value):
            raise ValueError("version must match ^[0-9A-Za-z][0-9A-Za-z._-]{0,63}$")
        return value

    @field_validator("scopes", "secret_refs")
    @classmethod
    def unique_strings(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("values must be unique")
        for item in value:
            if not item or len(item) > 128:
                raise ValueError("scope and secret reference names must be 1-128 chars")
        return value

    @field_validator("input_schema", "output_schema")
    @classmethod
    def valid_schema(cls, value: dict[str, Any]) -> dict[str, Any]:
        dialect = value.get("$schema")
        if dialect not in SUPPORTED_DIALECTS:
            raise ValueError("schema must declare a supported $schema dialect")
        if value.get("type") != "object":
            raise ValueError("schema type must be object")
        try:
            jsonschema.Draft202012Validator.check_schema(value)
        except jsonschema.SchemaError as exc:
            raise ValueError(f"invalid JSON Schema: {exc.message}") from exc
        return value

    @model_validator(mode="after")
    def binding_consistent(self) -> "Manifest":
        if self.binding.mcp is not None:
            projection = self.binding.mcp.projection
            try:
                compile_projection(projection)
            except ProjectionError as exc:
                raise ValueError(str(exc)) from exc
            properties = set((self.output_schema.get("properties") or {}).keys())
            if set(projection) != properties:
                raise ValueError(
                    "mcp projection keys must equal the output schema properties"
                )
        return self

    def digest(self) -> str:
        return sha256_hex(self.model_dump(mode="json"))


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects duplicate mapping keys instead of hiding them."""


def _construct_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False):
    seen: set[Any] = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


def parse_manifest(text: str) -> Manifest:
    try:
        document = yaml.load(text, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as exc:
        raise InvalidInput(f"manifest is not valid YAML: {exc.__class__.__name__}") from exc
    if not isinstance(document, dict):
        raise InvalidInput("manifest must be a YAML mapping")
    try:
        return Manifest.model_validate(document)
    except ValidationError as exc:
        issues = [
            {"loc": ".".join(str(part) for part in err["loc"]), "msg": err["msg"]}
            for err in exc.errors()[:10]
        ]
        raise InvalidInput("manifest failed validation", detail={"issues": issues}) from exc
