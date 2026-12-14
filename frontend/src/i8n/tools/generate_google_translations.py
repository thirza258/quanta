#!/usr/bin/env python3
"""Generate unwired locale JSON files with Google's public Translate endpoint."""

from __future__ import annotations

import argparse
import concurrent.futures
import email.utils
import html
import json
import math
import os
import random
import re
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[4]
I8N = Path(__file__).resolve().parents[1]
COURSES_PATH = ROOT / "content/catalog/curriculum.json"
LABS_PATH = ROOT / "content/labs/exercises.json"
UI_PATH = I8N / "ui.en.json"
TRANSLATIONS_DIR = I8N / "translations"
LOCALE_DIR = I8N / "locales"
DEFAULT_CACHE_DIR = Path(tempfile.gettempdir()) / "quanta-google-translate-cache"

TARGETS = {
    "ru": "Russian",
    "id": "Indonesian",
    "ja": "Japanese",
    "es": "Spanish",
    "zh-CN": "Mandarin Chinese (Simplified)",
    "hi": "Hindi",
}

# AI-reviewed wording for a course title reused throughout the UI and catalog.
AI_REVIEW_OVERRIDES = {
    "Trading & market fundamentals": {
        "ru": "Основы трейдинга и финансовых рынков",
        "id": "Dasar-dasar perdagangan dan pasar keuangan",
        "ja": "トレーディングと金融市場の基礎",
        "es": "Fundamentos del trading y los mercados financieros",
        "zh-CN": "交易与金融市场基础",
        "hi": "ट्रेडिंग और वित्तीय बाज़ार की बुनियादी बातें",
    },
    "Start with Trading & market fundamentals": {
        "ru": "Начните с основ трейдинга и финансовых рынков",
        "id": "Mulai dari dasar perdagangan dan pasar keuangan",
        "ja": "トレーディングと金融市場の基礎から始めましょう",
        "es": "Empieza por los fundamentos del trading y los mercados financieros",
        "zh-CN": "从交易与金融市场基础开始",
        "hi": "ट्रेडिंग और वित्तीय बाज़ार की बुनियादी बातों से शुरुआत करें",
    },
    "Continue to Trading ethics & market conduct": {
        "ru": "Перейти к торговой этике и поведению на рынке",
        "id": "Lanjutkan ke etika perdagangan dan perilaku pasar",
        "ja": "トレーディング倫理と市場行動へ進む",
        "es": "Continuar con la ética del trading y la conducta de mercado",
        "zh-CN": "继续学习交易伦理与市场行为",
        "hi": "ट्रेडिंग नैतिकता और बाज़ार आचरण पर आगे बढ़ें",
    },
    "Max drawdown": {
        "ru": "Максимальная просадка",
        "id": "Drawdown maksimum",
        "ja": "最大ドローダウン",
        "es": "Caída máxima (drawdown)",
        "zh-CN": "最大回撤",
        "hi": "अधिकतम ड्रॉडाउन",
    },
    "Maximum drawdown": {
        "ru": "Максимальная просадка",
        "id": "Drawdown maksimum",
        "ja": "最大ドローダウン",
        "es": "Caída máxima (drawdown)",
        "zh-CN": "最大回撤",
        "hi": "अधिकतम ड्रॉडाउन",
    },
    "maximum drawdown": {
        "ru": "максимальная просадка",
        "id": "drawdown maksimum",
        "ja": "最大ドローダウン",
        "es": "caída máxima (drawdown)",
        "zh-CN": "最大回撤",
        "hi": "अधिकतम ड्रॉडाउन",
    },
    "Sharpe ratio": {
        "ru": "Коэффициент Шарпа",
        "id": "Rasio Sharpe",
        "ja": "シャープレシオ",
        "es": "Ratio de Sharpe",
        "zh-CN": "夏普比率",
        "hi": "शार्प अनुपात",
    },
    "Risk-adjusted return": {
        "ru": "Доходность с поправкой на риск",
        "id": "Imbal hasil yang disesuaikan dengan risiko",
        "ja": "リスク調整後リターン",
        "es": "Rentabilidad ajustada al riesgo",
        "zh-CN": "风险调整后收益",
        "hi": "जोखिम-समायोजित प्रतिफल",
    },
    "Buy & hold": {
        "ru": "Купить и держать",
        "id": "Beli dan tahan",
        "ja": "バイ・アンド・ホールド",
        "es": "Comprar y mantener",
        "zh-CN": "买入并持有",
        "hi": "खरीदें और बनाए रखें",
    },
    "Buy and hold": {
        "ru": "Купить и держать",
        "id": "Beli dan tahan",
        "ja": "バイ・アンド・ホールド",
        "es": "Comprar y mantener",
        "zh-CN": "买入并持有",
        "hi": "खरीदें और बनाए रखें",
    },
}

