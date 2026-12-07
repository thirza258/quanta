#!/usr/bin/env python3
"""Derive the desktop's design tokens from the web's tokens.css.

The web and the desktop are one product, so they must not be allowed to drift
apart one hand-copied hex value at a time. ``frontend/src/styles/tokens.css``
owns the palette; this script translates it into a C++ header the Qt code
includes. The header is committed so that building the desktop never depends on
Python being present, and ``--check`` re-runs the translation in the test suite
so that an edit to either side without the other fails before review.

Standard library only, on purpose: the desktop build already carries Qt and
CMake, and a token generator is not worth a third dependency.

    generate_design_tokens.py            # rewrite the header
    generate_design_tokens.py --check    # fail if the header is out of date
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOKENS = REPO_ROOT / "frontend" / "src" / "styles" / "tokens.css"
DEFAULT_OUTPUT = REPO_ROOT / "desktop" / "src" / "ui" / "DesignTokens.h"

LIGHT_SELECTOR = ":root"
DARK_SELECTOR = ':root[data-theme="dark"]'

# Semantic colours the desktop paints with, in the order they appear in the
# generated struct. A name missing from tokens.css is an error rather than a
# silent gap, because a silently absent colour is exactly the drift this file
# exists to prevent.
COLOR_TOKENS: list[tuple[str, str]] = [
    ("bg", "bg"),
    ("surface", "surface"),
    ("surface-sunken", "surfaceSunken"),
    ("surface-raised", "surfaceRaised"),
    ("sidebar", "sidebar"),
    ("text", "text"),
    ("secondary", "secondary"),
    ("muted", "muted"),
    ("text-on-primary", "textOnPrimary"),
    ("border", "border"),
    ("border-strong", "borderStrong"),
    ("hover", "hover"),
    ("hover-strong", "hoverStrong"),
    ("selected", "selected"),
    ("focus-ring", "focusRing"),
    ("primary", "primary"),
    ("primary-hover", "primaryHover"),
    ("primary-active", "primaryActive"),
    ("primary-soft", "primarySoft"),
    ("primary-soft-border", "primarySoftBorder"),
    ("positive", "positive"),
    ("positive-soft", "positiveSoft"),
    ("positive-soft-border", "positiveSoftBorder"),
    ("negative", "negative"),
    ("negative-soft", "negativeSoft"),
    ("negative-soft-border", "negativeSoftBorder"),
    ("warning", "warning"),
    ("warning-soft", "warningSoft"),
    ("warning-soft-border", "warningSoftBorder"),
    ("info", "info"),
    ("info-soft", "infoSoft"),
    ("info-soft-border", "infoSoftBorder"),
]

# Lengths become device-independent pixels. Qt widgets have no rem, and the web
# never changes the 16px root size, so the conversion is a constant factor.
LENGTH_TOKENS: list[tuple[str, str, str]] = [
    ("text-xs", "kTextXs", "Type scale, in device-independent pixels."),
    ("text-dense", "kTextDense", ""),
    ("text-sm", "kTextSm", ""),
    ("text-base", "kTextBase", ""),
    ("text-lg", "kTextLg", ""),
    ("text-xl", "kTextXl", ""),
    ("text-2xl", "kText2xl", ""),
    ("text-3xl", "kText3xl", ""),
    ("text-display", "kTextDisplay", ""),
    ("space-1", "kSpace1", "Spacing scale, in device-independent pixels."),
    ("space-2", "kSpace2", ""),
    ("space-3", "kSpace3", ""),
    ("space-4", "kSpace4", ""),
    ("space-5", "kSpace5", ""),
    ("space-6", "kSpace6", ""),
    ("space-8", "kSpace8", ""),
    ("space-10", "kSpace10", ""),
    ("space-12", "kSpace12", ""),
    ("radius-sm", "kRadiusSm", "Corner radii. Restrained on purpose; see tokens.css."),
    ("radius", "kRadius", ""),
    ("radius-lg", "kRadiusLg", ""),
    ("radius-pill", "kRadiusPill", ""),
    ("sidebar-width", "kSidebarWidth", "Layout metrics shared with the web shell."),
    ("sidebar-width-collapsed", "kSidebarWidthCollapsed", ""),
    ("header-height", "kHeaderHeight", ""),
]

NUMBER_TOKENS: list[tuple[str, str, str]] = [
    ("weight-regular", "kWeightRegular", "Font weights."),
    ("weight-medium", "kWeightMedium", ""),
    ("weight-numeric", "kWeightNumeric", ""),
    ("weight-semibold", "kWeightSemibold", ""),
    ("weight-title", "kWeightTitle", ""),
]

LEADING_TOKENS: list[tuple[str, str, str]] = [
    ("leading-tight", "kLeadingTight", "Line heights, as a multiple of the font size."),
    ("leading-snug", "kLeadingSnug", ""),
    ("leading-normal", "kLeadingNormal", ""),
    ("leading-relaxed", "kLeadingRelaxed", ""),
]

DURATION_TOKENS: list[tuple[str, str, str]] = [
    ("duration-fast", "kDurationFastMs", "Motion, in milliseconds."),
    ("duration", "kDurationMs", ""),
]

FONT_TOKENS: list[tuple[str, str, str]] = [
    ("font-sans", "kFontSans", "Interface font, most wanted first."),
    ("font-mono", "kFontMono", "Figures and code: prices, quantities, ids, timestamps."),
]

# CSS keywords, not font families. Qt's font matcher cannot resolve them, and
# passing them to setFamilies() would only add names that never match.
CSS_FONT_KEYWORDS = {
    "sans-serif",
    "serif",
    "monospace",
    "cursive",
    "fantasy",
    "system-ui",
    "ui-monospace",
    "ui-sans-serif",
    "ui-serif",
    "-apple-system",
    "blinkmacsystemfont",
}

REM_PX = 16.0

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
VAR_RE = re.compile(r"var\(\s*(--[a-zA-Z0-9-]+)\s*(?:,[^()]*)?\)")


class TokenError(RuntimeError):
    """A token is missing, malformed, or cannot be expressed in Qt."""


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def top_level_blocks(css: str) -> list[tuple[str, str]]:
    """Return (selector, body) for every block at brace depth zero.

    Depth matters: tokens.css carries a second ``:root`` inside a
    ``@media (prefers-reduced-motion)`` rule, and treating it as another light
    theme would zero the motion durations.
    """
    blocks: list[tuple[str, str]] = []
    selector_start = 0
    index = 0
    while index < len(css):
        character = css[index]
        if character == "{":
            selector = css[selector_start:index].strip()
            depth = 1
            body_start = index + 1
            index += 1
            while index < len(css) and depth:
                if css[index] == "{":
                    depth += 1
                elif css[index] == "}":
                    depth -= 1
                index += 1
            blocks.append((selector, css[body_start : index - 1]))
            selector_start = index
            continue
        index += 1
    return blocks


def declarations(body: str) -> dict[str, str]:
    """Custom properties declared directly in a block body."""
    result: dict[str, str] = {}
    depth = 0
    statement = ""
    for character in body:
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            statement = ""
            continue
        elif character == ";" and depth == 0:
            name, _, value = statement.partition(":")
            if name.strip().startswith("--"):
                result[name.strip()] = " ".join(value.split())
            statement = ""
            continue
        statement += character
    return result


def resolve(name: str, table: dict[str, str], seen: tuple[str, ...] = ()) -> str:
    """Expand a declaration's var() references inside one theme."""
    if name in seen:
        raise TokenError(f"{name} refers to itself through {' -> '.join(seen)}")
    if name not in table:
        raise TokenError(f"tokens.css no longer declares {name}")
    value = table[name]
    while True:
        match = VAR_RE.search(value)
        if not match:
            return value.strip()
        replacement = resolve(match.group(1), table, seen + (name,))
        value = value[: match.start()] + replacement + value[match.end() :]


