#!/usr/bin/env python3
"""Generate locale JSON with free, local Argos Translate models."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import html
import json
import os
import re
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

import ctranslate2
from argostranslate.package import Package

import generate_google_translations as shared
import markdown_layout


ROOT = shared.ROOT
I8N = shared.I8N
COURSES_PATH = shared.COURSES_PATH
LABS_PATH = shared.LABS_PATH
UI_PATH = shared.UI_PATH
LOCALE_DIR = shared.LOCALE_DIR
COURSE_FIELDS = shared.COURSE_FIELDS
LAB_FIELDS = shared.LAB_FIELDS
TARGETS = shared.TARGETS
ARGOS_CODES = {
    "ru": "ru",
    "id": "id",
    "ja": "ja",
    "es": "es",
    "zh-CN": "zh",
    "hi": "hi",
}

MODEL_CACHE = Path(os.environ.get("QUANTA_ARGOS_MODEL_DIR", "/tmp/quanta-argos-models"))
MODEL_INSTALLS = MODEL_CACHE / "installed"
CACHE_DIR = Path(os.environ.get("QUANTA_ARGOS_CACHE_DIR", "/tmp/quanta-argos-translation-cache"))
MAX_ARGOS_SEGMENT_CHARS = 900
MAX_MODEL_INPUT_TOKENS = 120
MAX_BATCH_CHARS = 30000
MAX_BATCH_ITEMS = 128
MAX_BATCH_TOKENS = 8192
ARGOS_BEAM_SIZE = 1
ARGOS_COMPUTE_TYPE = "int8_float32"
# "mps" runs on an Apple Silicon GPU (CTranslate2 marks it experimental).
ARGOS_DEVICE = "cpu"
PARALLEL_BATCHES = 1
# Languages written without spaces between words.
UNSPACED_LOCALES = {"ja", "zh-CN"}
CHECKPOINT_GROUPS = 1
PACKAGE_INDEX_URL = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"


def download_package(locale: str, argos_code: str, model_cache: Path) -> Path:
    model_cache.mkdir(parents=True, exist_ok=True)
    archive_path = model_cache / f"translate-en_{argos_code}.argosmodel"
    if not archive_path.exists():
        cached_versions = sorted(
            model_cache.glob(f"translate-en_{argos_code}-*.argosmodel")
        )
        if cached_versions:
            archive_path = cached_versions[0]
    if archive_path.exists() and not zipfile.is_zipfile(archive_path):
        archive_path.unlink()
    if not archive_path.exists():
        with urllib.request.urlopen(PACKAGE_INDEX_URL, timeout=30) as response:
            package_index = json.load(response)
        package_info = next(
            package
            for package in package_index
            if package.get("from_code") == "en" and package.get("to_code") == argos_code
        )
        model_url = next(link for link in package_info["links"] if link.startswith("https://"))
        request = urllib.request.Request(
            model_url,
            headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "Chrome/132 Safari/537.36",
                "Referer": "https://www.argosopentech.com/",
            },
        )
        temporary = archive_path.with_suffix(".argosmodel.part")
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as output:
            while block := response.read(1024 * 1024):
                output.write(block)
        temporary.replace(archive_path)
        print(f"{locale}: downloaded Argos model {package_info['package_version']}", flush=True)

    model_installs = model_cache / "installed"
    model_installs.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path) as package_file:
        members = package_file.namelist()
        for member in members:
            path = PurePosixPath(member)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Argos package contains an unsafe archive path")
        metadata_member = next(name for name in members if name.endswith("/metadata.json"))
        package_folder = metadata_member.rsplit("/", 1)[0]
        package_path = model_installs / package_folder
        model_file = package_path / "model" / "model.bin"
        if not model_file.exists():
            package_file.extractall(model_installs)
    if not model_file.exists():
        raise FileNotFoundError(f"Argos model is incomplete: {model_file}")
    return package_path


def supported_compute_types() -> set[str]:
    types = set(ctranslate2.get_supported_compute_types("cpu"))
    try:
        types |= set(ctranslate2.get_supported_compute_types("mps"))
    except (RuntimeError, ValueError):
        pass
    return types


def make_translator(
    package_path: Path, threads: int
) -> tuple[Package, ctranslate2.Translator]:
    package = Package(package_path)
    if package.from_code != "en" or not package.to_code:
        raise ValueError(f"Unexpected Argos package at {package_path}")
    translator = ctranslate2.Translator(
        str(package_path / "model"),
        device=ARGOS_DEVICE,
        inter_threads=PARALLEL_BATCHES,
        intra_threads=max(1, threads // PARALLEL_BATCHES),
        compute_type=ARGOS_COMPUTE_TYPE,
    )
    return package, translator


def argos_batch(
    package: Package,
    translator: ctranslate2.Translator,
    items: list[tuple[int, str]],
) -> dict[int, str]:
    tokenized = [package.tokenizer.encode(text) for _, text in items]
    if any(not tokens for tokens in tokenized):
        raise ValueError("Argos tokenizer returned an empty input")
    prefix = (
        [[package.target_prefix] for _ in tokenized]
        if package.target_prefix
        else None
    )
    results = translator.translate_batch(
        tokenized,
        target_prefix=prefix,
        replace_unknowns=True,
        max_batch_size=MAX_BATCH_TOKENS,
        batch_type="tokens",
        beam_size=ARGOS_BEAM_SIZE,
        num_hypotheses=1,
        length_penalty=0.2,
        return_scores=True,
    )
    translated: dict[int, str] = {}
    for (sequence, _), result in zip(items, results):
        value = package.tokenizer.decode(result.hypotheses[0])
        if package.target_prefix and value.startswith(package.target_prefix):
            value = value[len(package.target_prefix) :]
        if value.startswith(" "):
            value = value[1:]
        translated[sequence] = value
    return translated


def split_for_argos(
    package: Package, value: str
) -> tuple[str, list[tuple[str, str]], str]:
    """Split prose below Argos's approximate 150-token model input limit."""
    leading_length = len(value) - len(value.lstrip())
    leading = value[:leading_length]
    remainder = value[leading_length:]
    trailing_length = len(remainder) - len(remainder.rstrip())
    trailing = remainder[len(remainder) - trailing_length :] if trailing_length else ""
    content = remainder[: len(remainder) - trailing_length] if trailing_length else remainder
    chunks: list[tuple[str, str]] = []

    while content:
        if len(content) <= MAX_ARGOS_SEGMENT_CHARS and len(
            package.tokenizer.encode(content)
        ) <= MAX_MODEL_INPUT_TOKENS:
            chunks.append((content, ""))
            break

        char_limit = min(len(content), MAX_ARGOS_SEGMENT_CHARS)
        if len(package.tokenizer.encode(content[:char_limit])) <= MAX_MODEL_INPUT_TOKENS:
            safe_end = char_limit
        else:
            low, high = 0, char_limit
            while low < high:
                middle = (low + high + 1) // 2
                if len(package.tokenizer.encode(content[:middle])) <= MAX_MODEL_INPUT_TOKENS:
                    low = middle
                else:
                    high = middle - 1
            safe_end = low
            while safe_end and len(
                package.tokenizer.encode(content[:safe_end])
            ) > MAX_MODEL_INPUT_TOKENS:
                safe_end -= 1
        if not safe_end:
            safe_end = 1

        window = content[:safe_end]
        boundaries = list(re.finditer(r"\n{2,}|(?<=[.!?])\s+", window))
        if not boundaries:
            boundaries = list(re.finditer(r"\s+", window))
        boundary = boundaries[-1] if boundaries else None
        if boundary:
            cut_start, cut_end = boundary.span()
        else:
            cut_start = cut_end = safe_end
        segment = content[:cut_start]
        separator = content[cut_start:cut_end]
        if not segment:
            segment = content[:safe_end]
            separator = ""
            cut_end = safe_end
        chunks.append((segment, separator))
        content = content[cut_end:]

    if len(chunks) == 1:
        chunks[0] = (leading + chunks[0][0] + trailing, "")
        leading = trailing = ""
    return leading, chunks, trailing


