"""Split markdown into the prose a machine translator may change.

A small local model cannot keep markdown intact. Given several paragraphs at
once it drops the blank lines and headings, merges list items, rewrites table
pipes and link brackets, and can loop on a list marker for hundreds of tokens.
So the translator never sees markdown structure: each string becomes a
layout of fixed scaffolding (newlines, heading and list markers, table pipes,
code blocks, display math, links) and prose pieces of at most one line. Only
the pieces are translated, then the layout puts the string back together.

`acceptable` rejects a translated piece that damaged what it was given; the
caller then keeps that piece in English, so one bad sentence never breaks a
page or stops a locale.
"""

from __future__ import annotations

import re

LayoutItem = str | tuple[str, tuple[str, ...]]
"""Text kept as it is, or a prose piece with the links held out of it."""

FENCE_LINE = re.compile(r"^\s*(?:```|~~~)")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
BLOCK_PREFIX = re.compile(
    r"^\s*(?:>\s?)*(?:#{1,6}\s+|[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)?"
)
MARKDOWN_LINK = re.compile(r"!?\[[^\]\n]*\]\([^)\n]*\)")
LINK_SLOT = "{mdlink%d}"
LINK_SLOT_PATTERN = re.compile(r"\{mdlink\d+\}")
LETTER = re.compile(r"[^\W\d_]")
CODE_OR_MATH = re.compile(r"`[^`]*`|\$\$.*?\$\$|\$(?:\\.|[^$\\])*\$")
# Five or more copies in a row of the same short run of characters.
REPEATED_RUN = re.compile(r"(.{1,24}?)\1{4,}", re.DOTALL)
MARKERS = ("**", "*", "`", "$$", "$", "|", "](")
EMPHASIS = re.compile(r"(\*\*|\*)")


def _split_table_row(line: str) -> list[str]:
    """The row's cells and pipes, ignoring a pipe inside math or code."""
    parts: list[str] = []
    start = 0
    in_math = in_code = False
    index = 0
    while index < len(line):
        character = line[index]
        if character == "\\":
            index += 2
            continue
        if character == "`" and not in_math:
            in_code = not in_code
        elif character == "$" and not in_code:
            in_math = not in_math
        elif character == "|" and not in_math and not in_code:
            parts.append(line[start:index])
            parts.append("|")
            start = index + 1
        index += 1
    parts.append(line[start:])
    return parts


def _add_prose(layout: list[LayoutItem], text: str) -> None:
    core = text.strip()
    if not core or not LETTER.search(core):
        layout.append(text)
        return
    links: list[str] = []

    def hold(match: re.Match[str]) -> str:
        links.append(match.group(0))
        return LINK_SLOT % (len(links) - 1)

    body = MARKDOWN_LINK.sub(hold, core)
    # A formula or code alone has nothing to translate, and the model, given
    # nothing, makes something up.
    if not LETTER.search(LINK_SLOT_PATTERN.sub("", CODE_OR_MATH.sub("", body))):
        layout.append(text)
        return
    leading = text[: len(text) - len(text.lstrip())]
    trailing = text[len(text.rstrip()) :]
    if leading:
        layout.append(leading)
    layout.append((body, tuple(links)))
    if trailing:
        layout.append(trailing)


def markdown_layout(value: str) -> list[LayoutItem]:
    layout: list[LayoutItem] = []
    in_fence = False
    in_math = False
    for number, line in enumerate(value.split("\n")):
        if number:
            layout.append("\n")
        stripped = line.strip()
        if in_fence or FENCE_LINE.match(line):
            if FENCE_LINE.match(line):
                in_fence = not in_fence
            layout.append(line)
            continue
        if in_math or line.count("$$") % 2 or stripped in ("\\[", "\\]"):
            if line.count("$$") % 2:
                in_math = not in_math
            elif stripped == "\\[":
                in_math = True
            elif stripped == "\\]":
                in_math = False
            layout.append(line)
            continue
        if stripped.startswith("$$") and stripped.endswith("$$"):
            layout.append(line)
            continue
        if TABLE_RULE.match(line):
            layout.append(line)
            continue
        if stripped.startswith("|"):
            for part in _split_table_row(line):
                if part == "|":
                    layout.append(part)
                else:
                    _add_prose(layout, part)
            continue
        prefix = BLOCK_PREFIX.match(line)
        marker = prefix.group(0) if prefix else ""
        if marker:
            layout.append(marker)
        _add_prose(layout, line[len(marker) :])
    return layout


def pieces(layout: list[LayoutItem]) -> list[str]:
    return [item[0] for item in layout if not isinstance(item, str)]


def restore_links(text: str, links: tuple[str, ...]) -> str:
    for index, link in enumerate(links):
        text = text.replace(LINK_SLOT % index, link)
    return text


