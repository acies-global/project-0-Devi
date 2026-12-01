from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, NamedTuple

__all__ = ["chunk_markdown", "chunk_plain_text", "chunk_heading_sentence"]

PATH_SEPARATOR: Final = " > "

_BOM: Final = "﻿"
_FRONT_MATTER_RE: Final = re.compile(r"\A---[ \t]*\n.*?\n---[ \t]*(?:\n|\Z)", re.DOTALL)
_HEADING_RE: Final = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
_FENCE_RE: Final = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_LIST_RE: Final = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_TABLE_SEPARATOR_RE: Final = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
_SENTENCE_RE: Final = re.compile(r"(?<=[.!?।])\s+(?=[^a-z\s])")
_ABBREVIATIONS: Final = (
    "e.g.",
    "i.e.",
    "vs.",
    "dr.",
    "mr.",
    "mrs.",
    "ms.",
    "fig.",
    "no.",
    "approx.",
    "etc.",
)


class _Piece(NamedTuple):
    """Smallest unit the packer works with (a paragraph, sentence, list item, code/table part)."""

    text: str
    joiner: str  # separator inserted before this piece when it is not first in a chunk
    overlappable: bool  # may be repeated at the start of the next chunk


@dataclass
class _Section:
    """A heading and the text that belongs directly under it."""

    path: list[str]  # heading titles from the top level down to this section
    body: str
    level: int = 0
    title: str = ""
    inline: bool = False  # True after a merge: heading lines are already inside `body`

    def render(self) -> str:
        if self.inline or not self.title:
            return self.body
        return f"{'#' * self.level} {self.title}\n\n{self.body}"

    @property
    def parent(self) -> list[str]:
        return self.path if self.inline else self.path[:-1]


def chunk_markdown(
    text: str,
    size: int,
    overlap: int = 0,
    *,
    min_size: int | None = None,
    title: str | None = None,
) -> list[str]:
    """
    Chunk one cleaned Markdown document by its heading structure.

    Args:
        text:     cleaned Markdown text.
        size:     maximum words per chunk, heading path included.
        overlap:  words repeated between chunks of the same split section (0 = none).
        min_size: sections smaller than this are merged with a neighbour
                  (default: size // 5).
        title:    optional document title added at the front of every heading path.

    Returns:
        The chunk texts, in document order. Each is "<heading path>\\n\\n<content>".
    """
    _validate(size, overlap)
    min_size = size // 5 if min_size is None else max(0, min(min_size, size))

    text = _normalise(text)
    if not text:
        return []

    sections = _split_sections(text)
    sections = _merge_small_sections(sections, min_size, size)
    return _chunk_sections(sections, size, overlap, title)


def chunk_plain_text(
    text: str, size: int, overlap: int = 0, *, title: str | None = None
) -> list[str]:
    """Chunk plain text (no headings): whole paragraphs, then sentences, then words."""
    _validate(size, overlap)

    text = _normalise(text, strip_front_matter=False)
    if not text:
        return []
    return _chunk_sections([_Section([], text)], size, overlap, title)


def chunk_heading_sentence(
    text: str, size: int, overlap: int, file_type: str | None = None
) -> list[str]:
    """Pipeline adapter: Markdown by default, plain text when file_type is 'txt'."""
    if (file_type or "").lower().lstrip(".") == "txt":
        return chunk_plain_text(text, size, overlap)
    return chunk_markdown(text, size, overlap)


def _validate(size: int, overlap: int) -> None:
    if size <= 0:
        raise ValueError("Chunk size must be greater than zero.")
    if overlap < 0:
        raise ValueError("Overlap cannot be negative.")
    if overlap >= size:
        raise ValueError("Overlap must be smaller than chunk size.")


def _normalise(text: str, *, strip_front_matter: bool = True) -> str:
    text = text.lstrip(_BOM).replace("\r\n", "\n").replace("\r", "\n").strip()
    if strip_front_matter:
        text = _FRONT_MATTER_RE.sub("", text, count=1).strip()
    return text


def _words(text: str) -> int:
    return len(text.split())