def make_batches(items: list[tuple[int, str]]) -> list[list[tuple[int, str]]]:
    result: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    current_size = 0
    for item in items:
        item_size = len(item[1]) + 32
        if current and (
            current_size + item_size > MAX_BATCH_CHARS
            or len(current) >= MAX_BATCH_ITEMS
        ):
            result.append(current)
            current = []
            current_size = 0
        current.append(item)
        current_size += item_size
    if current:
        result.append(current)
    return result


def translate_around_protected_tokens_batch(
    package: Package,
    translator: ctranslate2.Translator,
    jobs: list[tuple[int, str, list[str]]],
) -> dict[int, str]:
    """Keep opaque values in place while translating the prose around them.

    Each job is `(key, source, tokens)`. The prose pieces of every job go to
    the model in one batch: retrying segment by segment made one model call
    per segment, and lesson prose is full of protected code, formulas and
    links, so a locale took days instead of about an hour.
    """
    pieces: list[tuple[int, str]] = []
    layouts: list[tuple[int, list[tuple[str, int | None, str, str]]]] = []
    for key, source, tokens in jobs:
        token_set = set(tokens)
        parts = re.split(
            "("
            + "|".join(re.escape(token) for token in sorted(token_set, key=len, reverse=True))
            + ")",
            source,
        )
        layout: list[tuple[str, int | None, str, str]] = []
        for value in parts:
            if not value or value in token_set:
                layout.append((value, None, "", ""))
                continue
            leading_length = len(value) - len(value.lstrip())
            leading = value[:leading_length]
            remainder = value[leading_length:]
            trailing_length = len(remainder) - len(remainder.rstrip())
            trailing = remainder[len(remainder) - trailing_length :] if trailing_length else ""
            body = remainder[: len(remainder) - trailing_length] if trailing_length else remainder
            if body:
                piece = len(pieces)
                pieces.append((piece, body))
                layout.append((value, piece, leading, trailing))
            else:
                layout.append((value, None, "", ""))
        layouts.append((key, layout))
    translated = argos_batch(package, translator, pieces) if pieces else {}
    return {
        key: "".join(
            leading + translated[piece] + trailing if piece is not None else value
            for value, piece, leading, trailing in layout
        )
        for key, layout in layouts
    }


