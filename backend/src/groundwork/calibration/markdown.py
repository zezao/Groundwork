"""A small, strict Markdown reader for calibration authoring documents.

The fixtures are Markdown because the board authors and reviews them by hand.
This reader is deliberately narrow: headings, tables, and label/table pairs.
It never interprets arbitrary Markdown, and it records a line-addressed error
when a document does not match the published authoring format.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .errors import ValidationIssue

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
_SEPARATOR_CELL = re.compile(r"^:?-+:?$")


@dataclass(frozen=True)
class Line:
    number: int
    text: str


@dataclass(frozen=True)
class Section:
    title: str
    level: int
    line: int
    body: list[Line]


@dataclass(frozen=True)
class TableRow:
    line: int
    cells: list[str]


@dataclass(frozen=True)
class Table:
    header: list[str]
    header_line: int
    rows: list[TableRow]
    columns: dict[str, int]

    def cell(self, row: TableRow, key: str) -> str:
        index = self.columns.get(key)
        if index is None or index >= len(row.cells):
            return ""
        return row.cells[index].strip()


def normalize_heading(title: str) -> str:
    normalized = title.strip()
    for dash in ("\u2014", "\u2013", "-"):
        normalized = normalized.replace(dash, "-")
    return re.sub(r"\s+", " ", normalized).lower()


def normalize_column(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")


class MarkdownDocument:
    def __init__(self, path: Path, text: str, issues: list[ValidationIssue]) -> None:
        self.path = path
        self.lines = [
            Line(number=number, text=text)
            for number, text in enumerate(text.splitlines(), start=1)
        ]
        self.issues = issues
        self._sections = self._collect_sections()

    def _collect_sections(self) -> list[Section]:
        headings: list[tuple[int, int, str]] = []
        for index, line in enumerate(self.lines):
            match = _HEADING.match(line.text)
            if match is None:
                continue
            headings.append((index, len(match.group(1)), match.group(2).strip()))

        sections: list[Section] = []
        seen: dict[str, int] = {}
        for position, (index, level, title) in enumerate(headings):
            end = len(self.lines)
            for later_index, later_level, _ in headings[position + 1 :]:
                if later_level <= level:
                    end = later_index
                    break
            key = normalize_heading(title)
            if key in seen:
                self.issues.append(
                    ValidationIssue(
                        code="markdown.duplicate_heading",
                        message=f'heading "{title}" appears more than once',
                        path=self.path,
                        line=self.lines[index].number,
                        hint="keep one heading per section",
                    )
                )
            else:
                seen[key] = index
            body = self.lines[index + 1 : end]
            sections.append(
                Section(
                    title=title,
                    level=level,
                    line=self.lines[index].number,
                    body=body,
                )
            )
        return sections

    def section(self, title: str) -> Section | None:
        key = normalize_heading(title)
        for section in self._sections:
            if normalize_heading(section.title) == key:
                return section
        return None

    @property
    def all_sections(self) -> list[Section]:
        return list(self._sections)

    def section_any(self, titles: list[str]) -> Section | None:
        for title in titles:
            found = self.section(title)
            if found is not None:
                return found
        return None

    def require_section(
        self, title: str, *, hint: str | None = None
    ) -> Section | None:
        section = self.section(title)
        if section is None:
            self.issues.append(
                ValidationIssue(
                    code="markdown.missing_section",
                    message=f'missing required section "## {title}"',
                    path=self.path,
                    hint=hint or "use the class template as the starting point",
                )
            )
        return section


def non_empty_lines(section: Section) -> list[Line]:
    return [line for line in section.body if line.text.strip()]


def join_body(section: Section) -> str:
    return "\n".join(line.text for line in section.body).strip()


def parse_table(
    document: MarkdownDocument,
    body: list[Line],
    *,
    table_name: str,
    required: set[str],
    optional: set[str],
    aliases: dict[str, str] | None = None,
    after_label: str | None = None,
) -> Table | None:
    """Parse one table, reporting missing/unknown columns and bad rows."""

    aliases = aliases or {}
    lines = list(body)
    start = 0
    if after_label is not None:
        start = -1
        for index, line in enumerate(lines):
            if line.text.strip() == after_label:
                start = index + 1
                break
        if start < 0:
            document.issues.append(
                ValidationIssue(
                    code="markdown.missing_label",
                    message=f'expected the label "{after_label}" before the {table_name} table',
                    path=document.path,
                    hint=f'add a line containing exactly "{after_label}"',
                )
            )
            return None
        while start < len(lines) and not lines[start].text.strip():
            start += 1
    else:
        while start < len(lines) and not lines[start].text.strip():
            start += 1

    if start >= len(lines):
        document.issues.append(
            ValidationIssue(
                code="markdown.missing_table",
                message=f"{table_name} table is missing",
                path=document.path,
                hint="add a Markdown table with a header row and separator row",
            )
        )
        return None

    header_line = lines[start]
    if not _TABLE_ROW.match(header_line.text):
        document.issues.append(
            ValidationIssue(
                code="markdown.expected_table",
                message=(
                    f"expected a Markdown table for {table_name}, found "
                    f'"{header_line.text.strip()}"'
                ),
                path=document.path,
                line=header_line.number,
                hint="the first line must be a table header such as | id | label |",
            )
        )
        return None

    raw_header = _split_row(header_line.text)
    canonical: list[str] = []
    columns: dict[str, int] = {}
    for index, cell in enumerate(raw_header):
        key = normalize_column(cell)
        key = aliases.get(key, key)
        if not key:
            document.issues.append(
                ValidationIssue(
                    code="markdown.empty_column",
                    message=f"{table_name} table has an empty column name",
                    path=document.path,
                    line=header_line.number,
                )
            )
            continue
        if key in columns:
            document.issues.append(
                ValidationIssue(
                    code="markdown.duplicate_column",
                    message=f'{table_name} table declares column "{key}" more than once',
                    path=document.path,
                    line=header_line.number,
                )
            )
            continue
        columns[key] = index
        canonical.append(key)

    allowed = required | optional
    for key in canonical:
        if key not in allowed:
            document.issues.append(
                ValidationIssue(
                    code="markdown.unknown_column",
                    message=f'{table_name} table has unknown column "{key}"',
                    path=document.path,
                    line=header_line.number,
                    hint=f"allowed columns: {', '.join(sorted(allowed))}",
                )
            )
    for key in sorted(required):
        if key not in columns:
            document.issues.append(
                ValidationIssue(
                    code="markdown.missing_column",
                    message=f'{table_name} table is missing required column "{key}"',
                    path=document.path,
                    line=header_line.number,
                    hint=f"allowed columns: {', '.join(sorted(allowed))}",
                )
            )

    separator_index = start + 1
    while separator_index < len(lines) and not lines[separator_index].text.strip():
        separator_index += 1
    if separator_index >= len(lines) or not _is_separator(lines[separator_index].text):
        document.issues.append(
            ValidationIssue(
                code="markdown.missing_separator",
                message=f"{table_name} table is missing its separator row",
                path=document.path,
                line=header_line.number,
                hint="add a row such as | --- | --- | directly under the header",
            )
        )
        return None

    rows: list[TableRow] = []
    index = separator_index + 1
    while index < len(lines):
        line = lines[index]
        if not line.text.strip():
            index += 1
            continue
        if not _TABLE_ROW.match(line.text):
            break
        cells = _split_row(line.text)
        if len(cells) != len(raw_header):
            document.issues.append(
                ValidationIssue(
                    code="markdown.row_width",
                    message=(
                        f"{table_name} row has {len(cells)} cells but the header has "
                        f"{len(raw_header)}"
                    ),
                    path=document.path,
                    line=line.number,
                    hint="use one cell per column, including empty cells",
                )
            )
        else:
            rows.append(TableRow(line=line.number, cells=cells))
        index += 1

    return Table(header=canonical, header_line=header_line.number, rows=rows, columns=columns)


def _split_row(text: str) -> list[str]:
    stripped = text.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _is_separator(text: str) -> bool:
    cells = _split_row(text)
    return bool(cells) and all(_SEPARATOR_CELL.fullmatch(cell.strip()) for cell in cells)


def is_blank_marker(value: str) -> bool:
    return value.strip() in {"", "-", "\u2014", "\u2013"}