AI_REVIEWED_TERMS = {
    "max drawdown": {
        "ru": "максимальная просадка",
        "id": "drawdown maksimum",
        "ja": "最大ドローダウン",
        "es": "caída máxima (drawdown)",
        "zh-CN": "最大回撤",
        "hi": "अधिकतम ड्रॉडाउन",
    },
    "maximum drawdown": {
        "ru": "максимальная просадка",
        "id": "drawdown maksimum",
        "ja": "最大ドローダウン",
        "es": "caída máxima (drawdown)",
        "zh-CN": "最大回撤",
        "hi": "अधिकतम ड्रॉडाउन",
    },
    "drawdown": {
        "ru": "просадка",
        "id": "drawdown",
        "ja": "ドローダウン",
        "es": "caída",
        "zh-CN": "回撤",
        "hi": "ड्रॉडाउन",
    },
    "drawdowns": {
        "ru": "просадки",
        "id": "drawdown",
        "ja": "ドローダウン",
        "es": "caídas",
        "zh-CN": "回撤",
        "hi": "ड्रॉडाउन",
    },
    "sharpe ratio": {
        "ru": "коэффициент Шарпа",
        "id": "rasio Sharpe",
        "ja": "シャープレシオ",
        "es": "ratio de Sharpe",
        "zh-CN": "夏普比率",
        "hi": "शार्प अनुपात",
    },
    "sharpe": {
        "ru": "Шарп",
        "id": "Sharpe",
        "ja": "シャープ",
        "es": "Sharpe",
        "zh-CN": "夏普",
        "hi": "शार्प",
    },
    "risk-adjusted returns": {
        "ru": "доходность с поправкой на риск",
        "id": "imbal hasil yang disesuaikan dengan risiko",
        "ja": "リスク調整後リターン",
        "es": "rentabilidades ajustadas al riesgo",
        "zh-CN": "风险调整后收益",
        "hi": "जोखिम-समायोजित प्रतिफल",
    },
    "risk-adjusted return": {
        "ru": "доходность с поправкой на риск",
        "id": "imbal hasil yang disesuaikan dengan risiko",
        "ja": "リスク調整後リターン",
        "es": "rentabilidad ajustada al riesgo",
        "zh-CN": "风险调整后收益",
        "hi": "जोखिम-समायोजित प्रतिफल",
    },
    "buy & hold": {
        "ru": "купить и держать",
        "id": "beli dan tahan",
        "ja": "バイ・アンド・ホールド",
        "es": "comprar y mantener",
        "zh-CN": "买入并持有",
        "hi": "खरीदें और बनाए रखें",
    },
    "buy and hold": {
        "ru": "купить и держать",
        "id": "beli dan tahan",
        "ja": "バイ・アンド・ホールド",
        "es": "comprar y mantener",
        "zh-CN": "买入并持有",
        "hi": "खरीदें और बनाए रखें",
    },
}

AI_REVIEWED_TERMS_PATTERN = re.compile(
    r"(?<!\w)(?:"
    + "|".join(
        re.escape(term)
        for term in sorted(AI_REVIEWED_TERMS, key=len, reverse=True)
    )
    + r")(?!\w)",
    re.IGNORECASE,
)

COURSE_FIELDS = {
    "audience_tags",
    "boundary",
    "connection",
    "content",
    "context",
    "definition",
    "description",
    "explanation",
    "expectedOutput",
    "focus_summary",
    "label",
    "learning_outcomes",
    "level",
    "note",
    "objective",
    "options",
    "outcomes",
    "period",
    "prompt",
    "prerequisites",
    "question",
    "reading",
    "readingGuide",
    "scope",
    "skills",
    "solution",
    "source",
    "stage_name",
    "setting",
    "subtitle",
    "task",
    "term",
    "title",
    "walkthrough",
}