def translate_around_protected_tokens(
    package: Package,
    translator: ctranslate2.Translator,
    source: str,
    tokens: list[str],
) -> str:
    """Keep opaque values in place while translating the prose around them."""
    return translate_around_protected_tokens_batch(
        package, translator, [(0, source, tokens)]
    )[0]


def build_translation_cache(
    locale: str,
    package: Package,
    translator: ctranslate2.Translator,
    strings: set[str],
    cache_path: Path,
    lab_variable_strings: set[str] | frozenset[str] = frozenset(),
) -> dict[str, str]:
    cache = shared.read_json(cache_path) if cache_path.exists() else {}
    missing = sorted(strings - cache.keys())
    print(f"{locale}: {len(cache)} cached; {len(missing):,} strings pending", flush=True)
    partial_path = cache_path.with_name(f"{cache_path.stem}.parts.json")
    partial_cache = shared.read_json(partial_path) if partial_path.exists() else {}

    prepared: dict[
        str, tuple[str, dict[str, str], str, list[tuple[str, str]]]
    ] = {}
    units: list[tuple[int, str]] = []
    owner_by_sequence: dict[int, tuple[str, int]] = {}
    translated_parts: dict[str, dict[int, str]] = {}
    touched: set[str] = set()
    for original in missing:
        seed = int.from_bytes(hashlib.sha256(original.encode("utf-8")).digest()[:8], "big")
        preserved_words = (
            shared.LAB_VARIABLE_WORDS if original in lab_variable_strings else frozenset()
        )
        protected_text, protected = shared.protect_text(original, seed, preserved_words)
        # Decode prose entities only after code, URLs, placeholders, and other
        # opaque spans have been replaced. Plain ampersands are conjunctions
        # for the local model; acronym forms such as R&D remain protected.
        protected_text = html.unescape(protected_text)
        protected_text = re.sub(r"\s*&\s*", " and ", protected_text)
        leading, chunks, trailing = split_for_argos(package, protected_text)
        prepared[original] = (leading, protected, trailing, chunks)
        existing: dict[int, str] = {}
        stored = partial_cache.get(original, {})
        if isinstance(stored, dict):
            for part_text, translated in stored.items():
                try:
                    part_index = int(part_text)
                except (TypeError, ValueError):
                    continue
                if (
                    0 <= part_index < len(chunks)
                    and chunks[part_index][0].strip()
                    and isinstance(translated, str)
                ):
                    existing[part_index] = translated
        translated_parts[original] = existing
        for part_index, translated in list(existing.items()):
            source_chunk = chunks[part_index][0]
            tokens = [token for token in protected if token in source_chunk]
            if any(token not in translated for token in tokens):
                translated = translate_around_protected_tokens(
                    package, translator, source_chunk, tokens
                )
                if any(token not in translated for token in tokens):
                    # Keep this segment in English rather than lose a value.
                    translated = source_chunk
                existing[part_index] = translated
                touched.add(original)
        for part_index, (chunk, _) in enumerate(chunks):
            if chunk.strip() and part_index not in existing:
                sequence = len(units)
                units.append((sequence, chunk))
                owner_by_sequence[sequence] = (original, part_index)

    groups = make_batches(units)
    print(
        f"{locale}: {len(units):,} text segments in {len(groups):,} batches; "
        f"running up to {PARALLEL_BATCHES} batches concurrently",
        flush=True,
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=PARALLEL_BATCHES) as executor:
        futures = [
            executor.submit(argos_batch, package, translator, group)
            for group in groups
        ]
        for completed, future in enumerate(
            concurrent.futures.as_completed(futures), start=1
        ):
            result = future.result()
            retries: list[tuple[int, str, list[str]]] = []
            for sequence, translated in result.items():
                original, part_index = owner_by_sequence[sequence]
                source_chunk = prepared[original][3][part_index][0]
                tokens = [
                    token
                    for token in prepared[original][1]
                    if token in source_chunk
                ]
                if any(token not in translated for token in tokens):
                    retries.append((sequence, source_chunk, tokens))
                    continue
                translated_parts[original][part_index] = translated
                touched.add(original)
            retried = translate_around_protected_tokens_batch(package, translator, retries)
            for sequence, source_chunk, tokens in retries:
                original, part_index = owner_by_sequence[sequence]
                translated = retried[sequence]
                if any(token not in translated for token in tokens):
                    # Keep this segment in English rather than lose a value.
                    translated = source_chunk
                translated_parts[original][part_index] = translated
                touched.add(original)
            if completed % CHECKPOINT_GROUPS == 0 or completed == len(groups):
                print(f"{locale}: translated {completed}/{len(groups)} batches", flush=True)
            if completed % CHECKPOINT_GROUPS == 0:
                finalize_cache(
                    cache,
                    sorted(touched),
                    translated_parts,
                    prepared,
                    package,
                    translator,
                    locale,
                )
                shared.write_json(cache_path, cache)
                write_partial_cache(partial_path, cache, translated_parts)
                touched.clear()

    finalize_cache(cache, missing, translated_parts, prepared, package, translator, locale)
    shared.write_json(cache_path, cache)
    write_partial_cache(partial_path, cache, translated_parts)
    return cache


