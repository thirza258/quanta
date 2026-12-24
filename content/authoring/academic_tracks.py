"""Academic specialization tracks and career paths.

The December 2026 curriculum review asked for the catalogue to be organised as academic
specializations rather than one long sequence, and for paths that let a software
engineer, a quant researcher, a portfolio analyst or a trader progress through shared
courses at their own depth. Nothing here reorders the catalogue or renumbers anything:
`curriculum_metadata.py` keeps the global teaching sequence and the prerequisite graph.

- **Tracks.** Seven tracks; every course has exactly one primary track and may be
  recommended in others as an elective.
- **Paths.** A path names its goal courses only. Its full course list is the closure of
  those goals under their hard prerequisites (and one option of each any-of set), in
  the global teaching order, so a path can never ask for a course before its
  prerequisites: progression is competency-based, not a fixed syllabus.

Courses listed here that are not yet in the catalogue (the specialist courses still
being written) are ignored until they are integrated.

Run ``python3 content/authoring/curriculum.py`` after editing this file.
"""

from __future__ import annotations

TRACKS = [
    {
        "id": "financial-foundations",
        "number": 1,
        "title": "Financial Foundations",
        "summary": "Market mechanics, conduct, accounting, security analysis, valuation and "
        "the documented cases that test them.",
        "courses": [
            "trading-fundamentals",
            "trading-ethics",
            "intelligent-investor",
            "security-analysis",
            "news-to-markets",
            "forensic-accounting",
            "credit-distress",
            "quality-moats",
            "bank-analysis",
            "cyclical-industrials",
            "tech-intangibles",
            "real-world-casebook",
            "valuation-uncertainty",
            "conduct-compliance-essentials",
            "msme-financial-literacy",
        ],
        "electives": ["simulator-workshop", "statistical-foundations"],
    },
    {
        "id": "quant-econometrics",
        "number": 2,
        "title": "Quantitative Finance & Econometrics",
        "summary": "Probability, statistics, econometrics, time series, Bayesian and causal "
        "methods, and derivatives pricing.",
        "courses": [
            "statistical-foundations",
            "econometrics",
            "derivatives-risk",
            "bayesian-quant-finance",
            "advanced-time-series",
            "causal-inference-finance",
        ],
        "electives": ["fixed-income", "portfolio-optimization"],
    },
    {
        "id": "computational-trading",
        "number": 3,
        "title": "Computational & Algorithmic Trading",
        "summary": "Python and C/C++, simulators, market microstructure, execution "
        "algorithms and high-performance trading systems.",
        "courses": [
            "simulator-workshop",
            "python-reluctant-investor",
            "spreadsheet-to-strategy-lab",
            "lab-workshop",
            "stock-bots",
            "c-hpc-trading",
            "microstructure-execution",
            "hpc-trading-systems",
        ],
        "electives": ["strategy-lab", "stat-arb-ii", "conduct-compliance-essentials"],
    },
    {
        "id": "quant-research-ml",
        "number": 4,
        "title": "Quantitative Research & Machine Learning",
        "summary": "Strategy research, machine and deep learning, reinforcement learning, "
        "alternative data and statistical arbitrage.",
        "courses": [
            "strategy-lab",
            "stock-machine-learning",
            "deep-learning-finance",
            "alt-data-nlp",
            "rl-trading-agents",
            "stat-arb-ii",
        ],
        "electives": ["econometrics", "bayesian-quant-finance", "advanced-time-series"],
    },
    {
        "id": "portfolio-risk",
        "number": 5,
        "title": "Portfolio & Risk Engineering",
        "summary": "Portfolio optimization and allocation, fixed income, FX, commodities, "
        "derivatives and institutional risk.",
        "courses": [
            "portfolio-optimization",
            "fixed-income",
            "financial-risk-engineering",
            "fx-international",
            "commodity-quant",
        ],
        "electives": ["derivatives-risk", "statistical-foundations", "econometrics"],
    },
    {
        "id": "digital-assets",
        "number": 6,
        "title": "Digital Assets & Cryptoeconomics",
        "summary": "Cryptography, blockchains, tokens, DeFi and automated market makers.",
        "courses": ["web3"],
        "electives": ["microstructure-execution", "conduct-compliance-essentials"],
    },
    {
        "id": "research-practicum",
        "number": 7,
        "title": "Quantitative Research Practicum",
        "summary": "Data hygiene, research methodology, reproducibility, validation, "
        "reporting and the final institutional research evaluation.",
        "courses": ["data-hygiene", "research-reproducibility", "algorithm-evaluation"],
        "electives": ["strategy-lab", "lab-workshop"],
    },
]

