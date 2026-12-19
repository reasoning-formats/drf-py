"""YAML loading under YAML 1.2 core-schema semantics.

DRF and CRF documents are JSON data (see "Data Model" in the DRF
specification). PyYAML implements YAML 1.1, under which an unquoted `yes`,
`no`, `on`, or `off` is a boolean and an unquoted timestamp is a datetime
object, so the same document would validate differently here than in any
YAML 1.2 tool. The loader below applies the YAML 1.2 core schema instead: only
true/false are booleans, only null/~ is null, integers are decimal (or 0o/0x),
and timestamps stay strings.

This is the approach of the specification repository's `scripts/_common.py`.
"""

from __future__ import annotations

import re
from typing import IO, Any, Iterator, Union

import yaml

__all__ = ["Yaml12Loader", "load_all"]


class Yaml12Loader(yaml.SafeLoader):
    """A safe loader that types plain scalars the way YAML 1.2 core does."""


Yaml12Loader.yaml_implicit_resolvers = {
    key: [(tag, regexp) for tag, regexp in resolvers if tag == "tag:yaml.org,2002:merge"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
for _tag, _pattern, _first in (
    ("tag:yaml.org,2002:bool", r"^(?:true|True|TRUE|false|False|FALSE)$", "tTfF"),
    ("tag:yaml.org,2002:null", r"^(?:~|null|Null|NULL|)$", ["~", "n", "N", ""]),
    ("tag:yaml.org,2002:int", r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$", "-+0123456789"),
    (
        "tag:yaml.org,2002:float",
        r"^(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
        r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$",
        "-+.0123456789",
    ),
):
    Yaml12Loader.add_implicit_resolver(_tag, re.compile(_pattern), list(_first))


def _construct_int(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> int:
    value = str(loader.construct_scalar(node))
    if value.startswith("0o"):
        return int(value[2:], 8)
    if value.startswith("0x"):
        return int(value[2:], 16)
    return int(value, 10)


Yaml12Loader.add_constructor("tag:yaml.org,2002:int", _construct_int)


def load_all(stream: Union[str, bytes, IO[str], IO[bytes]]) -> Iterator[Any]:
    """Parse every document in a YAML (or JSON) stream as YAML 1.2 core."""
    return yaml.load_all(stream, Loader=Yaml12Loader)  # noqa: S506 - a SafeLoader subclass