def assemble(layout: list[LayoutItem], translated: dict[str, str]) -> str:
    """The string with each piece's translation, or its English if missing."""
    result: list[str] = []
    for item in layout:
        if isinstance(item, str):
            result.append(item)
            continue
        body, links = item
        result.append(restore_links(translated.get(body, body), links))
    return "".join(result)


def has_emphasis(piece: str) -> bool:
    return "*" in CODE_OR_MATH.sub("", piece)


def without_emphasis(piece: str) -> str:
    """The piece without its `*` and `**` markers, for a second attempt."""
    held: list[str] = []

    def hold(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return f"\0{len(held) - 1}\0"

    plain = CODE_OR_MATH.sub(hold, piece).replace("*", "")
    return re.sub(r"\0(\d+)\0", lambda match: held[int(match.group(1))], plain)


def tidy_emphasis(text: str, spaced: bool) -> str:
    """Make each `**`/`*` pair render as emphasis again.

    The model often writes `** word**` or glues a marker to the next word, and
    markdown then shows the asterisks. Inside a pair the spaces go; outside it,
    in a language that separates words with spaces, a space comes back.
    """
    held: list[str] = []

    def hold(match: re.Match[str]) -> str:
        held.append(match.group(0))
        return f"\0{len(held) - 1}\0"

    parts = EMPHASIS.split(CODE_OR_MATH.sub(hold, text))
    opened: dict[str, int] = {}
    for index in range(1, len(parts), 2):
        marker = parts[index]
        start = opened.pop(marker, None)
        if start is None:
            opened[marker] = index
            continue
        parts[start + 1] = parts[start + 1].lstrip()
        parts[index - 1] = parts[index - 1].rstrip()
        if spaced:
            if start >= 1 and parts[start - 1][-1:].isalnum():
                parts[start - 1] += " "
            if index + 1 < len(parts) and parts[index + 1][:1].isalnum():
                parts[index + 1] = " " + parts[index + 1]
    return re.sub(r"\0(\d+)\0", lambda match: held[int(match.group(1))], "".join(parts))


def tidy_spacing(text: str, spaced: bool) -> str:
    """Drop the space a sentence join leaves after a full-width stop."""
    if spaced:
        return text
    return re.sub(r"([。！？、；：])[ \t]+(?=[^\x00-\x7f])", r"\1", text)


TRAILING_STOPS = re.compile(r"(?:\s*[.。…]){3,}\s*$")


def trim_trailing_stops(source: str, translated: str) -> str:
    """Drop a run of stops the model appended (`… . . . . .`) after the text.

    One stop stays when the English piece ends with one.
    """
    if TRAILING_STOPS.search(source):
        return translated
    match = TRAILING_STOPS.search(translated)
    if not match:
        return translated
    kept = translated[: match.start()].rstrip()
    if source.rstrip().endswith((".", "。")) and not kept.endswith((".", "。", "!", "?", "！", "？")):
        kept += "。" if "。" in match.group(0) else "."
    return kept


LIST_START = re.compile(r"[-+*]\s")
BLOCK_START = re.compile(r"(?:#{1,6}|>)\s+")
PERIOD_RUN = re.compile(r"(?:[ \t]*\.){3,}")
# The Chinese model sometimes appends its language's name, "(Chinese
# (Simplified))".
LANGUAGE_TAG = re.compile(r"\s*[(（]中文\s*[(（]简体[)）]\s*[)）]")


def clean_translation(source: str, translated: str) -> str:
    """Remove noise a model adds around otherwise usable text."""
    translated = trim_trailing_stops(source, translated)
    if not PERIOD_RUN.search(source):
        translated = PERIOD_RUN.sub(".", translated)
    if not LANGUAGE_TAG.search(source):
        translated = LANGUAGE_TAG.sub("", translated)
    # A heading or quote marker the English line lacks (`# Mean pooling #`).
    if BLOCK_START.match(translated) and not BLOCK_START.match(source):
        translated = re.sub(r"\s*#+\s*$", "", BLOCK_START.sub("", translated, count=1))
    # `+USD 900` written back as `+ USD 900` would render as a list item.
    if LIST_START.match(translated) and not LIST_START.match(source):
        translated = translated[0] + translated[1:].lstrip()
    return translated


def acceptable(source: str, translated: str) -> bool:
    """Whether a translated piece kept its markup and did not loop."""
    if not translated.strip() or "ZXQ" in translated or "\n" in translated:
        return False
    if sorted(LINK_SLOT_PATTERN.findall(translated)) != sorted(
        LINK_SLOT_PATTERN.findall(source)
    ):
        return False
    for marker in MARKERS:
        if translated.count(marker) != source.count(marker):
            return False
    if REPEATED_RUN.search(translated) and not REPEATED_RUN.search(source):
        return False
    return len(translated) <= 4 * len(source) + 40
