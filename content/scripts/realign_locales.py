"""Keep the translated catalogs aligned with the English one after an English edit.

The web app overlays each locale's translated strings onto the English catalog by
position (frontend/vite-plugins/curriculum.ts, `withTranslatedText`), and keeps every
number, such as a question's `answer`, from English. So when an English change reorders
a question's options, the translated options must be reordered the same way, or a locale
shows the translated text of one option against the key of another. When an English
string changes, the old translation describes the old text and is dropped, so the page
shows the corrected English until the locale is translated again. A change that only adds
paragraphs keeps the old translation, which is then incomplete but not wrong.

    python3 content/scripts/realign_locales.py [BASE_REF] [--write]

BASE_REF (default HEAD) is the git revision whose English catalog the translations still
match. The translations are read from BASE_REF too, so the script is idempotent. Without
--write it reports what it would change, checks the result, and says whether the working
copy already matches it.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "content/catalog/curriculum.json"
LOCALES = ROOT / "frontend/src/i8n/locales"


def _paragraphs(text):
    return [p.strip() for p in text.split("\n\n") if p.strip()]


def _additive(old, new):
    """True when every paragraph of the old English text is still in the new one."""
    if "\n\n" not in old:
        return False
    current = set(_paragraphs(new))
    return all(p in current for p in _paragraphs(old))


def _realign(base, current, translated, stats):
    """Walk the three trees in step and fix `translated` in place where it can."""
    if isinstance(current, dict) and isinstance(base, dict) and isinstance(translated, dict):
        for key, value in current.items():
            if key not in base or key not in translated:
                continue
            if (
                key == "options"
                and isinstance(value, list)
                and all(isinstance(o, str) for o in value)
                and isinstance(base[key], list)
                and isinstance(translated[key], list)
                and len(base[key]) == len(value) == len(translated[key])
            ):
                if base[key] == value:
                    continue
                if sorted(base[key]) == sorted(value) and len(set(value)) == len(value):
                    order = [base[key].index(option) for option in value]
                    translated[key] = [translated[key][i] for i in order]
                    stats["permuted"] += 1
                else:
                    # The options themselves changed: the translation no longer fits.
                    del translated[key]
                    stats["dropped_options"] += 1
                continue
            if isinstance(value, str):
                if base[key] != value and isinstance(translated[key], str):
                    if _additive(base[key], value):
                        # Paragraphs were only added (a new section, say): the old
                        # translation is incomplete but still right, so keep it.
                        stats["kept_additive"] += 1
                    else:
                        del translated[key]
                        stats["dropped_strings"] += 1
                continue
            _realign(base[key], value, translated[key], stats)
    elif isinstance(current, list) and isinstance(base, list) and isinstance(translated, list):
        if len(current) == len(base) == len(translated):
            for b, c, t in zip(base, current, translated):
                _realign(b, c, t, stats)


def _questions(track):
    for module in track.get("modules", []):
        for i, q in enumerate(module.get("exercises", []) or []):
            yield (module["id"], "exercise", i), q
    for exam in track.get("exams", []):
        for i, q in enumerate(exam.get("questions", []) or []):
            yield (exam["id"], "exam", i), q


def _check(base_tracks, current_tracks, before, after):
    """Each translated key option must be the translation of the English key option."""
    problems = 0
    base = {t["id"]: dict(_questions(t)) for t in base_tracks}
    current = {t["id"]: dict(_questions(t)) for t in current_tracks}
    old = {t["id"]: dict(_questions(t)) for t in before}
    new = {t["id"]: dict(_questions(t)) for t in after}
    for course, questions in current.items():
        for key, q in questions.items():
            b = base.get(course, {}).get(key)
            o = old.get(course, {}).get(key)
            n = new.get(course, {}).get(key)
            if not (b and o and n) or "options" not in n or "options" not in o:
                continue
            if sorted(b["options"]) != sorted(q["options"]):
                continue
            translated_key = o["options"][b["answer"]]
            if n["options"][q["answer"]] != translated_key:
                problems += 1
    return problems


def main(argv):
    write = "--write" in argv
    refs = [a for a in argv if not a.startswith("--")]
    ref = refs[0] if refs else "HEAD"
    base = json.loads(
        subprocess.check_output(
            ["git", "show", f"{ref}:content/catalog/curriculum.json"], cwd=ROOT
        )
    )
    current = json.loads(CATALOG.read_text())
    base_by_id = {t["id"]: t for t in base}
    total = {"permuted": 0, "dropped_options": 0, "dropped_strings": 0, "kept_additive": 0, "problems": 0}
    for path in sorted(LOCALES.glob("*/courses.json")):
        # Start from the translations as they were at BASE_REF, when they matched that
        # English catalog, so running the script twice gives the same result.
        relative = path.relative_to(ROOT).as_posix()
        raw = subprocess.check_output(["git", "show", f"{ref}:{relative}"], cwd=ROOT)
        before = json.loads(raw)
        translated = json.loads(raw)
        stats = {"permuted": 0, "dropped_options": 0, "dropped_strings": 0, "kept_additive": 0}
        for track in translated:
            cur = next((t for t in current if t["id"] == track["id"]), None)
            old = base_by_id.get(track["id"])
            if cur is not None and old is not None:
                _realign(old, cur, track, stats)
        problems = _check(base, current, before, translated)
        print(f"{path.parent.name}: {stats}, misaligned keys after: {problems}")
        for k in stats:
            total[k] += stats[k]
        total["problems"] += problems
        output = json.dumps(translated, indent=2, ensure_ascii=False) + "\n"
        if write:
            path.write_text(output)
        elif path.read_text() != output:
            print(f"  {path.parent.name}: the working copy differs from the realigned catalog")
    print("total:", total, "(written)" if write else "(dry run)")
    return 1 if total["problems"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