LAB_FIELDS = {
    "challenge",
    "cite",
    "constraints",
    "description",
    "expected_outputs",
    "failure_modes",
    "guided",
    "hypothesis",
    "learning_objectives",
    "name",
    "note",
    "purpose",
    "research",
    "text",
    "title",
    "variables",
}

LAB_VARIABLE_WORDS = {
    "gbm",
    "grid",
    "heston",
    "lookback",
    "max_trials",
    "merton",
    "random",
    "raw",
    "regime",
    "seed",
    "sharpe",
    "sortino",
    "tpe",
    "threshold",
}

MAX_TEXT_PER_REQUEST = 4400
# Cloud Translation v2 accepts up to 128 q entries; keep each body comfortably
# below the 100 KiB Basic API request limit as well.
MAX_ITEMS_PER_REQUEST = 128
MAX_WORKERS = 1
SAVE_EVERY_REQUESTS = 25
SENTINEL_PREFIX = "ZXQS"
HOLD_PREFIX = "ZXQH"
OPAQUE_TOKEN_RE = re.compile(rf"{HOLD_PREFIX}[A-Z]+Q[A-Z]+ZXQ")
CLOUD_MAX_TEXT_PER_REQUEST = 30000
CLOUD_COST_PER_MILLION_CHARS = 20.0
MANUAL_PLACEHOLDER_PATTERN = re.compile(
    r"\$\{[^{}]+\}|\{\{[^{}]+\}\}|\{\d+\}|(?<!\w)\{[A-Za-z_$][\w$]*\}|%[0-9]*[sdif]"
)
MANUAL_NUMBER_PATTERN = re.compile(
    r"(?<!\d)[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?(?:%|s|bps|bp)?",
    re.IGNORECASE,
)


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as source_file:
        return json.load(source_file)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as output_file:
        json.dump(value, output_file, ensure_ascii=False, indent=2)
        output_file.write("\n")
    os.replace(temporary, path)


def read_manual_entries() -> dict[str, dict[str, str]]:
    """Return curated entries by source string, from translations/<locale>.json.

    `en.json` lists the source strings; every target locale's file must hold
    exactly the same keys, so a batch is either complete in every locale or
    absent from all of them.
    """
    english = read_json(TRANSLATIONS_DIR / "en.json")
    entries: dict[str, dict[str, str]] = {source: {} for source in english}
    for locale in TARGETS:
        localized = read_json(TRANSLATIONS_DIR / f"{locale}.json")
        if set(localized) != set(english):
            missing = sorted(set(english) - set(localized))[:5]
            extra = sorted(set(localized) - set(english))[:5]
            raise ValueError(
                f"translations/{locale}.json must have the keys of translations/en.json; "
                f"missing {missing}, extra {extra}"
            )
        for source, value in localized.items():
            entries[source][locale] = value
    return entries


def load_manual_translations(locale: str, strings: set[str]) -> dict[str, str]:
    """Return curated manual entries and reject stale or incomplete batches."""
    entries = {
        source: reviewed
        for source, reviewed in AI_REVIEW_OVERRIDES.items()
        if source in strings
    }
    entries.update(read_manual_entries())
    unknown_sources = set(entries) - strings
    if unknown_sources:
        examples = ", ".join(repr(value) for value in sorted(unknown_sources)[:5])
        raise ValueError(f"Manual translations include unknown source strings: {examples}")

    translations: dict[str, str] = {}
    for source, localized in entries.items():
        if set(localized) != set(TARGETS):
            raise ValueError(f"Manual translation for {source!r} must cover every locale")
        value = localized.get(locale)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Manual translation for {source!r} is empty in {locale}")
        for label, pattern in (
            ("placeholder", MANUAL_PLACEHOLDER_PATTERN),
            ("number", MANUAL_NUMBER_PATTERN),
        ):
            if sorted(pattern.findall(source)) != sorted(pattern.findall(value)):
                raise ValueError(
                    f"Manual translation for {source!r} changes a protected {label} in {locale}"
                )
        translations[source] = value
    return translations