PATHS = [
    {
        "id": "quant-developer",
        "title": "Software engineer to quant developer",
        "audience": "Software engineers",
        "summary": "From market mechanics to simulators, execution, C/C++ and "
        "high-performance trading systems, with the statistics they rest on.",
        "goals": [
            "simulator-workshop",
            "lab-workshop",
            "microstructure-execution",
            "hpc-trading-systems",
            "algorithm-evaluation",
        ],
    },
    {
        "id": "quant-researcher",
        "title": "Quantitative researcher",
        "audience": "Aspiring quant researchers",
        "summary": "Statistics, econometrics, Bayesian, causal and time-series methods, "
        "machine learning and statistical arbitrage, held to reproducible validation.",
        "goals": [
            "bayesian-quant-finance",
            "advanced-time-series",
            "causal-inference-finance",
            "deep-learning-finance",
            "stat-arb-ii",
            "research-reproducibility",
            "algorithm-evaluation",
        ],
    },
    {
        "id": "portfolio-analyst",
        "title": "Portfolio and risk analyst",
        "audience": "Portfolio analysts and risk managers",
        "summary": "Security analysis and valuation, fixed income, derivatives, portfolio "
        "construction and institutional risk across asset classes.",
        "goals": [
            "intelligent-investor",
            "valuation-uncertainty",
            "fixed-income",
            "derivatives-risk",
            "portfolio-optimization",
            "financial-risk-engineering",
            "fx-international",
            "commodity-quant",
        ],
    },
    {
        "id": "systematic-trader",
        "title": "Systematic trader",
        "audience": "Traders",
        "summary": "Conduct and market mechanics, simulated practice, strategy research, "
        "bots, microstructure and learning agents.",
        "goals": [
            "simulator-workshop",
            "news-to-markets",
            "microstructure-execution",
            "rl-trading-agents",
            "algorithm-evaluation",
        ],
    },
]


def _hard(courses, by_id: dict[str, dict]) -> set[str]:
    """The courses and all their hard prerequisites, transitively."""
    found: set[str] = set()
    pending = [c for c in courses if c in by_id]
    while pending:
        course = pending.pop()
        if course not in found:
            found.add(course)
            pending += [p for p in by_id[course]["prerequisite_course_ids"] if p in by_id]
    return found


def _closure(goals: list[str], by_id: dict[str, dict]) -> list[str]:
    """The goals and every course they need: all hard prerequisites, transitively, and
    for each any-of set one option, the one adding the fewest new courses (a goal or a
    course already needed adds none). Ordered by the global teaching sequence."""
    chosen = _hard(goals, by_id)
    changed = True
    while changed:
        changed = False
        for course in sorted(chosen, key=lambda c: by_id[c]["sequence"]):
            options = [p for p in by_id[course]["prerequisite_any_of"] if p in by_id]
            if not options or chosen.intersection(options):
                continue
            best = min(options, key=lambda o: (len(_hard([o], by_id) - chosen), options.index(o)))
            chosen |= _hard([best], by_id)
            changed = True
            break
    return sorted(chosen, key=lambda course: by_id[course]["sequence"])


def attach_academic_tracks(catalog: list[dict]) -> dict:
    """Set each course's track fields and return the tracks document. Run after
    `attach_curriculum_metadata`, which sets the sequence and prerequisites."""
    by_id = {course["id"]: course for course in catalog}
    primary: dict[str, str] = {}
    for track in TRACKS:
        for course in track["courses"]:
            if course in primary:
                raise AssertionError(f"{course} has two primary tracks")
            primary[course] = track["id"]
    missing = sorted(set(by_id) - set(primary))
    if missing:
        raise AssertionError(f"Courses without an academic track: {missing}")
    numbers = {t["id"]: t["number"] for t in TRACKS}
    titles = {t["id"]: t["title"] for t in TRACKS}
    paths = []
    for path in PATHS:
        courses = _closure(path["goals"], by_id)
        paths.append(
            {
                "id": path["id"],
                "title": path["title"],
                "audience": path["audience"],
                "summary": path["summary"],
                "goals": [g for g in path["goals"] if g in by_id],
                "courses": courses,
            }
        )
    for course_id, course in by_id.items():
        track = primary[course_id]
        course["academic_track"] = track
        course["academic_track_number"] = numbers[track]
        course["academic_track_title"] = titles[track]
        course["elective_in_tracks"] = [
            t["id"] for t in TRACKS if course_id in t["electives"] and t["id"] != track
        ]
        course["career_paths"] = [p["id"] for p in paths if course_id in p["courses"]]
    tracks = []
    for track in TRACKS:
        present = [c for c in track["courses"] if c in by_id]
        tracks.append(
            {
                "id": track["id"],
                "number": track["number"],
                "title": track["title"],
                "summary": track["summary"],
                "courses": sorted(present, key=lambda c: by_id[c]["sequence"]),
                "electives": [c for c in track["electives"] if c in by_id and c not in present],
            }
        )
    return {
        "note": "Academic specializations and career paths over the shared catalogue. A "
        "path is its goal courses plus every prerequisite they need, in teaching order.",
        "tracks": tracks,
        "paths": paths,
    }