def write_partial_cache(
    path: Path,
    complete: dict[str, str],
    translated_parts: dict[str, dict[int, str]],
) -> None:
    partial = {
        original: {str(index): translated for index, translated in parts.items()}
        for original, parts in translated_parts.items()
        if original not in complete and parts
    }
    shared.write_json(path, partial)


def finalize_cache(
    cache: dict[str, str],
    originals: list[str],
    translated_parts: dict[str, dict[int, str]],
    prepared: dict[str, tuple[str, dict[str, str], str, list[tuple[str, str]]]],
    package: Package,
    translator: ctranslate2.Translator,
    locale: str,
) -> None:
    for original in originals:
        leading, held, trailing, chunks = prepared[original]
        found = translated_parts[original]
        expected_parts = sum(bool(chunk.strip()) for chunk, _ in chunks)
        if len(found) != expected_parts:
            continue

        for part_index, (chunk, _) in enumerate(chunks):
            tokens = [token for token in held if token in chunk]
            if any(token not in found[part_index] for token in tokens):
                repaired = translate_around_protected_tokens(
                    package, translator, chunk, tokens
                )
                if any(token not in repaired for token in tokens):
                    # Keep this segment in English rather than lose a value.
                    repaired = chunk
                found[part_index] = repaired

        translated = leading + "".join(
            found.get(index, chunk) + separator
            for index, (chunk, separator) in enumerate(chunks)
        ) + trailing
        if any(token not in translated for token in held):
            cache[original] = original
            continue
        for token, source in held.items():
            normalized_term = re.sub(r"\s+", " ", source.casefold()).strip()
            reviewed = shared.AI_REVIEWED_TERMS.get(normalized_term, {}).get(locale, source)
            translated = translated.replace(token, reviewed)
        cache[original] = translated