def translatable_strings(value: Any, fields: set[str], parent_key: str = "") -> set[str]:
    result: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            result.update(translatable_strings(child, fields, key))
    elif isinstance(value, list):
        for child in value:
            result.update(translatable_strings(child, fields, parent_key))
    elif isinstance(value, str) and parent_key in fields:
        if value.strip():
            result.add(value)
    return result


def protected_character_count(strings: set[str]) -> int:
    character_count = 0
    for text_index, original in enumerate(sorted(strings)):
        protected, _ = protect_text(original, text_index)
        _, chunks, _ = split_for_requests(protected)
        character_count += sum(len(chunk) for chunk, _ in chunks)
    return character_count


def protect_text(
    value: str,
    seed: int,
    preserved_words: set[str] | frozenset[str] = frozenset(),
) -> tuple[str, dict[str, str]]:
    held: dict[str, str] = {}

    patterns = [
        re.compile(r"```[\s\S]*?```|~~~[\s\S]*?~~~"),
        re.compile(r"(?<!`)`[^`\n]+`(?!`)"),
        re.compile(
            r"\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)|\$\$[\s\S]*?\$\$|"
            # Inline math: an escaped dollar (`\\$`) inside it is part of the
            # formula, and one outside it never opens it.
            r"(?<![\\$])\$(?!\$)(?:(?=(?:\\.|[^$\\\n])*?[\\_{}^=<>+\-*/()[\]])"
            r"(?:\\.|[^$\\\n])*(?:\\.|[^$\\\s])|[A-Za-z0-9][A-Za-z0-9.,]*)\$"
        ),
        re.compile(r"<\/?[A-Za-z][^<>]*>"),
        re.compile(r"&(?:#\d+|#x[\da-f]+|amp|lt|gt|quot|apos|nbsp);", re.IGNORECASE),
        re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*&[A-Za-z0-9]+(?:\s+\d+)?(?![A-Za-z0-9])"),
        re.compile(
            r"https?://[^\s<>\])]*[^\s<>\]),.!?;:]|www\.[^\s<>\])]*[^\s<>\]),.!?;:]",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?<![\w])[A-Za-z][A-Za-z0-9]*(?:[._][A-Za-z0-9_]+)+(?![\w])|"
            r"(?<![\w])[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+(?![\w])"
        ),
        AI_REVIEWED_TERMS_PATTERN,
        re.compile(r"\$\{[^{}]+\}|\{\{[^{}]+\}\}|\{\d+\}|(?<!\w)\{[A-Za-z_$][\w$]*\}|%[0-9]*[sdif]"),
        re.compile(
            r"(?<![\w])(?:\\?[$€£¥₹₩]\s*)?[+\-−]?\d(?:[\d,]*\d)?(?:\.\d+)?(?:%|s|bn|mn|[kmbt]|\s?(?:bps|bp))?(?![\w])",
            re.IGNORECASE,
        ),
    ]
    if preserved_words:
        escaped_words = "|".join(
            re.escape(word)
            for word in sorted(preserved_words, key=len, reverse=True)
        )
        patterns.insert(
            -2,
            re.compile(rf"(?<!\w)(?:{escaped_words})(?!\w)", re.IGNORECASE),
        )

    protected = value
    for pattern in patterns:
        def replace(match: re.Match[str]) -> str:
            token = opaque_token(seed, len(held))
            held[token] = match.group(0)
            return token

        if held:
            parts = re.split(f"({OPAQUE_TOKEN_RE.pattern})", protected)
            protected = "".join(
                part if OPAQUE_TOKEN_RE.fullmatch(part) else pattern.sub(replace, part)
                for part in parts
            )
        else:
            protected = pattern.sub(replace, protected)
    return protected, held


def alphabetic_id(number: int) -> str:
    """Encode an integer using letters only so Translate won't treat it as a number."""
    result = ""
    while True:
        number, remainder = divmod(number, 26)
        result = chr(ord("A") + remainder) + result
        if number == 0:
            return result
        number -= 1


def opaque_token(seed: int, index: int) -> str:
    return f"{HOLD_PREFIX}{alphabetic_id(seed)}Q{alphabetic_id(index)}ZXQ"


