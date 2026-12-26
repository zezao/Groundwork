"""Only the transport module may import LiteLLM or a provider SDK (spec §10.1)."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "groundwork"
TRANSPORT = SRC / "llm_gateway" / "transport.py"

FORBIDDEN = {
    "litellm",
    "openai",
    "anthropic",
    "cohere",
    "groq",
    "mistralai",
    "google",
    "vertexai",
    "azure",
    "boto3",
    "ollama",
    "together",
}
_DYNAMIC_IMPORTS = {"import_module", "__import__"}


def _root(name: str) -> str:
    return name.split(".", 1)[0]


def _imports_in(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(_root(alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                continue
            if node.module:
                found.add(_root(node.module))
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
            if name in _DYNAMIC_IMPORTS and node.args:
                first = node.args[0]
                if isinstance(first, ast.Constant) and isinstance(first.value, str):
                    found.add(_root(first.value))
    return found


def test_no_provider_sdk_imports_outside_the_transport() -> None:
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        for module in _imports_in(path) & FORBIDDEN:
            if path != TRANSPORT:
                offenders.append(f"{path.relative_to(SRC)} imports {module}")
    assert offenders == [], offenders


def test_transport_is_the_litellm_importer() -> None:
    assert "litellm" in _imports_in(TRANSPORT)


def test_provider_payload_fields_stay_inside_the_transport() -> None:
    provider_fields = ("reasoning_content", "provider_specific_fields")
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path == TRANSPORT:
            continue
        text = path.read_text(encoding="utf-8")
        for field_name in provider_fields:
            if field_name in text:
                offenders.append(f"{path.relative_to(SRC)} references {field_name}")
    assert offenders == [], offenders


def test_only_the_transport_creates_a_repair_continuation() -> None:
    """Other modules pass the handle through; they never build provider fields."""

    builders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path == TRANSPORT:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "RepairContinuation"
            ):
                builders.append(path.relative_to(SRC).as_posix())
    assert builders == [], builders