def read_themes(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    css = strip_comments(path.read_text(encoding="utf-8"))
    light: dict[str, str] = {}
    dark_overrides: dict[str, str] = {}
    for selector, body in top_level_blocks(css):
        normalized = " ".join(selector.split())
        if normalized == LIGHT_SELECTOR:
            light.update(declarations(body))
        elif normalized == DARK_SELECTOR:
            dark_overrides.update(declarations(body))
    if not light:
        raise TokenError(f"no top-level {LIGHT_SELECTOR} block in {path}")
    if not dark_overrides:
        raise TokenError(f"no top-level {DARK_SELECTOR} block in {path}")
    # Dark declares only what it changes, so it inherits the rest of light.
    dark = dict(light)
    dark.update(dark_overrides)
    return light, dark


def color(name: str, table: dict[str, str]) -> str:
    value = resolve(f"--{name}", table)
    if not HEX_RE.match(value):
        raise TokenError(f"--{name} is {value!r}, which is not a plain #rrggbb colour")
    if len(value) == 4:
        value = "#" + "".join(character * 2 for character in value[1:])
    return value.lower()


def pixels(name: str, table: dict[str, str]) -> int:
    value = resolve(f"--{name}", table)
    if value.endswith("rem"):
        number = float(value[:-3]) * REM_PX
    elif value.endswith("px"):
        number = float(value[:-2])
    else:
        raise TokenError(f"--{name} is {value!r}; expected a rem or px length")
    if abs(number - round(number)) > 1e-9:
        raise TokenError(f"--{name} is {number}px, which Qt cannot express as whole pixels")
    return int(round(number))


def integer(name: str, table: dict[str, str]) -> int:
    value = resolve(f"--{name}", table)
    if not re.fullmatch(r"-?\d+", value):
        raise TokenError(f"--{name} is {value!r}; expected a whole number")
    return int(value)


def ratio(name: str, table: dict[str, str]) -> str:
    value = resolve(f"--{name}", table)
    if not re.fullmatch(r"\d+(?:\.\d+)?", value):
        raise TokenError(f"--{name} is {value!r}; expected a plain multiplier")
    return value if "." in value else value + ".0"


def milliseconds(name: str, table: dict[str, str]) -> int:
    value = resolve(f"--{name}", table)
    if value.endswith("ms"):
        return int(round(float(value[:-2])))
    if value.endswith("s"):
        return int(round(float(value[:-1]) * 1000))
    raise TokenError(f"--{name} is {value!r}; expected a duration")


def families(name: str, table: dict[str, str]) -> list[str]:
    value = resolve(f"--{name}", table)
    result: list[str] = []
    for part in value.split(","):
        family = part.strip().strip('"').strip("'").strip()
        if not family or family.lower() in CSS_FONT_KEYWORDS:
            continue
        result.append(family)
    if not result:
        raise TokenError(f"--{name} names no font family Qt could match")
    return result


def render(light: dict[str, str], dark: dict[str, str]) -> str:
    # The banner names the canonical paths rather than whatever --tokens was
    # pointed at, so that a check run against a copy of tokens.css compares the
    # palette and not the spelling of a temporary directory.
    source = DEFAULT_TOKENS.relative_to(REPO_ROOT).as_posix()
    generator = Path(__file__).resolve().relative_to(REPO_ROOT).as_posix()

    lines: list[str] = []
    add = lines.append
    add(f"// Generated by {generator} from {source}. Do not edit.")
    add("//")
    add("// The web product owns the palette. Editing this file by hand, or editing")
    add("// tokens.css without re-running the generator, makes the desktop a slightly")
    add("// different product from the web one; the quanta_desktop_token_drift test")
    add("// regenerates this header and fails on any difference so that cannot happen")
    add("// quietly.")
    add("#pragma once")
    add("")
    add("namespace quanta::desktop::tokens {")
    add("")
    add("/// One theme's semantic colours as \"#rrggbb\" strings, ready for QColor and")
    add("/// for Qt style sheets, which take the same spelling.")
    add("struct Palette")
    add("{")
    for _, field in COLOR_TOKENS:
        add(f"    const char* {field};")
    add("};")
    add("")
    for label, table in (("kLight", light), ("kDark", dark)):
        add(f"inline constexpr Palette {label} = {{")
        for css_name, field in COLOR_TOKENS:
            add(f'    /* {field:<20} */ "{color(css_name, table)}",')
        add("};")
        add("")
        # The same values again as a flat list: a test can then ask whether a
        # colour belongs to a theme at all without naming all of them.
        add(f"inline constexpr const char* const {label}Values[] = {{")
        for css_name, _ in COLOR_TOKENS:
            add(f'    "{color(css_name, table)}",')
        add("};")
        add("")

    def emit_scalars(spec, convert):
        for css_name, cpp_name, comment in spec:
            if comment:
                add(f"/// {comment}")
            add(f"inline constexpr int {cpp_name} = {convert(css_name, light)};")

    emit_scalars(LENGTH_TOKENS, pixels)
    add("")
    add("/// The smallest size anything carrying meaning may be set in (tokens.css §3).")
    add(f"inline constexpr int kMinimumTextPx = {pixels('text-xs', light)};")
    add("")
    emit_scalars(NUMBER_TOKENS, integer)
    add("")
    for css_name, cpp_name, comment in LEADING_TOKENS:
        if comment:
            add(f"/// {comment}")
        add(f"inline constexpr double {cpp_name} = {ratio(css_name, light)};")
    add("")
    emit_scalars(DURATION_TOKENS, milliseconds)
    add("")
    for css_name, cpp_name, comment in FONT_TOKENS:
        chosen = families(css_name, light)
        add(f"/// {comment}")
        add("/// CSS keywords such as sans-serif are dropped: Qt cannot match them.")
        add(f"inline constexpr const char* const {cpp_name}[] = {{")
        for family in chosen:
            add(f'    "{family}",')
        add("};")
    add("")
    add("} // namespace quanta::desktop::tokens")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tokens", type=Path, default=DEFAULT_TOKENS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit non-zero if the committed header differs from what the tokens imply",
    )
    arguments = parser.parse_args(argv)

    try:
        light, dark = read_themes(arguments.tokens)
        expected = render(light, dark)
    except (TokenError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if arguments.check:
        if not arguments.output.exists():
            print(f"error: {arguments.output} is missing; run {Path(__file__).name}", file=sys.stderr)
            return 1
        # Text mode, so a CRLF checkout on Windows is not reported as drift.
        current = arguments.output.read_text(encoding="utf-8")
        if current != expected:
            print(
                f"error: {arguments.output} does not match {arguments.tokens}.\n"
                f"       Run: python3 {Path(__file__).resolve()}",
                file=sys.stderr,
            )
            return 1
        return 0

    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    with open(arguments.output, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(expected)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