def split_for_requests(value: str) -> tuple[str, list[tuple[str, str]], str]:
    leading_length = len(value) - len(value.lstrip())
    leading = value[:leading_length]
    remainder = value[leading_length:]
    trailing_length = len(remainder) - len(remainder.rstrip())
    trailing = remainder[len(remainder) - trailing_length :] if trailing_length else ""
    content = remainder[: len(remainder) - trailing_length] if trailing_length else remainder

    chunks: list[tuple[str, str]] = []
    while len(content) > MAX_TEXT_PER_REQUEST:
        window = content[:MAX_TEXT_PER_REQUEST]
        candidates = list(re.finditer(r"\n{2,}|(?<=[.!?])\s+", window))
        if candidates:
            boundary = candidates[-1]
        else:
            candidates = list(re.finditer(r"\s+", window))
            boundary = candidates[-1] if candidates else None

        if boundary:
            cut_start, cut_end = boundary.span()
        else:
            cut_start = cut_end = MAX_TEXT_PER_REQUEST

        segment = content[:cut_start]
        separator = content[cut_start:cut_end]
        if not segment:
            segment = content[:MAX_TEXT_PER_REQUEST]
            separator = ""
            cut_end = MAX_TEXT_PER_REQUEST
        chunks.append((segment, separator))
        content = content[cut_end:]

    chunks.append((content, ""))
    if len(chunks) == 1:
        chunks[0] = (leading + chunks[0][0] + trailing, "")
        leading = trailing = ""
    return leading, chunks, trailing


def batches(items: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    groups: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    current_size = 0
    for item in items:
        item_size = len(item[1]) + 32
        if current and (
            current_size + item_size > MAX_TEXT_PER_REQUEST
            or len(current) >= MAX_ITEMS_PER_REQUEST
        ):
            groups.append(current)
            current = []
            current_size = 0
        current.append(item)
        current_size += item_size
    if current:
        groups.append(current)
    return groups


def translate_group(
    group: list[tuple[int, str]], target: str, google_api_key: str | None = None
) -> dict[int, str]:
    tokens = []
    if google_api_key:
        body = json.dumps(
            {
                "q": [text for _, text in group],
                "source": "en",
                "target": target,
                "format": "text",
            },
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(
            "https://translation.googleapis.com/language/translate/v2",
            data=body,
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "X-Goog-Api-Key": google_api_key,
            },
            method="POST",
        )
    else:
        pieces = []
        for sequence, text in group:
            token = f"{SENTINEL_PREFIX}{sequence:08X}ZXQ"
            tokens.append((sequence, token))
            pieces.append(f"{token}\n{text}\n")
        query = "".join(pieces)
        parameters = urllib.parse.urlencode(
            {"client": "gtx", "sl": "en", "tl": target, "dt": "t", "q": query}
        )
        request = urllib.request.Request(
            f"https://translate.google.com/translate_a/single?{parameters}",
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; QuantaLocaleBuilder/1.0)",
                "Referer": "https://translate.google.com/",
            },
        )

    last_error: Exception | None = None
    for attempt in range(8):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                payload = json.load(response)
            if google_api_key:
                translations = payload["data"]["translations"]
                if len(translations) != len(group):
                    raise ValueError("Google Cloud Translation returned an incomplete batch")
                return {
                    sequence: html.unescape(item["translatedText"])
                    for (sequence, _), item in zip(group, translations)
                }

            translated = "".join(
                segment[0]
                for segment in (payload[0] or [])
                if segment and isinstance(segment[0], str)
            )
            positions = [(translated.find(token), sequence, token) for sequence, token in tokens]
            if any(position < 0 for position, _, _ in positions):
                raise ValueError("Google Translate changed a segment marker")
            positions.sort()
            result: dict[int, str] = {}
            for index, (position, sequence, token) in enumerate(positions):
                content_start = position + len(token)
                content_end = positions[index + 1][0] if index + 1 < len(positions) else len(translated)
                text = translated[content_start:content_end]
                if text.startswith("\n"):
                    text = text[1:]
                if text.endswith("\n"):
                    text = text[:-1]
                result[sequence] = text
            return result
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as error:
            last_error = error
            if isinstance(error, urllib.error.HTTPError) and error.code == 429:
                retry_after = error.headers.get("Retry-After")
                if retry_after:
                    try:
                        wait = float(retry_after)
                    except ValueError:
                        try:
                            retry_date = email.utils.parsedate_to_datetime(retry_after)
                            wait = max(0.0, retry_date.timestamp() - time.time())
                        except (TypeError, ValueError, OverflowError):
                            wait = min(180.0, 15.0 * (2**attempt))
                else:
                    wait = min(180.0, 15.0 * (2**attempt))
                error.close()
                wait += random.uniform(0.5, 2.0)
                print(
                    f"{target}: Translate returned HTTP 429; retrying after "
                    f"{wait:.0f}s (attempt {attempt + 1}/8)",
                    flush=True,
                )
            else:
                wait = min(20.0, 0.8 * (2**attempt)) + random.uniform(0, 0.4)
            time.sleep(wait)
    raise RuntimeError(f"Google Translate request failed for {target}: {last_error}")


