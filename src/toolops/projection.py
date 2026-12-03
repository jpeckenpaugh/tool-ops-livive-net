"""Declarative output projection.

Grammar (closed): a path is one or more segments separated by ``.``. A segment
is a mapping key, optionally followed by one or more ``[<int>]`` indexes.
Examples: ``message``, ``result.items[0].text``. Empty paths, empty segments,
leading/trailing dots and any other characters are rejected.
"""

from __future__ import annotations

import re

from .errors import BackendInvalidOutput

_SEGMENT = re.compile(r"^(?P<key>[A-Za-z_][A-Za-z0-9_-]*)(?P<indexes>(?:\[[0-9]+\])*)$")


class ProjectionError(ValueError):
    pass


def compile_path(path: str) -> list[str | int]:
    if not isinstance(path, str) or not path:
        raise ProjectionError("projection path must be a non-empty string")
    tokens: list[str | int] = []
    for segment in path.split("."):
        match = _SEGMENT.match(segment)
        if not match:
            raise ProjectionError(f"invalid projection segment {segment!r}")
        tokens.append(match.group("key"))
        for index in re.findall(r"\[([0-9]+)\]", match.group("indexes")):
            tokens.append(int(index))
    return tokens


def compile_projection(mapping: dict[str, str]) -> dict[str, list[str | int]]:
    return {field: compile_path(path) for field, path in mapping.items()}


def apply_projection(raw: object, compiled: dict[str, list[str | int]]) -> dict:
    output: dict = {}
    for field, tokens in compiled.items():
        current = raw
        for token in tokens:
            try:
                if isinstance(token, int):
                    if not isinstance(current, list):
                        raise ProjectionError(f"{field}: expected a list")
                    current = current[token]
                else:
                    if not isinstance(current, dict):
                        raise ProjectionError(f"{field}: expected an object")
                    current = current[token]
            except (KeyError, IndexError, TypeError) as exc:
                raise BackendInvalidOutput(
                    "projection target is missing from the backend output",
                    detail={"field": field},
                ) from exc
        output[field] = current
    return output
