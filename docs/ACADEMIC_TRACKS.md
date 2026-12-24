# Academic tracks and career paths

The December 2026 curriculum review asked for the catalogue to be organised as academic specializations rather than one long sequence. It also asked for competency-based progression, so that a software engineer, a quant researcher, a portfolio analyst and a trader can each follow a path through the same courses.

Source of truth: `content/authoring/academic_tracks.py`. The catalogue build (`npm run content:build`) applies it after the curriculum metadata and writes `content/catalog/academic-tracks.json`. Nothing here reorders the catalogue or renumbers a lesson. `content/authoring/curriculum_metadata.py` keeps the global teaching sequence, the stages and the prerequisite graph.

## Tracks

Every course has exactly one primary track, and any number of other tracks may recommend it as an elective.

| No. | Track | What it covers |
| --- | --- | --- |
| 01 | Financial Foundations | Market mechanics, conduct, accounting, security analysis, valuation and documented cases |
| 02 | Quantitative Finance & Econometrics | Probability, statistics, econometrics, time series, Bayesian and causal methods, derivatives pricing |
| 03 | Computational & Algorithmic Trading | Python and C/C++, simulators, microstructure, execution algorithms, high-performance systems |
| 04 | Quantitative Research & Machine Learning | Strategy research, machine and deep learning, reinforcement learning, alternative data, statistical arbitrage |
| 05 | Portfolio & Risk Engineering | Portfolio optimization, fixed income, FX, commodities, derivatives and institutional risk |
| 06 | Digital Assets & Cryptoeconomics | Cryptography, blockchains, tokens, DeFi and AMMs |
| 07 | Quantitative Research Practicum | Data hygiene, research methodology, reproducibility, validation, reporting and the final evaluation |

Each course carries `academic_track`, `academic_track_number`, `academic_track_title`, `elective_in_tracks` and `career_paths` in `curriculum.json`. Its page shows its track, linked to `/specializations`.

## Career paths

A path names only its **goal courses**. Its course list is computed as follows:
- the goals, plus all their hard prerequisites, transitively;
- for each any-of set, the option that adds the fewest new courses (a goal or an already-needed course adds none);
- everything ordered by the global teaching sequence.

A path can therefore never ask for a course before its prerequisites. As courses are integrated (the specialist courses 36–43, for example), every path that names them grows automatically.

| Path | Goals |
| --- | --- |
| Software engineer to quant developer | Simulator and lab workshops, microstructure, HPC trading systems, algorithm evaluation |
| Quantitative researcher | Bayesian, advanced time series, causal inference, deep learning, statistical arbitrage II, reproducibility, algorithm evaluation |
| Portfolio and risk analyst | Intelligent investor, valuation under uncertainty, fixed income, derivatives, portfolio optimization, risk engineering, FX, commodities |
| Systematic trader | Simulator workshop, news to markets, microstructure, RL trading agents, algorithm evaluation |

The goals of courses not yet in the catalogue are ignored until those courses are integrated.

## Progression

The `/specializations` page shows each path with each course's standing (`features/learning/model/academic.ts`), taken from the same course progress the curriculum shows (every lesson and exam done):
- **Complete:** the course is done.
- **Open:** its hard prerequisites and one option of each any-of set are done.
- **Needs prerequisites:** neither of the above.

The page also links the next open course.

## Tests

- `backend/tests/test_academic_tracks.py` checks that the tracks partition the catalogue, and that every path is in prerequisite order and contains only its goals and what they need.
- `frontend/src/features/learning/model/academic.test.ts` checks standing and path progress.
