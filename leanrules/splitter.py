"""Split a Markdown instruction file (CLAUDE.md / AGENTS.md) into single rules.

One rule = one instruction or one fact:
  * every bullet / numbered item is one rule,
  * every sentence of a normal paragraph is one rule,
  * every fenced code block is one rule,
  * headings are NOT rules; they give each rule its section and are re-emitted when rendering.

The parsed document keeps its block structure, so `render()` can rebuild the file from any
subset of rules (that is how the trimmed and ablation files are produced).
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_FENCE = re.compile(r"^\s*(```|~~~)")
# Split after . ! ? when followed by whitespace and an upper-case letter, quote, backtick or bracket.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'`(\[])")


@dataclass
class Rule:
    id: str
    text: str
    section: str
    kind: str        # bullet | sentence | code
    block: int       # index of the block it belongs to

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Block:
    kind: str                      # heading | bullet | paragraph | code
    text: str = ""                 # heading text, bullet marker, or code fence text
    level: int = 0                 # heading level
    rule_ids: list[str] = field(default_factory=list)
    list_id: int = -1              # bullets of one list share an id (rendered without blank lines)


@dataclass
class ParsedDoc:
    blocks: list[Block]
    rules: list[Rule]

    def rule(self, rule_id: str) -> Rule:
        return next(r for r in self.rules if r.id == rule_id)


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE_END.split(text.strip())]
    return [p for p in parts if p]


def parse(markdown: str) -> ParsedDoc:
    lines = markdown.replace("\r\n", "\n").split("\n")
    blocks: list[Block] = []
    rules: list[Rule] = []
    section = ""
    i = 0
    prev_was_bullet = False
    list_counter = [0]

    def bi_counter() -> int:
        list_counter[0] += 1
        return list_counter[0]

    def add_rule(text: str, kind: str) -> str:
        rid = f"R{len(rules) + 1:03d}"
        rules.append(Rule(rid, text, section, kind, len(blocks)))
        return rid

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            prev_was_bullet = False
            i += 1
            continue
        if _FENCE.match(line):
            fence_lines = [line]
            i += 1
            while i < len(lines) and not _FENCE.match(lines[i]):
                fence_lines.append(lines[i])
                i += 1
            if i < len(lines):
                fence_lines.append(lines[i])
                i += 1
            code = "\n".join(fence_lines)
            rid = add_rule(code, "code")
            blocks.append(Block("code", rule_ids=[rid]))
            prev_was_bullet = False
            continue
        m = _HEADING.match(line)
        if m:
            section = m.group(2).strip()
            blocks.append(Block("heading", text=m.group(2).strip(), level=len(m.group(1))))
            prev_was_bullet = False
            i += 1
            continue
        m = _BULLET.match(line)
        if m:
            indent, marker, text = m.groups()
            parts = [text.strip()]
            i += 1
            # continuation lines: non-empty, not a new bullet/heading/fence
            while (i < len(lines) and lines[i].strip() and not _BULLET.match(lines[i])
                   and not _HEADING.match(lines[i]) and not _FENCE.match(lines[i])):
                parts.append(lines[i].strip())
                i += 1
            rid = add_rule(" ".join(parts), "bullet")
            list_id = blocks[-1].list_id if prev_was_bullet else bi_counter()
            blocks.append(Block("bullet", text=f"{indent}{marker}", rule_ids=[rid], list_id=list_id))
            prev_was_bullet = True
            continue
        # paragraph
        parts = []
        while (i < len(lines) and lines[i].strip() and not _BULLET.match(lines[i])
               and not _HEADING.match(lines[i]) and not _FENCE.match(lines[i])):
            parts.append(lines[i].strip())
            i += 1
        block = Block("paragraph")
        for sentence in split_sentences(" ".join(parts)):
            block.rule_ids.append(add_rule(sentence, "sentence"))
        blocks.append(block)
        prev_was_bullet = False
    return ParsedDoc(blocks, rules)


def render(doc: ParsedDoc, keep: set[str], keep_title: bool = True) -> str:
    """Rebuild the Markdown file keeping only the rules whose id is in `keep`.

    A heading is kept when at least one rule under it (up to the next heading of the same or a
    higher level) is kept. The very first level-1 heading (the file title) is kept if keep_title.
    """
    keep_heading = [False] * len(doc.blocks)
    for bi, block in enumerate(doc.blocks):
        if block.kind != "heading":
            continue
        if keep_title and bi == 0 and block.level == 1:
            keep_heading[bi] = True
            continue
        for later in doc.blocks[bi + 1:]:
            if later.kind == "heading" and later.level <= block.level:
                break
            if any(r in keep for r in later.rule_ids):
                keep_heading[bi] = True
                break

    out: list[str] = []
    last_list = None
    for bi, block in enumerate(doc.blocks):
        if block.kind == "heading":
            if not keep_heading[bi]:
                continue
            piece = f"{'#' * block.level} {block.text}"
        else:
            kept = [doc.rule(r).text for r in block.rule_ids if r in keep]
            if not kept:
                continue
            if block.kind == "bullet":
                piece = f"{block.text} {kept[0]}"
            elif block.kind == "paragraph":
                piece = " ".join(kept)
            else:
                piece = kept[0]
        if out:
            tight = block.kind == "bullet" and block.list_id == last_list
            out.append("\n" if tight else "\n\n")
        out.append(piece)
        last_list = block.list_id if block.kind == "bullet" else None
    return "".join(out).strip() + "\n" if out else ""
