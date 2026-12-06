"""Guard against committed secrets (spec §11, §13).

This is a coarse repository scan, not a replacement for review: it fails on
recognizable credential shapes and on missing ignore rules for the local data
and secret directories.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "data",
    "secrets",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
}

SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "provider-style secret key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key id"),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"), "GitHub personal access token"),
]


def _iter_text_files() -> list[Path]:
    files: list[Path] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_DIRS for part in path.relative_to(REPO_ROOT).parts):
            continue
        if path.name.startswith(".env") and path.name != ".env.example":
            # Local env files are gitignored; .env.example is safe to scan.
            continue
        files.append(path)
    return files


def test_no_recognizable_secrets_are_committed() -> None:
    findings: list[str] = []
    for path in _iter_text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{path.relative_to(REPO_ROOT)}: {label}")
    assert not findings, "possible secrets found:\n" + "\n".join(findings)


def test_gitignore_protects_local_data_and_secrets() -> None:
    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for rule in ("/secrets/", "/data/", ".env", "*.sqlite", "**/heldout/"):
        assert rule in gitignore, f".gitignore must keep protecting {rule!r}"
