"""Split 缥缈录 book files into paragraph-level chunks with metadata."""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from biography_agent.tools.ner import EntityExtractor

_CHAPTER_RE = re.compile(r"<\|chapter\|>(.+?)<\|chapter\|>")
_HISTORY_TAG_RE = re.compile(r"^【历史】\s*$")
_QUOTE_RE = re.compile(r'[“”]([\s\S]+?)[“”„]')


def chunk_book(
    path: Path,
    vol_name: str,
    extractor: "EntityExtractor",
    min_len: int = 40,
    max_len: int = 800,
) -> list[dict]:
    """Return paragraph chunks with metadata for one book volume.

    Each chunk: {id, vol, text, person_ids, char_start, char_end,
                 is_history_style, section_hint}
    """
    text = path.read_text(encoding="utf-8")
    chunks: list[dict] = []
    current_chapter = ""
    in_history_block = False
    history_accumulator: list[str] = []
    char_offset = 0
    chunk_idx = 0

    lines = text.split("\n")

    def _flush_history(paras: list[str], offset: int) -> None:
        nonlocal chunk_idx
        block = "\n".join(paras).strip()
        if len(block) < min_len:
            return
        person_ids = extractor.extract_names(block)
        chunks.append({
            "id": f"{vol_name}_h_{chunk_idx}",
            "vol": vol_name,
            "text": block,
            "person_ids": person_ids,
            "char_start": offset,
            "char_end": offset + len(block),
            "is_history_style": True,
            "section_hint": current_chapter,
        })
        chunk_idx += 1

    para_lines: list[str] = []
    para_start = 0

    def _flush_para() -> None:
        nonlocal chunk_idx, para_start
        para = "\n".join(para_lines).strip()
        if len(para) < min_len:
            para_lines.clear()
            return
        # Sliding window if para is too long
        segments = _split_long(para, max_len)
        for seg in segments:
            person_ids = extractor.extract_names(seg)
            chunks.append({
                "id": f"{vol_name}_p_{chunk_idx}",
                "vol": vol_name,
                "text": seg,
                "person_ids": person_ids,
                "char_start": para_start,
                "char_end": para_start + len(seg),
                "is_history_style": False,
                "section_hint": current_chapter,
            })
            chunk_idx += 1
        para_lines.clear()

    for line in lines:
        chapter_match = _CHAPTER_RE.match(line)
        if chapter_match:
            _flush_para()
            if in_history_block:
                _flush_history(history_accumulator, char_offset)
                history_accumulator.clear()
                in_history_block = False
            current_chapter = chapter_match.group(1)
            char_offset += len(line) + 1
            continue

        if _HISTORY_TAG_RE.match(line):
            _flush_para()
            in_history_block = True
            history_accumulator.clear()
            char_offset += len(line) + 1
            continue

        if in_history_block:
            if line.strip() == "" and history_accumulator:
                # Empty line after content ends the history block
                _flush_history(history_accumulator, char_offset)
                history_accumulator.clear()
                in_history_block = False
            else:
                history_accumulator.append(line)
        else:
            if line.strip() == "":
                _flush_para()
                para_start = char_offset + len(line) + 1
            else:
                if not para_lines:
                    para_start = char_offset
                para_lines.append(line)

        char_offset += len(line) + 1

    _flush_para()
    if in_history_block and history_accumulator:
        _flush_history(history_accumulator, char_offset)

    return chunks


def extract_history_passages(chunks: list[dict]) -> list[dict]:
    """Return only the A+ history-style chunks from a chunk list."""
    return [c for c in chunks if c["is_history_style"]]


def _split_long(text: str, max_len: int) -> list[str]:
    if len(text) <= max_len:
        return [text]
    # Split on sentence boundaries (。！？…)
    parts: list[str] = []
    current = ""
    for char in text:
        current += char
        if char in "。！？…" and len(current) >= max_len // 2:
            parts.append(current.strip())
            current = ""
    if current.strip():
        parts.append(current.strip())
    return parts if parts else [text[:max_len]]