def translate_around_protected_tokens(
    source: str,
    tokens: list[str],
    target: str,
    google_api_key: str | None = None,
) -> str:
    """Translate prose fragments while keeping protected values in place."""
    token_set = set(tokens)
    parts = re.split(
        "(" + "|".join(re.escape(token) for token in sorted(token_set, key=len, reverse=True)) + ")",
        source,
    )
    prose: list[tuple[int, str]] = []
    boundaries: dict[int, tuple[str, str]] = {}
    for index, value in enumerate(parts):
        if not value or value in token_set:
            continue
        leading_length = len(value) - len(value.lstrip())
        leading = value[:leading_length]
        remainder = value[leading_length:]
        trailing_length = len(remainder) - len(remainder.rstrip())
        trailing = remainder[len(remainder) - trailing_length :] if trailing_length else ""
        body = remainder[: len(remainder) - trailing_length] if trailing_length else remainder
        if body:
            prose.append((index, body))
            boundaries[index] = (leading, trailing)

    translated: dict[int, str] = {}
    for group in batches(prose):
        translated.update(translate_group(group, target, google_api_key))
    return "".join(
        boundaries[index][0] + translated[index] + boundaries[index][1]
        if index in translated
        else value
        for index, value in enumerate(parts)
    )


def translate_missing(
    target: str,
    strings: set[str],
    cache_path: Path,
    google_api_key: str | None = None,
    lab_variable_strings: set[str] | frozenset[str] = frozenset(),
) -> dict[str, str]:
    cache = read_json(cache_path) if cache_path.exists() else {}
    missing = sorted(strings - cache.keys())
    print(f"{target}: {len(cache)} cached; {len(missing)} unique strings to translate", flush=True)

    prepared: dict[str, tuple[str, dict[str, str], str, list[tuple[str, str]]]] = {}
    units: list[tuple[int, str]] = []
    sequence_to_owner: dict[int, tuple[str, int]] = {}
    for text_index, original in enumerate(missing):
        preserved_words = LAB_VARIABLE_WORDS if original in lab_variable_strings else frozenset()
        protected, held = protect_text(original, text_index, preserved_words)
        leading, chunks, trailing = split_for_requests(protected)
        prepared[original] = (leading, held, trailing, chunks)
        for part_index, (chunk, _) in enumerate(chunks):
            if chunk.strip():
                sequence = len(units)
                units.append((sequence, chunk))
                sequence_to_owner[sequence] = (original, part_index)

    groups = batches(units)
    translated_parts: dict[str, dict[int, str]] = {original: {} for original in missing}
    completed = 0
    futures: dict[concurrent.futures.Future[dict[int, str]], list[tuple[int, str]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        for group in groups:
            future = executor.submit(translate_group, group, target, google_api_key)
            futures[future] = group
        try:
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                for sequence, translated in result.items():
                    original, part_index = sequence_to_owner[sequence]
                    translated_parts[original][part_index] = translated
                completed += 1
                if completed % 25 == 0 or completed == len(groups):
                    print(f"{target}: translated {completed}/{len(groups)} request groups", flush=True)
                if completed % SAVE_EVERY_REQUESTS == 0:
                    try:
                        finalize_cache(
                            cache, missing, translated_parts, prepared, target, google_api_key
                        )
                    except Exception:
                        write_json(cache_path, cache)
                        raise
                    write_json(cache_path, cache)
        except BaseException:
            for future in futures:
                future.cancel()
            raise

    try:
        finalize_cache(cache, missing, translated_parts, prepared, target, google_api_key)
    except Exception:
        write_json(cache_path, cache)
        raise
    write_json(cache_path, cache)
    return cache


def finalize_cache(
    cache: dict[str, str],
    originals: list[str],
    translated_parts: dict[str, dict[int, str]],
    prepared: dict[str, tuple[str, dict[str, str], str, list[tuple[str, str]]]],
    target: str,
    google_api_key: str | None = None,
) -> None:
    for original in originals:
        leading, held, trailing, chunks = prepared[original]
        found = translated_parts[original]
        if len(found) != sum(bool(chunk.strip()) for chunk, _ in chunks):
            continue

        for part_index, (chunk, _) in enumerate(chunks):
            tokens = [token for token in held if token in chunk]
            if any(token not in found[part_index] for token in tokens):
                repaired = translate_around_protected_tokens(
                    chunk, tokens, target, google_api_key
                )
                if any(token not in repaired for token in tokens):
                    raise ValueError(
                        f"Google Translate changed protected tokens in segment {part_index}"
                    )
                found[part_index] = repaired

        assembled = []
        for part_index, (chunk, separator) in enumerate(chunks):
            value = found.get(part_index, chunk)
            assembled.append(value)
            assembled.append(separator)
        translated = leading + "".join(assembled) + trailing
        for token, source in held.items():
            if token not in translated:
                raise ValueError(f"Google Translate changed protected token {token}")
            normalized_term = re.sub(r"\s+", " ", source.casefold()).strip()
            reviewed = AI_REVIEWED_TERMS.get(normalized_term, {}).get(target, source)
            translated = translated.replace(token, reviewed)
        cache[original] = translated


def translate_tree(
    value: Any,
    translations: dict[str, str],
    target: str,
    fields: set[str],
    parent_key: str = "",
) -> Any:
    if isinstance(value, dict):
        return {
            key: (
                target
                if key == "language" and item == "en"
                else translate_tree(item, translations, target, fields, key)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [translate_tree(item, translations, target, fields, parent_key) for item in value]
    # A course lists its languages (`"language": ["en", "id"]`); the English
    # entry becomes the target, as a plain `"language": "en"` does above.
    if parent_key == "language" and value == "en":
        return target
    if isinstance(value, str) and parent_key in fields:
        return translations.get(value, value)
    return value


def verify_shape(
    source: Any,
    localized: Any,
    fields: set[str],
    parent_key: str = "",
    target: str = "",
) -> None:
    if type(source) is not type(localized):
        raise ValueError(f"Data type changed below {parent_key!r}")
    if isinstance(source, dict):
        if source.keys() != localized.keys():
            raise ValueError(f"Object keys changed below {parent_key!r}")
        for key in source:
            verify_shape(source[key], localized[key], fields, key, target)
    elif isinstance(source, list):
        if len(source) != len(localized):
            raise ValueError(f"Array length changed below {parent_key!r}")
        for source_item, localized_item in zip(source, localized):
            verify_shape(source_item, localized_item, fields, parent_key, target)
    elif isinstance(source, str):
        should_translate = parent_key in fields
        if parent_key == "language" and source == "en":
            if localized != target:
                raise ValueError("Locale language marker was not updated")
        elif not should_translate and source != localized:
            raise ValueError(f"Protected field changed: {parent_key}")
        elif should_translate and not localized:
            raise ValueError(f"Translation is empty: {parent_key}")
    elif source != localized:
        raise ValueError(f"Non-text data changed below {parent_key!r}")


def main() -> None:
    global MAX_TEXT_PER_REQUEST, MAX_WORKERS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--max-workers", type=int, default=MAX_WORKERS)
    parser.add_argument("--target", choices=[*TARGETS, "all"], default="all")
    parser.add_argument(
        "--manual-only",
        action="store_true",
        help="Build locale resources only from translations/<locale>.json; never call a translator.",
    )
    parser.add_argument(
        "--max-estimated-cost-usd",
        type=float,
        help="Required billing opt-in when GOOGLE_TRANSLATE_API_KEY is configured.",
    )
    args = parser.parse_args()
    MAX_WORKERS = max(1, args.max_workers)
    google_api_key = None if args.manual_only else os.environ.get("GOOGLE_TRANSLATE_API_KEY")

    courses = read_json(COURSES_PATH)
    labs = read_json(LABS_PATH)
    ui_source = read_json(UI_PATH)
    ui_messages = {html.unescape(message) for message in ui_source}
    lab_variable_strings = translatable_strings(labs, {"variables"})
    strings = (
        translatable_strings(courses, COURSE_FIELDS)
        | translatable_strings(labs, LAB_FIELDS)
        | ui_messages
    )
    targets = list(TARGETS.items()) if args.target == "all" else [(args.target, TARGETS[args.target])]
    args.cache_dir.mkdir(parents=True, exist_ok=True)

    if google_api_key:
        MAX_TEXT_PER_REQUEST = CLOUD_MAX_TEXT_PER_REQUEST
        estimated_characters = 0
        for locale, _ in targets:
            cache_path = args.cache_dir / f"{locale}.json"
            cache = read_json(cache_path) if cache_path.exists() else {}
            estimated_characters += protected_character_count(strings - cache.keys())
        estimated_cost = math.ceil(
            estimated_characters * CLOUD_COST_PER_MILLION_CHARS / 1_000_000 * 100
        ) / 100
        print(
            f"Cloud Translation input estimate: {estimated_characters:,} characters; "
            f"up to ${estimated_cost:,.2f} before any monthly free allowance.",
            flush=True,
        )
        if args.max_estimated_cost_usd is None or args.max_estimated_cost_usd < estimated_cost:
            raise SystemExit(
                "Refusing to start the billed Cloud Translation run without an explicit "
                f"--max-estimated-cost-usd of at least {estimated_cost:.2f}."
            )

    print(
        f"Source: {len(courses)} courses, {len(strings):,} unique course/lab/UI strings; "
        f"targets: {', '.join(code for code, _ in targets)}",
        flush=True,
    )

    for locale, language_name in targets:
        print(f"\nTranslating {language_name} ({locale})", flush=True)
        cache_path = args.cache_dir / f"{locale}.json"
        manual_translations = load_manual_translations(locale, strings)
        if args.manual_only:
            translations = manual_translations
        else:
            cache = read_json(cache_path) if cache_path.exists() else {}
            cache.update(manual_translations)
            write_json(cache_path, cache)
            translations = translate_missing(
                locale, strings, cache_path, google_api_key, lab_variable_strings
            )
        untranslated = strings - translations.keys()
        if untranslated:
            if args.manual_only:
                examples = ", ".join(repr(value) for value in sorted(untranslated)[:5])
                raise SystemExit(
                    f"{locale}: manual-only mode has {len(untranslated):,} strings left; "
                    f"add manual entries before writing locale files. Examples: {examples}"
                )
            raise ValueError(
                f"{locale} is missing {len(untranslated):,} translations; refusing to write incomplete resources"
            )
        for source, reviewed in AI_REVIEW_OVERRIDES.items():
            if source in translations and locale in reviewed:
                translations[source] = reviewed[locale]
        translations.update(manual_translations)
        localized_courses = translate_tree(courses, translations, locale, COURSE_FIELDS)
        localized_labs = translate_tree(labs, translations, locale, LAB_FIELDS)
        localized_ui = {source: translations[source] for source in sorted(ui_messages)}

        verify_shape(courses, localized_courses, COURSE_FIELDS, target=locale)
        verify_shape(labs, localized_labs, LAB_FIELDS, target=locale)
        if localized_ui.keys() != ui_messages or any(not value for value in localized_ui.values()):
            raise ValueError(f"UI messages are incomplete for {locale}")

        locale_directory = LOCALE_DIR / locale
        write_json(locale_directory / "courses.json", localized_courses)
        write_json(locale_directory / "labs.json", localized_labs)
        write_json(locale_directory / "ui.json", localized_ui)
        print(
            f"Wrote {locale}: {len(localized_courses)} courses, "
            f"{len(localized_ui):,} UI messages, and lab resources",
            flush=True,
        )


if __name__ == "__main__":
    main()