def _closes_fence(line: str, fence: tuple[str, int]) -> bool:
    match = _FENCE_RE.match(line)
    if not match:
        return False
    marker = match.group(1)
    rest = line.strip()[len(marker) :]
    return marker[0] == fence[0] and len(marker) >= fence[1] and not rest.strip(marker[0])


def _split_sections(text: str) -> list[_Section]:
    """
    Split into sections at headings.

    - Headings inside fenced code blocks are ignored.
    - A heading without body text is dropped; its title already lives in the path of its children.
    """
    sections: list[_Section] = []
    stack: list[tuple[int, str]] = []
    current = _Section([], "")
    lines: list[str] = []
    fence: tuple[str, int] | None = None

    def flush() -> None:
        current.body = "\n".join(lines).strip()
        if current.body:
            sections.append(current)

    for line in text.split("\n"):
        if fence is not None:
            lines.append(line)
            if _closes_fence(line, fence):
                fence = None
            continue

        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            fence = (marker[0], len(marker))
            lines.append(line)
            continue

        heading = _HEADING_RE.match(line)
        if heading and heading.group(2).strip():
            flush()
            level, heading_title = len(heading.group(1)), heading.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, heading_title))
            current = _Section([t for _, t in stack], "", level, heading_title)
            lines = []
        else:
            lines.append(line)

    flush()
    return sections


def _related(first: _Section, second: _Section) -> bool:
    """True when `second` is a sibling of `first` or its direct child (same topic area)."""
    return second.parent in (first.parent, first.path)


def _merge(first: _Section, second: _Section) -> _Section:
    return _Section(first.parent, f"{first.render()}\n\n{second.render()}", inline=True)