def translate_between_tokens(
    locale: str,
    package: Package,
    translator: ctranslate2.Translator,
    pieces: list[str],
    lab_pieces: set[str],
) -> dict[str, str]:
    """Translate each piece's prose between its protected values separately.

    A shorter input with no placeholders in it loops less often. Used only for
    pieces whose whole translation was rejected, so it is not cached.
    """
    jobs: list[tuple[int, str, list[str]]] = []
    held_values: list[dict[str, str]] = []
    for index, piece in enumerate(pieces):
        seed = int.from_bytes(hashlib.sha256(piece.encode("utf-8")).digest()[:8], "big")
        preserved = shared.LAB_VARIABLE_WORDS if piece in lab_pieces else frozenset()
        protected_text, held = shared.protect_text(piece, seed, preserved)
        protected_text = html.unescape(protected_text)
        protected_text = re.sub(r"\s*&\s*", " and ", protected_text)
        jobs.append((index, protected_text, list(held)))
        held_values.append(held)
    if not jobs:
        return {}
    translated = translate_around_protected_tokens_batch(package, translator, jobs)
    result: dict[str, str] = {}
    for index, piece in enumerate(pieces):
        value = translated[index]
        held = held_values[index]
        if any(token not in value for token in held):
            continue
        for token, source in held.items():
            normalized_term = re.sub(r"\s+", " ", source.casefold()).strip()
            reviewed = shared.AI_REVIEWED_TERMS.get(normalized_term, {}).get(locale, source)
            value = value.replace(token, reviewed)
        result[piece] = value
    return result


def translate_markdown(
    locale: str,
    package: Package,
    translator: ctranslate2.Translator,
    strings: set[str],
    cache_path: Path,
    lab_variable_strings: set[str] | frozenset[str],
) -> dict[str, str]:
    """Translate strings one prose piece at a time; see markdown_layout.

    A piece whose translation damaged its markup or looped is tried again:
    without its emphasis markers if it has any, otherwise with the prose
    between its protected values translated separately (uncached). If that
    fails too, the piece stays in English. The cache holds pieces, so a lesson
    edit retranslates only the lines that changed.
    """
    layouts = {value: markdown_layout.markdown_layout(value) for value in strings}
    piece_set = {
        piece for layout in layouts.values() for piece in markdown_layout.pieces(layout)
    }
    lab_pieces = {
        piece
        for value in strings & set(lab_variable_strings)
        for piece in markdown_layout.pieces(layouts[value])
    }
    cache = build_translation_cache(
        locale, package, translator, piece_set, cache_path, lab_pieces
    )
    cache = {
        piece: markdown_layout.clean_translation(piece, value)
        for piece, value in cache.items()
    }
    rejected = {
        piece
        for piece in piece_set
        if not markdown_layout.acceptable(piece, cache.get(piece, ""))
    }
    retry = {
        markdown_layout.without_emphasis(piece)
        for piece in rejected
        if markdown_layout.has_emphasis(piece)
    }
    retry = {piece for piece in retry if piece.strip()}
    if retry:
        cache = build_translation_cache(
            locale, package, translator, retry, cache_path, lab_pieces
        )
        cache = {
            piece: markdown_layout.clean_translation(piece, value)
            for piece, value in cache.items()
        }
    spaced = locale not in UNSPACED_LOCALES

    def tidy(value: str) -> str:
        value = markdown_layout.tidy_emphasis(value, spaced)
        return markdown_layout.tidy_spacing(value, spaced)

    chosen: dict[str, str] = {}
    split_retry: list[str] = []
    for piece in piece_set:
        if piece not in rejected:
            chosen[piece] = tidy(cache[piece])
            continue
        plain = markdown_layout.without_emphasis(piece)
        if markdown_layout.has_emphasis(piece) and markdown_layout.acceptable(
            plain, cache.get(plain, "")
        ):
            chosen[piece] = tidy(cache[plain])
        else:
            split_retry.append(piece)
    resplit = translate_between_tokens(
        locale, package, translator, split_retry, lab_pieces
    )
    english = 0
    for piece in split_retry:
        candidate = markdown_layout.clean_translation(piece, resplit.get(piece, ""))
        if markdown_layout.acceptable(piece, candidate):
            chosen[piece] = tidy(candidate)
        else:
            english += 1
    print(
        f"{locale}: {len(piece_set):,} prose pieces; {len(rejected):,} rejected and "
        f"retried; {english:,} kept in English",
        flush=True,
    )
    return {
        value: markdown_layout.assemble(layout, chosen)
        for value, layout in layouts.items()
    }


def main() -> None:
    global ARGOS_BEAM_SIZE, ARGOS_COMPUTE_TYPE, ARGOS_DEVICE, MAX_BATCH_TOKENS, MAX_MODEL_INPUT_TOKENS
    global PARALLEL_BATCHES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    parser.add_argument("--model-dir", type=Path, default=MODEL_CACHE)
    parser.add_argument("--threads", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--parallel-batches", type=int, default=PARALLEL_BATCHES)
    parser.add_argument("--beam-size", type=int, default=ARGOS_BEAM_SIZE)
    parser.add_argument("--max-batch-tokens", type=int, default=MAX_BATCH_TOKENS)
    parser.add_argument("--max-input-tokens", type=int, default=MAX_MODEL_INPUT_TOKENS)
    parser.add_argument(
        "--compute-type",
        choices=sorted(supported_compute_types()),
        default=ARGOS_COMPUTE_TYPE,
    )
    parser.add_argument("--device", choices=["cpu", "mps"], default=ARGOS_DEVICE)
    parser.add_argument("--target", choices=[*TARGETS, "all"], default="all")
    args = parser.parse_args()
    ARGOS_DEVICE = args.device
    ARGOS_BEAM_SIZE = max(1, args.beam_size)
    MAX_BATCH_TOKENS = max(256, args.max_batch_tokens)
    MAX_MODEL_INPUT_TOKENS = max(1, args.max_input_tokens)
    PARALLEL_BATCHES = max(1, min(args.parallel_batches, max(1, args.threads)))
    ARGOS_COMPUTE_TYPE = args.compute_type

    courses = shared.read_json(COURSES_PATH)
    labs = shared.read_json(LABS_PATH)
    ui_source = shared.read_json(UI_PATH)
    ui_messages = {html.unescape(message) for message in ui_source}
    lab_variable_strings = shared.translatable_strings(labs, {"variables"})
    strings = (
        shared.translatable_strings(courses, COURSE_FIELDS)
        | shared.translatable_strings(labs, LAB_FIELDS)
        | ui_messages
    )
    targets = list(TARGETS.items()) if args.target == "all" else [
        (args.target, TARGETS[args.target])
    ]
    args.cache_dir.mkdir(parents=True, exist_ok=True)

    for locale, language_name in targets:
        argos_code = ARGOS_CODES[locale]
        print(f"\nLoading local Argos model for {language_name} ({locale})", flush=True)
        package_path = download_package(locale, argos_code, args.model_dir)
        package, translator = make_translator(package_path, max(1, args.threads))
        cache_path = args.cache_dir / f"{locale}.json"
        manual_translations = shared.load_manual_translations(locale, strings)
        cache = shared.read_json(cache_path) if cache_path.exists() else {}
        cache.update(manual_translations)
        shared.write_json(cache_path, cache)
        translations = translate_markdown(
            locale,
            package,
            translator,
            strings - manual_translations.keys(),
            cache_path,
            lab_variable_strings,
        )
        translations.update(manual_translations)
        untranslated = strings - translations.keys()
        if untranslated:
            raise ValueError(
                f"{locale} is missing {len(untranslated):,} translations; refusing to write incomplete resources"
            )
        for source, reviewed in shared.AI_REVIEW_OVERRIDES.items():
            if source in translations and locale in reviewed:
                translations[source] = reviewed[locale]
        translations.update(manual_translations)

        localized_courses = shared.translate_tree(
            courses, translations, locale, COURSE_FIELDS
        )
        localized_labs = shared.translate_tree(labs, translations, locale, LAB_FIELDS)
        localized_ui = {source: translations[source] for source in sorted(ui_messages)}
        shared.verify_shape(courses, localized_courses, COURSE_FIELDS, target=locale)
        shared.verify_shape(labs, localized_labs, LAB_FIELDS, target=locale)
        if localized_ui.keys() != ui_messages or any(
            not value for value in localized_ui.values()
        ):
            raise ValueError(f"UI messages are incomplete for {locale}")

        locale_directory = LOCALE_DIR / locale
        shared.write_json(locale_directory / "courses.json", localized_courses)
        shared.write_json(locale_directory / "labs.json", localized_labs)
        shared.write_json(locale_directory / "ui.json", localized_ui)
        print(
            f"Wrote {locale}: {len(localized_courses)} courses, "
            f"{len(localized_ui):,} UI messages, and lab exercises.",
            flush=True,
        )


if __name__ == "__main__":
    main()