def _fits(first: _Section, second: _Section, size: int) -> bool:
    prefix = PATH_SEPARATOR.join(first.parent)
    budget = max(size - _words(prefix), size // 2, 1)
    return _words(first.render()) + _words(second.render()) <= budget


def _merge_small_sections(sections: list[_Section], min_size: int, size: int) -> list[_Section]:
    """
    Merge tiny sections so we do not create fragments:
      forward pass  - a tiny section is merged into the NEXT related section;
      backward pass - a tiny section left over is merged into the PREVIOUS related section.
    A merge happens only when the result still fits within `size`.
    """
    if min_size <= 0 or len(sections) < 2:
        return sections

    forward: list[_Section] = []
    current: _Section | None = None
    for nxt in sections:
        if current is None:
            current = nxt
        elif (
            _words(current.body) < min_size and _related(current, nxt) and _fits(current, nxt, size)
        ):
            current = _merge(current, nxt)
        else:
            forward.append(current)
            current = nxt
    if current is not None:
        forward.append(current)

    backward: list[_Section] = []
    for section in forward:
        previous = backward[-1] if backward else None
        if (
            previous is not None
            and _words(section.body) < min_size
            and _related(previous, section)
            and _fits(previous, section, size)
        ):
            backward[-1] = _merge(previous, section)
        else:
            backward.append(section)
    return backward


def _chunk_sections(
    sections: list[_Section], size: int, overlap: int, title: str | None
) -> list[str]:
    chunks: list[str] = []

    for section in sections:
        path = list(section.path)
        if title and (not path or path[0] != title):
            path.insert(0, title)

        prefix = PATH_SEPARATOR.join(path)
        budget = max(size - _words(prefix), size // 2, 1)

        pieces = [
            piece
            for kind, block in _split_blocks(section.body)
            for piece in _to_pieces(kind, block, budget)
        ]
        for content in _pack(pieces, budget, overlap):
            chunks.append(f"{prefix}\n\n{content}" if prefix else content)

    return chunks


def _split_blocks(body: str) -> list[tuple[str, str]]:
    """Split a section body into ('text' | 'code' | 'table', text) blocks."""
    blocks: list[tuple[str, str]] = []
    buffer: list[str] = []
    fence: tuple[str, int] | None = None

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if text:
            is_table = all(
    line.lstrip().startswith("|") for line in buffer if line.strip()
)
            blocks.append(("table" if is_table else "text", text))
        buffer.clear()

    for line in body.split("\n"):
        if fence is not None:
            buffer.append(line)
            if _closes_fence(line, fence):
                blocks.append(("code", "\n".join(buffer)))
                buffer.clear()
                fence = None
            continue

        fence_match = _FENCE_RE.match(line)
        if fence_match:
            flush()
            marker = fence_match.group(1)
            fence = (marker[0], len(marker))
            buffer.append(line)
        elif not line.strip():
            flush()
        else:
            buffer.append(line)

    if fence is not None:  # unterminated code fence
        blocks.append(("code", "\n".join(buffer)))
    else:
        flush()
    return blocks


def _to_pieces(kind: str, text: str, budget: int) -> list[_Piece]:
    """A block that fits stays whole; an oversized block is split at the safest boundary."""
    if _words(text) <= budget:
        return [_Piece(text, "\n\n", kind == "text")]

    lines = text.split("\n")

    if kind == "code":  # split by lines, repeat the fences
        marker = _FENCE_RE.match(lines[0]).group(1)  # type: ignore[union-attr]
        closed = len(lines) > 1 and _closes_fence(lines[-1], (marker[0], len(marker)))
        tail = [lines[-1]] if closed else [marker]
        return _split_lines([lines[0]], lines[1:-1] if closed else lines[1:], tail, budget)

    if kind == "table":  # split by rows, repeat the header
        has_separator = len(lines) > 2 and bool(_TABLE_SEPARATOR_RE.match(lines[1]))
        header = lines[:2] if has_separator else lines[:1]
        return _split_lines(header, lines[len(header) :], [], budget)

    if len(lines) > 1 and sum(bool(_LIST_RE.match(line)) for line in lines) >= len(lines) / 2:
        units, joiner = _list_items(lines), "\n"
    else:
        units, joiner = _sentences(" ".join(text.split())), " "

    pieces = [_Piece(part, joiner, True) for unit in units for part in _hard_split(unit, budget)]
    pieces[0] = pieces[0]._replace(joiner="\n\n")
    return pieces


def _split_lines(head: list[str], rows: list[str], tail: list[str], budget: int) -> list[_Piece]:
    """Group rows into parts that fit the budget; every part repeats the head and tail lines."""
    base = sum(_words(line) for line in head + tail)
    groups: list[list[str]] = []
    current: list[str] = []
    used = base

    for row in rows:
        cost = _words(row)
        if current and used + cost > budget:
            groups.append(current)
            current, used = [], base
        current.append(row)
        used += cost
    if current:
        groups.append(current)

    return [_Piece("\n".join([*head, *group, *tail]), "\n\n", False) for group in groups]


def _list_items(lines: list[str]) -> list[str]:
    items: list[str] = []
    for line in lines:
        if _LIST_RE.match(line) or not items:
            items.append(line)
        else:
            items[-1] += "\n" + line  # continuation line of the previous item
    return items


def _sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for part in _SENTENCE_RE.split(text.strip()):
        part = part.strip()
        if not part:
            continue
        if sentences and sentences[-1].lower().endswith(_ABBREVIATIONS):
            sentences[-1] += " " + part  # false split after "e.g." / "Dr." / ...
        else:
            sentences.append(part)
    return sentences


def _hard_split(text: str, budget: int) -> list[str]:
    """Last resort: a single sentence larger than the budget is cut by words."""
    words = text.split()
    return [" ".join(words[i : i + budget]) for i in range(0, len(words), budget)]


def _pack(pieces: list[_Piece], budget: int, overlap: int) -> list[str]:
    """Greedily fill chunks up to the budget; repeat whole trailing text pieces as overlap."""
    sizes = [_words(piece.text) for piece in pieces]
    chunks: list[str] = []
    start = 0

    while start < len(pieces):
        end, total = start, 0
        while end < len(pieces) and (end == start or total + sizes[end] <= budget):
            total += sizes[end]
            end += 1

        chunk = pieces[start].text
        for piece in pieces[start + 1 : end]:
            chunk += piece.joiner + piece.text
        chunks.append(chunk)

        if end == len(pieces):
            break

        next_start, carried = end, 0
        for index in range(end - 1, start, -1):
            if not pieces[index].overlappable or carried + sizes[index] > overlap:
                break
            carried += sizes[index]
            next_start = index
        start = next_start

    return chunks
