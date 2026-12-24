"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 43.1-43.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_research_reproducibility.py."""

LESSONS = [
    {
        "id": '43.1',
        "part": 1,
        "title": 'Research governance, pre-registration and the minimum Bayes factor',
        "objective": 'Write a pre-analysis plan that fixes the hypothesis, data, trial family and decision rule before results exist, and bound the posterior probability of the null from a reported t-statistic with the minimum Bayes factor.',
        "principle": r"""Lesson 3.28 counted a family of research attempts and corrected p-values for it, Lesson 4.30 asked for the whole trial count, and Lesson 10.1 wrote an evaluation contract before the final result. This course assumes all three and asks a sharper question: what makes a quantitative claim auditable by someone who did not produce it? The answer starts before any data are touched, with governance: who decides what is tested, when that decision is fixed, and what record proves it.

**Confirmatory and exploratory research.** An exploratory analysis searches: it varies the signal, the universe, the dates and the metric until something looks interesting. A confirmatory analysis tests one claim that was fixed before the outcome data were seen. Both are legitimate, but only the second supports a p-value at face value, because the sampling distribution behind a p-value assumes the test was chosen independently of the data. Nosek et al. (2018) frame the difference as prediction versus postdiction: an analysis chosen after the outcome was seen cannot be scored as a prediction, however it is presented.

**A pre-analysis plan** is the written commitment that turns a search into a test. For a trading claim it fixes, before results exist:
- the hypothesis in a falsifiable form: a sign and a minimum effect, not "the signal works";
- the universe and its point-in-time construction rules;
- the sample dates, including the reason for the start date;
- the primary metric and how it is computed, net of which costs;
- the trial family: every configuration that will be tried, so the multiple-testing correction is known in advance;
- the decision rule: the threshold that leads to accept, reject or inconclusive;
- the stop rule: when the search ends, so the analyst cannot keep adding variants until one passes.

Amendments are allowed, but they are appended with a date and a reason, never written over the original. A plan that changed silently is worse than no plan, because it borrows credibility it did not earn.

**Why a p-value is not the probability of the null.** A p-value is $P(\text{data at least this extreme}\mid H_0)$. A decision needs $P(H_0\mid\text{data})$, and Bayes' rule links the two through the prior odds:
$$\frac{P(H_0\mid\text{data})}{P(H_1\mid\text{data})}=\frac{P(H_0)}{P(H_1)}\times BF_{01},$$
where the Bayes factor $BF_{01}$ is the likelihood of the data under the null divided by its likelihood under the alternative. Suppose the test statistic is approximately normal, $t\sim N(\mu,1)$, with $H_0:\mu=0$. For a point alternative $\mu$, $BF_{01}(\mu)=\varphi(t)/\varphi(t-\mu)=\exp\!\big(-t^2/2+(t-\mu)^2/2\big)$. This is smallest at $\mu=t$, the alternative that fits the data best, so for every alternative
$$BF_{01}\ \ge\ \text{MBF}=e^{-t^2/2}.$$
Harvey (2017) uses this minimum Bayes factor (MBF) to translate a reported t-statistic into a statement about the null. Because no alternative can favour $H_1$ more than the MBF does, putting it into Bayes' rule gives a **lower bound** on $P(H_0\mid\text{data})$, not an estimate. The bound depends on the prior odds, and the prior odds are the honest place to state what the reader believes about a class of claims: a desk that has watched many published anomalies fade (Lesson 43.7) should not start from even odds.

**Assumptions.** The bound needs an approximately normal statistic with unit variance, a point null, and prior odds stated before the result is read. A t-statistic computed after a search is not the statistic of a single pre-chosen test, so the bound inherits every problem the search created. Harvey, Liu and Zhu (2016) reached a related conclusion from the multiple-testing side: given how many factors have been tried, they argue that a new factor needs a t-statistic above 3.0 rather than 2.0.""",
        "case": r"""Kestrel Research published *Harbor Momentum–Quality* (HMQ), a fictional monthly long-only stock-selection strategy that claims an annual Sharpe ratio of 1.8 over 2010–2021. Cedar Capital's review desk is auditing the claim. This course reveals one planted defect per lesson and checks all six in the capstone, Lesson 43.9. Cedar starts with governance: before reading Kestrel's results, it writes down prior odds of 4 to 1 in favour of the null for published claims of this type, a prior probability of 0.8.

**Step 1: what a t-statistic of 2 says.** The minimum Bayes factor is $e^{-2^2/2}=e^{-2}=0.1353$. The posterior odds of the null are at least 4 × 0.1353 = 0.5413, so $P(H_0\mid\text{data})\ge 0.5413/1.5413=0.3512$. The two-sided p-value is 0.0455. A reader who treats the p-value as the probability that the result is a fluke quotes a figure that the lower bound alone exceeds by a factor of 7.72.

**Step 2: a t-statistic of 3.** The MBF is $e^{-4.5}=0.0111$, the posterior odds are at least 0.0444, and $P(H_0\mid\text{data})\ge0.0425$, against a two-sided p-value of 0.0027.

**Step 3: the hurdle implied by the prior.** For the posterior probability of the null to be at most 5%, the posterior odds must be at most 0.05/0.95 = 0.0526, so the MBF must be at most 0.0526/4 = 0.0132 and $t\ge\sqrt{-2\ln 0.0132}=2.943$, a two-sided p-value of 0.0033. At Cedar's prior, a t-statistic of about 3, not 2, is the minimum for even the lower bound on $P(H_0\mid\text{data})$ to fall to 5%, and only if the test was chosen before the data were seen. Every figure here is a lower bound: a realistic alternative gives a larger Bayes factor and a larger posterior probability of the null.

**Evidence.** The posterior bounds are theoretical: they follow from the minimum Bayes factor of a normal test statistic. The HMQ returns in Step 4 are synthetic.

**Step 4: the start date, planted defect (e).** Kestrel's working-paper draft, which Cedar obtained, lists HMQ's annual returns for 2008–2013, starting two years before the published sample begins: −4%, 2%, 16%, 11%, 14% and 9%. This is a separate extract, used only to study the start date. The ratio of the mean annual return to its sample standard deviation through 2013 is:
- from 2008, six years: mean 8.00%, standard deviation 7.62%, ratio 1.05;
- from 2009, five years: mean 10.40%, standard deviation 5.41%, ratio 1.92;
- from 2010, four years: mean 12.50%, standard deviation 3.11%, ratio 4.02.

The draft says Kestrel adopted a strategy only if this early-sample ratio reached 2.0. Only the 2010 start passes, and 2010 is the start the paper reports. The ratio uses four to six annual points, so it is not comparable with the claimed Sharpe of 1.8, and four observations cannot pin it down: dropping two bad years almost quadrupled it. A start date picked after the returns were seen is a hidden trial that no p-value counts.""",
        "workflow": r"""**Write the plan as a file and fingerprint it.** Keep the pre-analysis plan as a plain-text file under version control, and record its SHA-256 digest where a third party can see it before the results exist:

```python
import hashlib
from pathlib import Path

plan = Path("hmq_pre_analysis_plan.md")
digest = hashlib.sha256(plan.read_bytes()).hexdigest()
print(digest)   # quote this digest in the registered hypothesis and in the report
```

A later reader recomputes the digest from the archived file. If it matches, the plan is the one that was fixed; if not, something changed.

**Bound the posterior from a reported statistic.** The minimum Bayes factor and the posterior bound take a few lines of numpy and scipy:

```python
import numpy as np
from scipy import stats

t = np.array([2.0, 3.0])
mbf = np.exp(-t**2 / 2)                       # minimum Bayes factor, null over alternative
prior_odds = 4.0                              # 4 to 1 in favour of the null
p_null_min = prior_odds * mbf / (1 + prior_odds * mbf)
p_two_sided = 2 * stats.norm.sf(t)
hurdle = np.sqrt(-2 * np.log((0.05 / 0.95) / prior_odds))   # t at which the bound is 5%
```

**What Quanta's registry records.** At `/research`, a hypothesis of 12 to 2,000 characters is stamped with the time it was registered. It can be rewritten, and is re-stamped, until the experiment's first run completes; after that a different hypothesis is refused, so a claim cannot be refitted to its result. From then on, each change to the title, specification, strategy version or notebook writes an audited edit row with the changed fields and their values before and after; a specification is recorded by its SHA-256. That is useful, but it is weaker than external pre-registration in three ways: the author controls the timestamp until the first run completes; exploratory runs made elsewhere before registration leave no trace; and nothing records whether the data had already been seen. Treat the lock as one piece of evidence and keep the dated, fingerprinted plan file as the primary record. Arnott, Harvey and Markowitz (2019) set out a backtesting protocol in the same spirit, which starts from an economic motivation stated before any test is run.

**Diagnostics.**
- Compare the reported sample, metric and universe with the plan. Every difference needs a dated amendment.
- Count the trials the plan declared and the trials the log shows. A gap is undisclosed search.
- Ask for the earliest feasible start date and the reason the reported one differs.
- Recompute the posterior bound at the reader's prior, not the author's.

**When the model fails.** A plan protects nothing if it is written after a peek. HMQ's start date shows how. At Kestrel's own rule of a ratio of at least 2.0, the 2008 start (1.05) and the 2009 start (1.92) fail and only 2010 (4.02) passes. Had the plan been written after the 2008–2013 returns were seen, it would still look like a plan, dated and fingerprinted, and it would fix the 2010 start. The registry cannot catch this either: its lock applies only after the first completed run, so a researcher who studied the returns elsewhere can register a hypothesis that already fits them. The minimum Bayes factor fails in the same situation, because its t-statistic is no longer the statistic of a single pre-chosen test. The remedy is procedural, not statistical: fix the start date by a rule that does not use returns, such as the first month with complete point-in-time data, and report the result from every feasible start.

**What to report.** The plan's digest and date, every amendment, the trial family declared and the one used, the prior odds behind any posterior bound, and results from every feasible start date.""",
        "formula": '\\frac{P(H_0\\mid\\text{data})}{P(H_1\\mid\\text{data})}=\\frac{P(H_0)}{P(H_1)}\\,BF_{01},\\qquad BF_{01}\\ \\ge\\ \\text{MBF}=e^{-t^2/2},\\qquad P(H_0\\mid\\text{data})\\ \\ge\\ \\frac{\\text{odds}_0\\,\\text{MBF}}{1+\\text{odds}_0\\,\\text{MBF}}',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

# Cedar's prior: odds of 4 to 1 in favour of the null for published claims of this type.
prior_odds = 4.0

def bound(t):
    mbf = exp(-t * t / 2)
    odds = prior_odds * mbf
    return [mbf, odds, odds / (1 + odds)]

for t in [2.0, 3.0]:
    b = bound(t)
    p = 2 * (1 - phi(t))
    print(f"Minimum Bayes factor at t = {t:.0f}:", f"{b[0]:.4f}")
    print(f"Posterior odds of the null at least, t = {t:.0f}:", f"{b[1]:.4f}")
    print(f"Lower bound on P(null | data) at t = {t:.0f}:", f"{b[2]:.4f}")
    print(f"Two-sided p-value at t = {t:.0f}:", f"{p:.4f}")

b2 = bound(2.0)
print("Bound over p-value at t = 2:", f"{b2[2] / (2 * (1 - phi(2.0))):.2f}")

# The t-statistic at which the lower bound on P(null | data) falls to 5 percent.
target_odds = 0.05 / 0.95
mbf_needed = target_odds / prior_odds
hurdle = sqrt(-2 * log(mbf_needed))
print("Posterior odds allowed:", f"{target_odds:.4f}")
print("Largest MBF allowed:", f"{mbf_needed:.4f}")
print("t-statistic hurdle:", f"{hurdle:.3f}")
print("Two-sided p-value at the hurdle:", f"{2 * (1 - phi(hurdle)):.4f}")

# Planted defect (e): the start date. Annual returns 2008-2013 from Kestrel's draft (percent).
annual = [-4.0, 2.0, 16.0, 11.0, 14.0, 9.0]

def summary(xs):
    n = len(xs)
    m = sum(xs) / n
    ss = 0.0
    for x in xs:
        ss += (x - m) ** 2
    sd = sqrt(ss / (n - 1))
    return [m, sd, m / sd]

for s in range(3):
    st = summary(annual[s:6])
    print(f"Start {2008 + s} mean percent:", f"{st[0]:.2f}")
    print(f"Start {2008 + s} standard deviation percent:", f"{st[1]:.2f}")
    print(f"Start {2008 + s} ratio:", f"{st[2]:.2f}")
    if st[2] >= 2.0:
        print(f"Start {2008 + s} passes the 2.0 rule")
    else:
        print(f"Start {2008 + s} fails the 2.0 rule")""",
        "expected": None,
        "task": "A colleague on Cedar's desk holds a more sceptical prior: odds of 9 to 1 in favour of the null for published anomaly claims. (1) For reported t-statistics of 2.5 and 3.5 from single pre-chosen tests, compute the minimum Bayes factor, the lower bound on the posterior probability of the null and the two-sided p-value. (2) Find the t-statistic at which the bound falls to 5%. (3) Another fictional strategy's working-paper draft shows annual returns of −7%, 4%, 13%, 9%, 15% and 10% for 2008–2013. Compute the mean, the sample standard deviation and their ratio from each start year 2008, 2009 and 2010 through 2013, and say which starts pass a 2.0 rule. Then explain why the posterior figure is a lower bound rather than an estimate, and which item of a pre-analysis plan would have prevented the start-date choice.",
        "solution": '(1) At t = 2.5 the minimum Bayes factor is exp(−3.125) = 0.0439, the posterior odds of the null are at least 9 × 0.04394 = 0.3954, and the bound is 0.3954/1.3954 = 0.2834, against a two-sided p-value of 0.0124. At t = 3.5 the MBF is exp(−6.125) = 0.0022, the odds are at least 0.0197 and the bound is 0.0193, against a p-value of 0.0005. (2) The posterior odds must be at most 0.05/0.95 = 0.0526, so the MBF must be at most 0.0526/9 = 0.0058 and t ≥ √(−2 ln 0.0058) = 3.207 (two-sided p-value 0.0013). A more sceptical prior raises the hurdle from 2.943 to 3.207. (3) From 2008 the mean is 7.33%, the standard deviation 7.97% and the ratio 0.92; from 2009 they are 10.20%, 4.21% and 2.42; from 2010 they are 11.75%, 2.75% and 4.27. The 2009 and 2010 starts pass a 2.0 rule and the 2008 start fails, so the rule would accept the strategy only if the first year is dropped. The posterior figure is a lower bound because the MBF uses the single alternative that fits the data best (μ equal to the observed t); any other alternative, or a prior spread over alternatives, gives a larger Bayes factor and so a larger posterior probability of the null. The plan item that prevents the start-date choice is the sample-dates entry with its reason: a start fixed by a rule that does not use returns, such as the first month with complete point-in-time data, written and fingerprinted before the returns are seen, with results reported from every feasible start.',
        "questions": [
            ('A single pre-chosen test reports t = 2.5. Your prior odds are 3 to 1 in favour of the null. Using the minimum Bayes factor exp(−t²/2), what is the lower bound on the posterior probability of the null?', '0.116', '0.132', '0.012', 'The MBF is exp(−2.5²/2) = exp(−3.125) = 0.0439. The posterior odds are at least 3 × 0.0439 = 0.1318, so the probability is at least 0.1318/1.1318 = 0.116. The figure 0.132 stops at the odds and never converts them to a probability. The figure 0.012 is the two-sided p-value, which is P(data at least this extreme | null), not P(null | data).'),
            ("On Quanta's research registry, what does the hypothesis lock guarantee?", 'Once the first run completes, the stored hypothesis cannot be changed', 'The hypothesis was written before the researcher had seen any of the data', 'The trial count is frozen at its value on the day the hypothesis was written', 'The registry stamps the hypothesis when it is registered and re-stamps every rewrite until the first run completes; after that a different hypothesis is refused. It cannot know what the researcher saw before registering, so it does not prove the hypothesis came before the data. The trial count is frozen with each run when the run is queued, not when the hypothesis is written.'),
            ('A desk sets prior odds of 9 to 1 in favour of the null. Using the minimum Bayes factor exp(−t²/2), what t-statistic from a single pre-chosen test brings the lower bound on P(null | data) down to 10%?', '2.96', '3.00', '2.10', 'The posterior odds must be at most 0.10/0.90 = 0.1111, so the MBF must be at most 0.1111/9 = 0.012346 and t = √(−2 ln 0.012346) = √8.789 = 2.96. The answer 3.00 divides the probability 0.10 by 9 without first turning it into odds (√(−2 ln 0.01111) = 3.00). The answer 2.10 ignores the prior odds and sets the MBF itself to 0.1111.'),
            ("A team's pre-analysis plan fixes the universe, the sample dates, the primary metric and the decision rule, but has no trial family and no stop rule. Which practice does the plan still allow?", 'Adding variants after each failure until one of them clears the rule', 'Moving the start date after looking at how the early years had performed', 'Reporting gross returns once the net returns turn out to be too weak', 'The plan fixes dates and the metric, so moving the start date or switching from net to gross would each break a written commitment that an auditor can check. With no declared trial family and no stop rule, nothing limits how many variants are tried, so the analyst can keep searching until one passes, and the multiple-testing correction cannot be known in advance.'),
        ],
        "references": [
            ('Nosek et al. 2018 · The preregistration revolution', 'https://doi.org/10.1073/pnas.1708274114'),
            ('Harvey 2017 · Presidential Address: The Scientific Outlook in Financial Economics', 'https://doi.org/10.1111/jofi.12530'),
            ('Harvey, Liu & Zhu 2016 · … and the Cross-Section of Expected Returns', 'https://doi.org/10.1093/rfs/hhv059'),
            ('Arnott, Harvey & Markowitz 2019 · A Backtesting Protocol in the Era of Machine Learning', 'https://doi.org/10.3905/jfds.2019.1.064'),
        ],
        "terms": [
            ('Pre-analysis plan', 'A dated, written commitment to the hypothesis, data, metric, trial family, decision rule and stop rule, made before the outcome data are seen. Changes are appended as dated amendments, never written over the original.'),
            ('Minimum Bayes factor', "For a normal test statistic t, the smallest possible ratio of the data's likelihood under the null to its likelihood under any alternative, exp(−t²/2). Combined with prior odds it gives a lower bound on the posterior probability of the null."),
            ('Confirmatory analysis', 'A test of one claim fixed before the outcome data were seen, as opposed to an exploratory search across variants. Only a confirmatory test supports a p-value at face value.'),
        ],
    },
    {
        "id": '43.2',
        "part": 1,
        "title": 'Experiment registries, provenance and reproducible environments',
        "objective": 'Fingerprint every input of a backtest, record seeds with their generator and library version, judge a reproduction as identical, equivalent or different, and explain why an identical rerun can still be wrong.',
        "principle": r"""Lesson 4.8 recorded an experiment manifest so that another person could rerun a backtest, and Lesson 10.2 exported results with their provenance. This lesson makes the vocabulary exact, because an audit turns on it.

**Reproducible is not the same as replicable.** The National Academies (2019) define reproducibility as obtaining consistent results from the same input data, computational steps, methods, code and conditions of analysis, and replicability as obtaining consistent results across studies that answer the same question with their own data. A reproduction checks the computation; a replication checks the claim. A strategy can be perfectly reproducible and still fail to replicate, and an audit needs both.

**Provenance as a graph.** The W3C PROV data model describes how a result came about with three kinds of node. An *entity* is a thing: a dataset version, a strategy source file, a configuration, a results document. An *activity* is something that happened over time, such as a run, which *used* some entities and *generated* others. An *agent* is the analyst or the software responsible, with which the activity *was associated*. A results document *was derived from* the dataset version through the run. Writing a backtest this way forces the first question an auditor asks: which exact entities did this activity use?

**Fingerprints.** A fingerprint is a cryptographic digest, such as SHA-256, of an entity's canonical bytes. Two properties matter: changing one bit of the input changes the digest unpredictably, and two different inputs essentially never share a digest. Structured inputs need canonical bytes, with keys in sorted order, fixed separators, a fixed encoding and no values such as NaN whose text form is ambiguous. Otherwise one configuration serialized twice gives two digests. A run can be reproduced from its record only if every input is fingerprinted: data, code, configuration, engine and environment, plus the seeds.

**Why a toy hash is not a fingerprint.** If a hash has $M$ equally likely values, the chance that $n$ inputs contain at least one collision is about
$$p\approx 1-\exp\!\Big(-\frac{n(n-1)}{2M}\Big),$$
the birthday bound: there are $n(n-1)/2$ pairs, each colliding with probability $M^{-1}$. A hash with about two billion values is safe for forty configurations and likely to collide among a hundred thousand. SHA-256 has $M=2^{256}$ values, which makes collisions negligible at any count a research group will ever produce.

**Seeds and streams.** A seed fixes a pseudo-random stream only together with the algorithm that turns the seed into numbers. NumPy's compatibility policy promises the same stream only for the same bit generator and seed, the same sequence of calls with the same arguments, and the same NumPy build, environment and machine. It allows `Generator` and `default_rng` to change their algorithms in feature releases, allows `default_rng` to change its default bit generator, and warns that five calls of `rng.random()` need not equal one call of `rng.random(5)`. Record the bit generator, the seed and the library version, not the seed alone.

**Floating-point order.** Floating-point addition is not associative: $(0.1+0.2)+0.3$ and $(0.3+0.2)+0.1$ differ in the last bit. A parallel reduction, a different linear-algebra library or a reordered loop can change the last digits of a Sharpe ratio without changing its meaning. A reproduction check therefore needs two verdicts: outputs that are bit-identical, and outputs that agree within a stated relative tolerance. Sandve et al. (2013) list the habits that make this possible, among them recording random seeds, archiving the exact versions of the programs used and avoiding manual steps on data.""",
        "case": r"""Cedar asks Kestrel for the registry export of the HMQ run behind the paper. This lesson rebuilds the parts of a fingerprint by hand, with a toy polynomial hash standing in for SHA-256, because the worksheet has no hashing library.

**Evidence.** Every number below comes from a synthetic experiment: a toy hash, a twelve-month extract of HMQ returns and a linear congruential random stream.

**Step 1: a configuration's fingerprint.** HMQ's configuration, in sorted-key order, is cost 0 bp, cut-off 20%, lookback 12 months, start January 2010 and a universe of 60 names. The toy hash of that list is 476485772. Changing only the lookback to 6 months gives 476089478. Writing the same five values with two fields swapped gives 1487056052. The last case is why canonical order matters: the configuration did not change, but its digest did, so a comparison would report a change that never happened.

**Step 2: the toy hash would not survive an audit.** With $M=2{,}147{,}483{,}647$ possible values, the birthday bound gives a collision chance of 0.36 per million among HMQ's 40 configurations, but 0.9025 among 100,000 configurations, a size that a large archive of runs reaches. A collision there would make two different runs look the same.

**Step 3: summation order.** Summed left to right, 0.1, 0.2 and 0.3 give 0.60000000000000009; summed right to left, they give 0.59999999999999998. The two are not equal, so their digests differ, but the relative gap is 1.85 × 10⁻¹⁶. If such a gap appears in a headline metric, and every differing headline metric is a number on both sides with a relative gap of at most 10⁻⁹, Quanta's rule calls the rerun `equivalent`: not `identical`, and not `different`.

**Step 4: a seed without its algorithm.** Kestrel's paper reports a bootstrap p-value of 0.0299 for HMQ's mean return over a twelve-month extract, from 200 resamples with seed 4343. The extract has a mean of 0.5000% a month, a t-statistic of 1.725 and a normal one-sided p-value of 0.0423. The toy test resamples the twelve months with replacement and counts centred means at least as large as the observed mean. With Kestrel's generator A and seed 4343, Cedar gets 0.0299. With seed 4344 it gets 0.0348, and with a second generator, B, and the same seed 4343, it also gets 0.0348. None of the three is wrong: the Monte Carlo standard error of a p-value near 0.05 with 200 resamples is 0.0154, larger than the gaps. But only a record that names the generator reproduces the published figure, and a rule at the 3% level would pass one run and fail the other two. The bootstrap figures sit below the normal p-value mainly because a bootstrap's spread uses the plug-in variance, which divides by 12 rather than 11: that raises the statistic from 1.725 to 1.802, a normal p-value of 0.0358. With only twelve months, Student's t with 11 degrees of freedom is the better reference, and it gives 0.0562, so even the normal 0.0423 understates the uncertainty.

**Step 5: the trial count, planted defect (a).** The export lists 40 configurations under the strategy name "HMQ", one of which the paper reports. A new run of 4 new configurations under the same name is counted as 44 trials; under a new name it is counted as 4. Lesson 43.4 turns the count into a hurdle: by its approximation, the expected best Sharpe ratio from luck falls from about 2.227 to 1.052 trial standard deviations when 44 becomes 4.""",
        "workflow": r"""**Tools.** Fingerprint canonical JSON with `hashlib`, and record the environment beside it:

```python
import hashlib, json, platform, sys
import numpy as np

config = {"universe": 60, "lookback_months": 12, "cutoff_pct": 20, "cost_bp": 0, "start": "2010-01"}
canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
config_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

environment = {"python": sys.version, "implementation": platform.python_implementation(),
               "numpy": np.__version__, "platform": platform.platform(), "machine": platform.machine()}
rng = np.random.Generator(np.random.PCG64(4343))   # name the bit generator, not only the seed
```

Pin package versions with a lockfile or `pip freeze > requirements.txt`. Where a sum must not depend on its order, use `math.fsum`, which returns the correctly rounded sum: `math.fsum([0.1, 0.2, 0.3])` and `math.fsum([0.3, 0.2, 0.1])` both return 0.6.

**What Quanta records.** Each run at `/research` stores SHA-256 digests of the exact bars used, the dataset version, the strategy source, the configuration (dataset settings, grid, costs and validation settings, over canonical JSON), the engine's source files, the environment (the Python version and implementation, the NumPy version, and the operating system and machine, and only these four) and the whole results document. It records the dataset seed, the random-timing seed taken from the specification's digest and the alternative-path seeds. **Reproduce** replays a run on the dataset version it read; **Re-run on current data** uses today's data. Both compare seven inputs and give a verdict: `identical` when the result digests match; `equivalent` when the digests differ, at least one headline metric differs, and every differing headline metric is a number on both sides with a relative difference of at most 10⁻⁹; and `different` otherwise, which includes outputs that differ only outside the headline metrics. The trial count is the number of distinct configurations the owner has tried under the same strategy name, in completed runs and in studies; renaming the strategy starts a new count, and deleting an experiment removes its trials.

**Diagnostics.**
- When a verdict is `different`, read the list of changed inputs first. An unchanged list with a changed result means hidden nondeterminism: unseeded randomness, threads or an unordered reduction.
- Rerun twice in the same environment before blaming the environment.
- Keep the raw data behind every figure and make no manual edits to data files, so that each digest leads to a file someone can open.

**When the model fails.** A fingerprint proves that a computation repeats, not that its inputs were right. Kestrel's dataset version already holds restated fundamentals in place of the values first published, and it leaves out the names that were delisted: planted defects (b) and (c), which Lesson 43.6 examines. Reproduce reads exactly those bytes. The dataset, strategy, configuration, engine and environment digests all match, the result digest matches, and the verdict is `identical`: the claimed Sharpe ratio of 1.8 comes back to the last bit, wrong in the same way every time. The trial count can be emptied just as quietly. Under the name "HMQ", a new grid of 4 configurations is counted as 44 trials; renamed, it is counted as 4, and the expected best Sharpe ratio from luck falls from about 2.227 to 1.052 trial standard deviations. Nothing in the fingerprints flags the rename. An auditor must therefore ask for every strategy name the author used, and must rebuild the data independently, as Lesson 43.5 does.

**What to report.** Every digest with what it covers, the seeds with their generator and library version, the lockfile, the verdict of an independent reproduction with any changed inputs, and the trial count with every strategy name searched.""",
        "formula": 'p_{\\text{collision}}\\approx 1-\\exp\\!\\Big(-\\frac{n(n-1)}{2M}\\Big),\\qquad \\text{equivalent}\\iff D\\neq\\varnothing\\ \\text{and}\\ \\max_{k\\in D}\\frac{|a_k-b_k|}{\\max(|a_k|,|b_k|,10^{-12})}\\le 10^{-9},\\quad D=\\{\\text{headline metrics that differ}\\}',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt, pi

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def phi_inv(p):
    lo = -10.0
    hi = 10.0
    for i in range(60):
        mid = (lo + hi) / 2
        if phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

# A toy polynomial hash over integers. It is NOT a cryptographic digest.
M = 2147483647

def toy_hash(values):
    h = 0
    for v in values:
        h = (h * 257 + v + 1) % M
    return h

# HMQ configuration in canonical (sorted-key) order:
# cost_bp, cutoff_pct, lookback_months, start_yyyymm, universe
base = [0, 20, 12, 201001, 60]
changed = [0, 20, 6, 201001, 60]
swapped = [20, 0, 12, 201001, 60]
print("Toy hash, base configuration:", toy_hash(base))
print("Toy hash, lookback changed to 6:", toy_hash(changed))
print("Toy hash, two fields swapped:", toy_hash(swapped))

def collision(n):
    pairs = n * (n - 1) / 2
    return 1 - exp(-pairs / M)

print("Collision chance per million, 40 configurations:", f"{collision(40) * 1e6:.2f}")
print("Collision chance, 100,000 configurations:", f"{collision(100000):.4f}")

# Floating-point order.
a = (0.1 + 0.2) + 0.3
b = (0.3 + 0.2) + 0.1
gap = abs(a - b) / max(abs(a), abs(b))
print("Left-to-right sum:", f"{a:.17f}")
print("Right-to-left sum:", f"{b:.17f}")
print("Exactly equal:", a == b)
print("Relative gap in units of 1e-16:", f"{gap * 1e16:.2f}")
if a == b:
    print("Verdict: identical")
else:
    if gap <= 1e-9:
        print("Verdict: equivalent")
    else:
        print("Verdict: different")

# A seed without its algorithm: a toy bootstrap p-value for a mean above zero.
r = [1.20, -0.40, 0.85, 2.10, -1.30, 0.55, 0.95, -0.20, 1.60, 0.30, -0.75, 1.10]
n = 12
mean_r = sum(r) / n
ss = 0.0
for x in r:
    ss += (x - mean_r) ** 2
sd_r = sqrt(ss / (n - 1))
t_stat = mean_r / (sd_r / sqrt(n))
print("Mean monthly return percent:", f"{mean_r:.4f}")
print("t-statistic:", f"{t_stat:.3f}")
print("Normal one-sided p-value:", f"{1 - phi(t_stat):.4f}")

# Why a bootstrap sits lower: its spread uses the plug-in variance (divide by n, not n - 1).
z_plug = mean_r / (sqrt(ss / n) / sqrt(n))
print("z with the plug-in variance:", f"{z_plug:.3f}")
print("Normal one-sided p-value, plug-in variance:", f"{1 - phi(z_plug):.4f}")

def gamma_half(k):
    # Gamma(k / 2) for a positive integer k
    g = 1.0
    if k % 2 == 0:
        for j in range(1, k // 2):
            g = g * j
        return g
    g = sqrt(pi)
    for j in range(k // 2):
        g = g * (j + 0.5)
    return g

def t_upper(x, nu):
    # P(T > x) for Student's t with nu degrees of freedom and x >= 0, by Simpson's rule on [0, x]
    c = gamma_half(nu + 1) / (sqrt(nu * pi) * gamma_half(nu))
    steps = 200
    h = x / steps
    acc = 0.0
    for i in range(steps + 1):
        u = i * h
        w = 2.0
        if i % 2 == 1:
            w = 4.0
        if i == 0:
            w = 1.0
        if i == steps:
            w = 1.0
        acc += w * c * exp(-(nu + 1) / 2 * log(1 + u * u / nu))
    return 0.5 - acc * h / 3

print("Student t one-sided p-value, 11 degrees of freedom:", f"{t_upper(t_stat, 11):.4f}")

def boot_p(mult, inc, seed, B):
    state = seed
    count = 0
    for b in range(B):
        s = 0.0
        for k in range(n):
            state = (mult * state + inc) % 2147483648
            j = (state * n) // 2147483648
            s += r[j]
        if s / n - mean_r >= mean_r:
            count += 1
    return (1 + count) / (B + 1)

B = 200
print("Bootstrap p, generator A, seed 4343:", f"{boot_p(1103515245, 12345, 4343, B):.4f}")
print("Bootstrap p, generator A, seed 4344:", f"{boot_p(1103515245, 12345, 4344, B):.4f}")
print("Bootstrap p, generator B, seed 4343:", f"{boot_p(1664525, 1013904223, 4343, B):.4f}")
print("Monte Carlo standard error at p = 0.05:", f"{sqrt(0.05 * 0.95 / B):.4f}")

# Planted defect (a): the trial count under a strategy name.
g = 0.5772156649015329

def emax(N):
    return (1 - g) * phi_inv(1 - 1 / N) + g * phi_inv(1 - 1 / (N * exp(1)))

print("Trials counted, same name:", 40 + 4)
print("Trials counted, renamed:", 4)
print("Expected best of 44, trial sd units:", f"{emax(44):.3f}")
print("Expected best of 4, trial sd units:", f"{emax(4):.3f}")""",
        "expected": None,
        "task": 'Rework the lesson with changed inputs. (1) The configuration becomes cost 25 bp, cut-off 30%, lookback 9 months, start January 2010, universe 60: compute its toy hash, and the hash after changing only the cost to 0 bp. (2) For a toy hash with M = 2,147,483,647 values, compute the birthday collision chance for 10,000 configurations, and the number of configurations at which it first reaches 50%. (3) Rerun the bootstrap on the twelve-month extract with 400 resamples for generator A with seeds 4343 and 4344 and generator B with seed 4343, and give the Monte Carlo standard error at p = 0.05 for 400 resamples. (4) Kestrel tried 40 configurations under "HMQ"; a new run adds 12 new configurations: give the trial count under the same name and after a rename, and the expected best Sharpe from luck in trial standard deviations for each. Then explain in three sentences why an identical reproduction of Kestrel\'s files is not evidence that the HMQ claim is right.',
        "solution": "(1) The toy hash of [25, 30, 9, 201001, 60] is 186127583; with only the cost set to 0 it becomes 646033555, so one field changes the digest completely. (2) For 10,000 configurations the chance is 1 − exp(−10,000 × 9,999/(2 × 2,147,483,647)) = 0.0230. It reaches 50% when n(n − 1)/(2M) = ln 2, at n = 54,563 configurations. (3) With 400 resamples the p-values are 0.0274 (generator A, seed 4343), 0.0424 (generator A, seed 4344) and 0.0499 (generator B, seed 4343), and the Monte Carlo standard error at p = 0.05 is √(0.05 × 0.95/400) = 0.0109. Doubling the resamples shrank the error by a factor of √2, but the three runs still disagree, and generator B now sits on the 5% line; only a recorded generator, seed and resample count reproduce a published figure. (4) Under the same name the count is 40 + 12 = 52; after a rename it is 12. By Lesson 43.4's approximation, the expected best Sharpe from luck is about 2.291 trial standard deviations for 52 trials and 1.665 for 12, so the rename removes about a quarter of the hurdle. An identical reproduction shows only that Kestrel's files, code, engine and environment produce the published numbers again. Kestrel's dataset version already contains the restated fundamentals and omits the delisted names, so those defects sit inside the fingerprinted input and come back every time. Whether the claim is right needs an independent rebuild of the data from point-in-time sources and the full trial log, not a rerun.",
        "questions": [
            ('A hash has M = 1,000,000 equally likely values. Using p ≈ 1 − exp(−n(n − 1)/(2M)), what is the chance that 1,000 configurations contain at least one collision?', '0.393', '0.500', '0.001', 'There are 1,000 × 999/2 = 499,500 pairs, so n(n − 1)/(2M) = 0.4995 and p = 1 − exp(−0.4995) = 0.393. The figure 0.500 stops at the expected number of colliding pairs, 0.4995, without converting it to a probability. The figure 0.001 is n/M, which ignores that every pair can collide.'),
            ('After a Quanta research run completed, its imported price file was replaced by a corrected one, and the corrected rows fall inside the bars the run used. What do Reproduce and Re-run on current data report?', 'Reproduce can be identical; the rerun is different, with Dataset changed', 'Both are identical, because the strategy code and settings did not change', 'Both are different, because each one looks the dataset version up again', 'Reproduce pins the dataset version the original run read and verifies its retained bytes, so with the same engine and environment it can be identical. A rerun uses the current file, so its dataset digest changes and, when the bars changed the results, the verdict is different with Dataset among the changed inputs. Only the rerun reads the current file.'),
            ('Two runs of one specification report Sharpe ratios of 1.2345678901 and 1.2345678913, and no other output differs. A verdict is equivalent when the largest relative difference is at most 1e-9. Which verdict applies?', 'Equivalent: the relative gap is 9.7e-10', 'Different: the absolute gap is 1.2e-9', 'Identical: they agree to eight decimals', 'The relative difference is 1.2e-9/1.2345678913 = 9.7e-10, at most 1e-9, so the verdict is equivalent. Comparing the absolute gap, 1.2e-9, with the threshold uses the wrong measure. Identical requires equal result digests, and two different numbers in the results give different digests, however many decimals agree.'),
            ("A colleague reruns a bootstrap with the same default_rng seed after upgrading NumPy from 2.4 to 2.5 and gets a slightly different p-value. Which explanation fits NumPy's compatibility policy?", "Feature releases can change Generator's algorithms, so a seed alone does not fix the stream", "Feature releases keep Generator's streams fixed, so the gap comes from the input data instead", 'default_rng mixes the seed with the clock, so two seeded runs give two different streams', "NumPy's policy allows Generator and default_rng to change their algorithms, and default_rng its default bit generator, in feature releases, so the seed must be recorded with the generator and the library version. The claim that feature releases keep Generator streams fixed reverses the policy, which makes stronger promises only for bit generators and for the frozen legacy RandomState. A seeded default_rng is not mixed with the clock."),
        ],
        "references": [
            ('Sandve et al. 2013 · Ten Simple Rules for Reproducible Computational Research', 'https://doi.org/10.1371/journal.pcbi.1003285'),
            ('National Academies of Sciences, Engineering, and Medicine 2019 · Reproducibility and Replicability in Science', 'https://doi.org/10.17226/25303'),
            ('W3C 2013 · PROV-DM: The PROV Data Model', 'https://www.w3.org/TR/prov-dm/'),
            ('NumPy developers · Random sampling: Compatibility policy', 'https://numpy.org/doc/stable/reference/random/compatibility.html'),
        ],
        "terms": [
            ('Reproducibility', 'Obtaining consistent results from the same data, code, steps and conditions of analysis. It checks the computation; replicability, consistent results from new data on the same question, checks the claim.'),
            ('Provenance', 'The record of which entities, such as data, code and configuration, an activity such as a run used and generated, and which agents were responsible, as in the W3C PROV data model.'),
            ('Stream compatibility', 'The guarantee that the same generator algorithm and seed produce the same pseudo-random numbers. NumPy grants it only under strict conditions, including the same build of the library and the same machine.'),
        ],
    },
    {
        "id": '43.3',
        "part": 1,
        "title": 'Multiple testing in practice: Holm, Benjamini–Hochberg and Romano–Wolf',
        "objective": 'Compute Holm, Benjamini–Hochberg and Romano–Wolf adjusted p-values on one family of strategy variants, explain why the bootstrap step-down method gains power under correlation, and show how an incomplete family defeats every correction.',
        "principle": r"""Lesson 3.28 defined the family-wise error rate and the false discovery rate and applied Bonferroni, Holm and Benjamini–Hochberg to a family of twenty, and Lesson 4.30 showed why dependent trials complicate the count. This lesson computes three corrections on one family, shows why they give different numbers, and adds the one that uses the dependence instead of ignoring it.

**Two error rates.** With $m$ hypotheses of which $m_0$ are true nulls, let $V$ be the number of true nulls rejected and $R$ the number of rejections. The family-wise error rate (FWER) is $P(V\ge1)$; the false discovery rate (FDR) is $E[V/\max(R,1)]$. FWER control suits a decision that rests on one named winner, such as publishing HMQ's headline configuration. FDR control suits a screen whose output is a list for further work, where a known share of false leads is acceptable.

**Holm's step-down rule.** Order the p-values $p_{(1)}\le\dots\le p_{(m)}$ and reject $H_{(1)},H_{(2)},\dots$ while $p_{(i)}\le\alpha/(m-i+1)$, stopping at the first failure. It controls the FWER under any dependence. Suppose some true null is rejected, and let the first true null rejected sit at step $j$. Every hypothesis rejected before it is false, so $j-1\le m-m_0$, and its p-value is at most $\alpha/(m-j+1)\le\alpha/m_0$. A false rejection therefore requires $\min_{i\in I_0}p_i\le\alpha/m_0$, where $I_0$ is the set of true nulls, and by the union bound that has probability at most $m_0\times\alpha/m_0=\alpha$. The adjusted p-value, the smallest level at which a hypothesis is rejected, is $\tilde p_{(i)}=\max_{j\le i}\min\{1,(m-j+1)\,p_{(j)}\}$.

**Benjamini–Hochberg's step-up rule.** Find the largest $k$ with $p_{(k)}\le kq/m$ and reject $H_{(1)},\dots,H_{(k)}$. Benjamini and Hochberg (1995) proved that this controls the FDR at level $q$ for independent tests; Lesson 3.28's research extension noted the conditions under dependence. The adjusted value is $\tilde p_{(i)}=\min_{j\ge i}\min\{1,m\,p_{(j)}/j\}$. BH rejects at least as many hypotheses as Holm at the same level: its threshold $kq/m$ is never below Holm's $q/(m-k+1)$, because their difference has the sign of $(k-1)(m-k)$, which is never negative, and BH steps up from the largest p-value instead of stopping at the first failure.

**Romano–Wolf: let the data price the dependence.** Holm's first step pays for $m$ separate chances, because the union bound assumes nothing about dependence. Variants of one signal are strongly correlated, so their chances overlap. Romano and Wolf (2005) replace the union bound with the distribution of the maximum statistic. Resample the data $B$ times, recompute every statistic and centre it at its observed value, so that the resampled statistics $t^*_{k,b}$ mimic the null. At each step, with $S$ the set of hypotheses not yet rejected, compare the strongest remaining $|t|$ with the $(1-\alpha)$ quantile of $\max_{k\in S}|t^*_{k,b}|$. Correlated statistics have a smaller maximum, so the critical value is lower and power is higher, while the FWER is still controlled asymptotically. Romano and Wolf (2016) give the adjusted p-values: for the hypothesis at step $i$,
$$\tilde p_{(i)}=\max_{j\le i}\ \frac{1+\#\{b:\max_{k\in S_j}|t^*_{k,b}|\ge|t_{(j)}|\}}{B+1},$$
where $S_j$ holds the hypothesis at step $j$ and every weaker one.

**Two cautions.** First, the resampling must preserve the dependence that matters. Draw the same months for every variant, so the cross-correlation survives, and draw blocks of consecutive months when returns are serially dependent, as in Lesson 4.30's block bootstrap. Second, a bootstrap p-value has a resolution of $(B+1)^{-1}$: with $B$ resamples nothing can be smaller than one in $B+1$.""",
        "case": r"""Kestrel's paper reports HMQ's headline configuration and a robustness table of three more variants, four in all. Cedar recomputes their t-statistics on the 36 months 2019–2021, which Kestrel calls its holdout: 3.1, 2.4, 2.0 and 0.7. Under the i.i.d. normal large-sample approximation, a t-statistic is about the annual Sharpe ratio times the square root of the years, so 3.1 on 36 months corresponds to about 3.1/√3 = 1.79, in line with the claim. Kestrel also supplied 20 rows of a joint bootstrap of the four centred t-statistics, resampled by month so that all four variants see the same months.

**Evidence.** All numbers come from a synthetic experiment: invented t-statistics and invented bootstrap rows.

**Step 1: raw p-values.** The two-sided normal p-values are 0.0019, 0.0164, 0.0455 and 0.4839. Three of the four are below 5% before any correction.

**Step 2: Holm.** The factors are 4, 3, 2 and 1, giving 0.0077, 0.0492, 0.0910 and 0.4839, already monotone. At 5% Holm rejects variants 1 and 2, and variant 2 clears the level by less than 0.001.

**Step 3: Benjamini–Hochberg.** The ratios $m\,p_{(j)}/j$ give 0.0077, 0.0328, 0.0607 and 0.4839, monotone from the top. At an FDR of 5%, BH also rejects variants 1 and 2, with more room for variant 2.

**A caution on the reference distribution.** These p-values use the normal approximation. With 36 monthly returns the usual reference is Student's t with 35 degrees of freedom, which gives 0.0038, 0.0218, 0.0533 and 0.4886. Holm then gives 0.0152, 0.0655, 0.1066 and 0.4886, so variant 2 is no longer rejected at 5%, while BH still rejects it at 0.0437. A decision that flips with the reference distribution is fragile, and a report should say so.

**Step 4: Romano–Wolf.** For variant 1, the largest of the four $|t^*|$ values in a row never reaches 3.1 in the 20 rows, so its p-value is (1 + 0)/21 = 0.0476. For variant 2, the largest $|t^*|$ over variants 2 to 4 never reaches 2.4: again 0.0476. For variant 3, the largest over variants 3 and 4 reaches 2.0 once (the last row's 2.3), so its p-value is (1 + 1)/21 = 0.0952. For variant 4, nine rows reach 0.7 in absolute value: 10/21 = 0.4762. The adjusted values are 0.0476, 0.0476, 0.0952 and 0.4762. The decisions match the normal-reference Holm decisions at 5% and at 10%, and the bootstrap needs no reference distribution, but the numbers look worse, and the reason is resolution, not method: with B = 20 the smallest possible p-value is 0.0476.

**Step 5: where Romano–Wolf gains.** The four bootstrap columns have an average pairwise correlation of 0.627. For four standard normal statistics at the 5% level, the first-step critical value of $\max|t|$ is 1.960 when they are perfectly correlated and 2.491 when they are independent; Holm's first step uses 2.498 in every case. At a common correlation of 0.627 the critical value is 2.41, a modest saving for four variants. The saving grows with the family. For 40 trials Holm's first step needs 3.227, while 40 statistics with a common correlation of 0.9, plausible for lookback and cut-off variants of one signal, need only 2.57. Romano–Wolf estimates that critical value from the resampled data instead of assuming a common correlation, so with thousands of resamples it prices whatever dependence the variants actually have.""",
        "workflow": r"""**Tools.** statsmodels implements Holm and BH. Romano–Wolf takes a few lines of numpy on a matrix of resampled statistics:

```python
import numpy as np
from scipy import stats
from statsmodels.stats.multitest import multipletests

t = np.array([3.1, 2.4, 2.0, 0.7])
p = 2 * stats.norm.sf(np.abs(t))
reject_h, p_holm, _, _ = multipletests(p, alpha=0.05, method="holm")
reject_b, p_bh, _, _ = multipletests(p, alpha=0.05, method="fdr_bh")

def romano_wolf(t, tstar):
    # t: (m,) observed statistics; tstar: (B, m) resampled statistics centred at t
    order = np.argsort(-np.abs(t))
    B = tstar.shape[0]
    adj = np.empty(len(t))
    running = 0.0
    for step, k in enumerate(order):
        remaining = order[step:]
        maxes = np.abs(tstar[:, remaining]).max(axis=1)
        running = max(running, (1 + np.sum(maxes >= abs(t[k]))) / (B + 1))
        adj[k] = running
    return adj
```

Build `tstar` by resampling months with the same indices for every variant. For serially dependent returns, resample blocks (a stationary or circular block bootstrap) and report the block length. Use a few thousand resamples, so the resolution of the p-value is far below the level you test at.

**What Quanta does and does not compute.** `/research` corrects for search with the deflated Sharpe ratio and the probability of backtest overfitting (Lesson 43.4), and it counts trials per strategy name. It has no Holm, Benjamini–Hochberg or Romano–Wolf procedure. Compute those in the worksheet or on your own computer, from the trial log and each trial's return series.

**Diagnostics.**
- Define the family before testing: every configuration in the trial log, not only the ones in the paper.
- Report raw and adjusted p-values side by side, with the method and the level.
- For Romano–Wolf, report $B$, the resampling scheme, the block length and the seed.
- Check that the resampled statistics keep the observed correlation between variants. Resampling months separately for each variant destroys the dependence the method relies on.

**When the model fails.** Every correction is only as good as its family. Kestrel's table shows 4 variants, but the trial log Cedar obtained lists 40: planted defect (a). Holm over the 4 shown multiplies the smallest p-value by 4; over the 40 tried, by 40. A p-value of 0.01 becomes 0.04, a pass, or 0.40, a clear fail. For HMQ's top variant, the 36-month normal p-value of 0.0019 becomes 0.0077 over the 4 shown but 0.0774 over the 40 tried, which is no longer significant at 5%. Romano–Wolf could recover some of that power, since a common correlation of 0.9 would lower the 40-trial hurdle from 3.227 to 2.57, below the observed 3.1. It can do so only if Kestrel releases the return series of all 40 trials: a log of parameter values alone supports nothing better than Holm. On the full 144 months, where the claimed Sharpe ratio implies a t-statistic of about 6.24, even 40 trials would not overturn the result, as Lesson 43.4 shows with the deflated Sharpe ratio. The trial count alone does not sink HMQ; the data defects of Lessons 43.6 and 43.7 do.

**What to report.** The family and its size, raw and adjusted p-values under each method used, the resampling scheme and $B$ for Romano–Wolf, and which conclusions change between methods.""",
        "formula": '\\tilde p^{\\,\\text{Holm}}_{(i)}=\\max_{j\\le i}\\min\\{1,(m-j+1)p_{(j)}\\},\\qquad \\tilde p^{\\,\\text{BH}}_{(i)}=\\min_{j\\ge i}\\min\\Big\\{1,\\frac{m\\,p_{(j)}}{j}\\Big\\},\\qquad \\tilde p^{\\,\\text{RW}}_{(i)}=\\max_{j\\le i}\\frac{1+\\#\\{b:\\max_{k\\in S_j}|t^*_{k,b}|\\ge|t_{(j)}|\\}}{B+1}',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt, pi

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def phi_inv(q):
    lo = -10.0
    hi = 10.0
    for i in range(60):
        mid = (lo + hi) / 2
        if phi(mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

# Four HMQ variants on Kestrel's 36-month holdout extract: t-statistics.
t = [3.1, 2.4, 2.0, 0.7]
m = 4
alpha = 0.05

def pval(x):
    return 2 * (1 - phi(abs(x)))

p = [pval(t[0]), pval(t[1]), pval(t[2]), pval(t[3])]

def rank_of(i, vals):
    r = 1
    for j in range(m):
        if vals[j] < vals[i]:
            r += 1
    return r

rp = [rank_of(0, p), rank_of(1, p), rank_of(2, p), rank_of(3, p)]

def holm(i):
    best = 0.0
    for j in range(m):
        if rp[j] <= rp[i]:
            v = min(1.0, (m - rp[j] + 1) * p[j])
            if v > best:
                best = v
    return best

def bh(i):
    best = 1.0
    for j in range(m):
        if rp[j] >= rp[i]:
            v = min(1.0, m * p[j] / rp[j])
            if v < best:
                best = v
    return best

# Joint bootstrap of the four centred t-statistics: 20 rows, resampled by month.
boot = [[0.2, 0.7, 0.0, -0.3], [-2.0, -0.7, -1.1, -1.0], [-0.8, 0.3, 0.4, -0.1], [-0.6, -0.6, -1.0, -0.6],
        [-0.6, 0.0, -0.5, -0.5], [1.5, 0.6, -0.2, 0.8], [-2.1, -1.3, -0.7, -1.1], [0.0, -1.5, -0.2, -0.2],
        [-1.2, 0.5, -1.1, -1.5], [-1.8, -1.2, -1.0, -0.9], [-0.3, -0.8, 0.1, -0.9], [-1.2, 0.2, -0.3, -0.1],
        [0.6, 0.0, -0.1, 0.6], [-0.6, -0.2, -0.4, -1.1], [1.0, -0.2, 0.4, 0.4], [1.3, 0.1, 0.2, 0.4],
        [0.2, 0.7, 0.6, 0.5], [1.0, 2.2, 0.5, 1.1], [0.8, 0.6, 1.5, 0.6], [-1.0, -0.1, -2.3, -1.3]]
B = 20
absneg = [-abs(t[0]), -abs(t[1]), -abs(t[2]), -abs(t[3])]
ra = [rank_of(0, absneg), rank_of(1, absneg), rank_of(2, absneg), rank_of(3, absneg)]

# Step-down: hypothesis i is compared with max |t*| over itself and every weaker hypothesis.
def exceed(i):
    count = 0
    for b in range(B):
        row = boot[b]
        mx = 0.0
        for k in range(m):
            if ra[k] >= ra[i]:
                if abs(row[k]) > mx:
                    mx = abs(row[k])
        if mx >= abs(t[i]):
            count += 1
    return count

cnt = [exceed(0), exceed(1), exceed(2), exceed(3)]

def rw(i):
    best = 0.0
    for j in range(m):
        if ra[j] <= ra[i]:
            v = (1 + cnt[j]) / (B + 1)
            if v > best:
                best = v
    return best

for i in range(m):
    print(f"Variant {i + 1} t = {t[i]:.1f}, two-sided p:", f"{p[i]:.4f}")
for i in range(m):
    print(f"Variant {i + 1} Holm adjusted p:", f"{holm(i):.4f}")
for i in range(m):
    print(f"Variant {i + 1} BH adjusted p:", f"{bh(i):.4f}")
for i in range(m):
    print(f"Variant {i + 1} bootstrap exceedances:", cnt[i])
for i in range(m):
    print(f"Variant {i + 1} Romano-Wolf adjusted p:", f"{rw(i):.4f}")
print("Smallest possible bootstrap p with B = 20:", f"{1 / (B + 1):.4f}")

# The normal reference is an approximation. With 36 monthly returns the usual reference is Student's t(35).
def gamma_half(k):
    # Gamma(k / 2) for a positive integer k
    g = 1.0
    if k % 2 == 0:
        for j in range(1, k // 2):
            g = g * j
        return g
    g = sqrt(pi)
    for j in range(k // 2):
        g = g * (j + 0.5)
    return g

def t_upper(x, nu):
    # P(T > x) for Student's t with nu degrees of freedom and x >= 0, by Simpson's rule on [0, x]
    c = gamma_half(nu + 1) / (sqrt(nu * pi) * gamma_half(nu))
    steps = 200
    h = x / steps
    acc = 0.0
    for i in range(steps + 1):
        u = i * h
        w = 2.0
        if i % 2 == 1:
            w = 4.0
        if i == 0:
            w = 1.0
        if i == steps:
            w = 1.0
        acc += w * c * exp(-(nu + 1) / 2 * log(1 + u * u / nu))
    return 0.5 - acc * h / 3

pt = [2 * t_upper(abs(t[0]), 35), 2 * t_upper(abs(t[1]), 35), 2 * t_upper(abs(t[2]), 35), 2 * t_upper(abs(t[3]), 35)]
rt = [rank_of(0, pt), rank_of(1, pt), rank_of(2, pt), rank_of(3, pt)]

def holm_t(i):
    best = 0.0
    for j in range(m):
        if rt[j] <= rt[i]:
            v = min(1.0, (m - rt[j] + 1) * pt[j])
            if v > best:
                best = v
    return best

def bh_t(i):
    best = 1.0
    for j in range(m):
        if rt[j] >= rt[i]:
            v = min(1.0, m * pt[j] / rt[j])
            if v < best:
                best = v
    return best

for i in range(m):
    print(f"Variant {i + 1} t(35) two-sided p:", f"{pt[i]:.4f}")
for i in range(m):
    print(f"Variant {i + 1} Holm adjusted p, t(35):", f"{holm_t(i):.4f}")
for i in range(m):
    print(f"Variant {i + 1} BH adjusted p, t(35):", f"{bh_t(i):.4f}")

# How correlated are the variants? Average pairwise correlation of the bootstrap columns.
def col_mean(k):
    s = 0.0
    for b in range(B):
        s += boot[b][k]
    return s / B

def corr(j, k):
    mj = col_mean(j)
    mk = col_mean(k)
    sjk = 0.0
    sjj = 0.0
    skk = 0.0
    for b in range(B):
        dj = boot[b][j] - mj
        dk = boot[b][k] - mk
        sjk += dj * dk
        sjj += dj * dj
        skk += dk * dk
    return sjk / sqrt(sjj * skk)

csum = 0.0
for j in range(m):
    for k in range(m):
        if j < k:
            csum += corr(j, k)
rho_hat = csum / 6
print("Average pairwise correlation of the variants:", f"{rho_hat:.3f}")

# First-step critical values for max |t| over k statistics at the 5% level.
def cdf_max(c, rho, k, n):
    a = -5.0
    h = 10.0 / n
    sr = sqrt(rho)
    se = sqrt(1 - rho)
    s = 0.0
    for i in range(n + 1):
        w = a + i * h
        wt = 2.0
        if i % 2 == 1:
            wt = 4.0
        if i == 0:
            wt = 1.0
        if i == n:
            wt = 1.0
        inner = phi((c - sr * w) / se) - phi((-c - sr * w) / se)
        if inner > 0:
            s += wt * 0.3989422804014327 * exp(-0.5 * w * w) * exp(k * log(inner))
    return s * h / 3

def crit_max(rho, k, n):
    lo = 2.0
    hi = 3.0
    for i in range(12):
        mid = (lo + hi) / 2
        if cdf_max(mid, rho, k, n) < 1 - alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

print("Critical value, perfectly correlated:", f"{phi_inv(1 - alpha / 2):.3f}")
print("Critical value, independent, 4 variants:", f"{phi_inv((1 + exp(log(1 - alpha) / m)) / 2):.3f}")
print("Critical value, Bonferroni and Holm first step, 4 variants:", f"{phi_inv(1 - alpha / (2 * m)):.3f}")
print("Critical value, correlation as estimated, 4 variants:", f"{crit_max(rho_hat, 4, 40):.2f}")
print("Critical value, Bonferroni and Holm first step, 40 trials:", f"{phi_inv(1 - alpha / 80):.3f}")
print("Critical value, correlation 0.9, 40 trials:", f"{crit_max(0.9, 40, 60):.2f}")

# Failure: correcting over the 4 variants shown when the log lists 40.
print("Annual Sharpe implied by t = 3.1 over 3 years:", f"{3.1 / sqrt(3):.2f}")
print("t-statistic implied by Sharpe 1.8 over 12 years:", f"{1.8 * sqrt(12):.2f}")
print("Holm factor on the smallest of 4 shown, p = 0.01:", f"{4 * 0.01:.2f}")
print("Holm factor on the smallest of 40 tried, p = 0.01:", f"{40 * 0.01:.2f}")
print("Top variant, Holm over 40 trials:", f"{min(1.0, 40 * p[0]):.4f}")""",
        "expected": None,
        "task": "Kestrel revises its robustness table, and the four variants now have t-statistics of 2.8, 2.5, 1.9 and 0.9 on the same 36 months; the 20 bootstrap rows are unchanged. (1) Compute the two-sided normal p-values and the Holm, Benjamini–Hochberg and Romano–Wolf adjusted p-values, with the bootstrap exceedance count for each variant, and repeat Holm and BH with Student's t(35) p-values. (2) Recompute the first-step critical value for 40 trials with a common correlation of 0.8 instead of 0.9, and compare it with Holm's 3.227. (3) The revised top variant has p = 0.0051: what does Holm give over the 4 variants shown and over the 40 configurations in the trial log? Then say which conclusions differ between the three methods at 5%, and what Cedar must obtain from Kestrel before Romano–Wolf can be run on the full family.",
        "solution": "(1) The p-values are 0.0051, 0.0124, 0.0574 and 0.3681. Holm multiplies by 4, 3, 2 and 1: 0.0204, 0.0373, 0.1149 and 0.3681. BH gives 4 × 0.0051/1 = 0.0204, 4 × 0.0124/2 = 0.0248, 4 × 0.0574/3 = 0.0766 and 4 × 0.3681/4 = 0.3681, monotone from the top. For Romano–Wolf the exceedance counts are 0, 0, 1 and 8: no row's maximum over all four reaches 2.8, none over variants 2 to 4 reaches 2.5, one row over variants 3 and 4 reaches 1.9 (2.3), and eight rows reach 0.9 for variant 4. The adjusted values are 1/21 = 0.0476, 0.0476, 2/21 = 0.0952 and 9/21 = 0.4286. (2) With a common correlation of 0.8 the 40-trial critical value is 2.77: lower correlation means less overlap, so the hurdle rises toward Holm's 3.227 but stays well below it. (3) Holm gives 4 × 0.0051 = 0.0204 over the 4 shown and 40 × 0.0051 = 0.2044 over the 40 tried. With normal p-values, all three methods reject variants 1 and 2 at 5% and keep variants 3 and 4. With Student's t(35) p-values, 0.0083, 0.0173, 0.0657 and 0.3743, Holm gives 0.0330 and 0.0518 for the top two and so keeps variant 2, while BH, at 0.0345, still rejects it: the second rejection depends on the reference distribution. The conclusion depends even more on the family, because over 40 trials the top variant is no longer significant under Holm with either reference. Before Romano–Wolf can be run on the full family, Cedar needs the monthly return series of all 40 configurations, so it can resample the same months for every configuration and recompute all 40 statistics; parameter values alone are not enough.",
        "questions": [
            ('Three hypotheses have p-values 0.004, 0.020 and 0.030. What are their Holm-adjusted p-values, in the same order?', '0.012, 0.040, 0.040', '0.012, 0.060, 0.090', '0.012, 0.030, 0.030', 'Holm multiplies the ordered p-values by 3, 2 and 1: 0.012, 0.040 and 0.030, then enforces monotonicity, so the third becomes max(0.040, 0.030) = 0.040. The answer 0.012, 0.060, 0.090 is Bonferroni, which multiplies every p-value by 3. The answer 0.012, 0.030, 0.030 is Benjamini–Hochberg, which controls the false discovery rate, not the family-wise error rate.'),
            ('Why can Romano–Wolf reject more hypotheses than Holm on a family of highly correlated strategy variants?', 'Its critical value uses the maximum of correlated statistics, which is lower', 'It controls the false discovery rate, which is a weaker error rate than the FWER', 'It divides the level by the number of hypotheses that have not yet been rejected', "Romano–Wolf compares each statistic with a quantile of the resampled maximum over the remaining hypotheses; correlated statistics overlap, so that maximum is smaller than the union bound assumes, and the critical value falls. It still controls the family-wise error rate, asymptotically. Dividing the level by the number of remaining hypotheses is Holm's own rule."),
            ('Five strategy variants have p-values 0.001, 0.012, 0.021, 0.038 and 0.300. How many hypotheses does Benjamini–Hochberg reject at q = 5%?', '4', '2', '1', 'The BH thresholds kq/m are 0.01, 0.02, 0.03, 0.04 and 0.05. The largest k with p(k) ≤ kq/m is k = 4 (0.038 ≤ 0.04), so the four smallest are rejected. Holm rejects 2: 5 × 0.001 = 0.005 and 4 × 0.012 = 0.048 pass, but 3 × 0.021 = 0.063 fails. Bonferroni rejects 1, because only 0.001 is below 0.05/5 = 0.01.'),
            ('Before running Romano–Wolf on ten variants, a colleague resamples months separately for each variant. What does this do to the test?', 'Variants look independent, so the critical value rises and power falls', 'Variants look more alike, so true nulls end up rejected far too often', 'Nothing changes, since the maximum statistic ignores all correlation', "Resampling each variant on its own months makes the resampled statistics independent, so their maximum is as large as for ten unrelated tests and the critical value climbs toward Bonferroni's. The test stays valid but loses the power Romano–Wolf exists to provide; it does not reject true nulls more often. The maximum statistic depends on correlation, and that dependence is the source of its gain."),
        ],
        "references": [
            ('Holm 1979 · A Simple Sequentially Rejective Multiple Test Procedure', 'https://www.jstor.org/stable/4615733'),
            ('Benjamini & Hochberg 1995 · Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing', 'https://doi.org/10.1111/j.2517-6161.1995.tb02031.x'),
            ('Romano & Wolf 2005 · Stepwise Multiple Testing as Formalized Data Snooping', 'https://doi.org/10.1111/j.1468-0262.2005.00615.x'),
            ('Romano & Wolf 2016 · Efficient Computation of Adjusted P-Values for Resampling-Based Stepdown Multiple Testing', 'https://doi.org/10.1016/j.spl.2016.02.012'),
        ],
        "terms": [
            ('Family-wise error rate', 'The probability of rejecting at least one true null hypothesis in a family of tests. Holm and Romano–Wolf control it.'),
            ('False discovery rate', 'The expected share of false rejections among all rejections. Benjamini–Hochberg controls it, and accepts some false leads in exchange for power.'),
            ('Step-down procedure', 'A multiple test that starts with the strongest result and moves down the ranking, removing each rejected hypothesis from the set used for the next comparison, until one fails.'),
        ],
    },
    {
        "id": '43.4',
        "part": 1,
        "title": 'Backtest overfitting at depth: the deflated Sharpe ratio, PBO and CPCV',
        "objective": 'Derive and compute the deflated Sharpe ratio from the expected best of N noise trials, estimate the probability of backtest overfitting by CSCV, count CPCV splits and paths, and state what each measure cannot detect.',
        "principle": r"""Lesson 4.30 named the deflated Sharpe ratio and the probability of backtest overfitting, and Lesson 10.10 kept sampling uncertainty apart from selection bias. This lesson derives both measures, computes them, and separates the second from a cross-validation scheme with a similar name.

**The best of N noise trials.** Suppose a researcher tries $N$ configurations with no skill, so each estimated Sharpe ratio is approximately normal around zero with standard deviation $\sigma$. The largest of $N$ independent standard normals concentrates near $\Phi^{-1}(1-1/N)$, and the extreme-value (Gumbel) limit gives a good approximation to its expectation:
$$E\Big[\max_{n\le N}\widehat{SR}_n\Big]\approx\sigma\Big[(1-\gamma)\,\Phi^{-1}\Big(1-\frac1N\Big)+\gamma\,\Phi^{-1}\Big(1-\frac1{Ne}\Big)\Big]\equiv SR_0,$$
where $\gamma\approx0.5772$ is the Euler–Mascheroni constant (Bailey and López de Prado 2014). The hurdle grows with $N$, but slowly, roughly like $\sqrt{2\ln N}$, and in proportion to $\sigma$, the spread of the trials' Sharpe ratios.

**The probabilistic and the deflated Sharpe ratio.** For $T$ returns with skewness $g_3$ and kurtosis $g_4$ (a normal distribution has $g_4=3$), the estimated per-period Sharpe ratio is approximately normal with variance $(1-g_3\,SR+\tfrac{g_4-1}{4}SR^2)/(T-1)$. This is the non-normal form that Bailey and López de Prado (2014) use; with $g_3=0$ and $g_4=3$ it reduces to the i.i.d. normal form $(1+SR^2/2)/(T-1)$. Negative skewness and fat tails widen it, because a few large losses make the ratio less reliable. Standardizing the distance from a benchmark $SR^*$ gives
$$z(SR^*)=\frac{(\widehat{SR}-SR^*)\sqrt{T-1}}{\sqrt{1-g_3\widehat{SR}+\frac{g_4-1}{4}\widehat{SR}^2}},\qquad \text{PSR}=\Phi\big(z(0)\big),\qquad \text{DSR}=\Phi\big(z(SR_0)\big).$$
The DSR is the probabilistic Sharpe ratio (PSR) measured against the best result that $N$ skill-less trials would be expected to produce. Read it as a one-sided confidence level that the true Sharpe ratio exceeds that benchmark, based on the normal approximation to the estimate's sampling distribution. It is not the probability that the strategy has skill: Lesson 43.1 showed why that needs a prior. Every quantity must be in the same per-period units, monthly here and daily on the platform.

**PBO by combinatorially symmetric cross-validation.** Bailey, Borwein, López de Prado and Zhu (2017) ask a different question: how often does choosing the best configuration in-sample pick one that is below the median out-of-sample? Cut the matrix of configuration returns into $S$ contiguous blocks. For each of the $\binom{S}{S/2}$ ways to call half the blocks in-sample, find the in-sample winner, compute its relative rank $\omega$ among the configurations out-of-sample (its rank divided by the number of configurations plus one), and take the logit $\lambda=\ln\big(\omega/(1-\omega)\big)$. A winner at the out-of-sample median has $\lambda=0$. The probability of backtest overfitting (PBO) is the share of splits with $\lambda\le0$. A PBO near 0.5 means in-sample selection carries no information about out-of-sample rank.

**CPCV is not CSCV.** Combinatorial purged cross-validation (CPCV), from López de Prado (2018), partitions the data into $N_g$ groups and uses every choice of $k$ test groups, $\binom{N_g}{k}$ splits in all. Each group is tested in $\binom{N_g-1}{k-1}$ of them, so the test pieces assemble into
$$\varphi=\binom{N_g}{k}\frac{k}{N_g}$$
complete out-of-sample paths. Training observations whose label windows overlap a test group are purged, and an embargo drops the observations just after each test group. CPCV gives a distribution of out-of-sample performance for one modelling procedure, while CSCV measures the risk of selecting among configurations: they answer different questions. Arian, Norouzi Mobarekeh and Seco (2024) compare walk-forward, CPCV and other out-of-sample testing methods on synthetic data where the true answer is known.""",
        "case": r"""Cedar enters Kestrel's claim into the formulae: an annual Sharpe ratio of 1.8 over 144 months, monthly skewness of −0.5 and kurtosis of 6, and an annual standard deviation of 0.5 across the trial Sharpe ratios, which Cedar estimates from the trial log.

**Evidence.** The DSR and PBO figures are theoretical formulae evaluated on synthetic inputs, and the four-block PBO example is a toy.

**Step 1: per-month inputs.** The monthly Sharpe ratio is $\widehat{SR}=1.8/\sqrt{12}=0.5196$. The non-normality factor is $\sqrt{1+0.5\times0.5196+\tfrac{5}{4}\times0.5196^2}=1.2638$, and $\sqrt{T-1}=\sqrt{143}=11.958$. Against zero, $z=0.5196\times11.958/1.2638=4.916$ and the PSR is 1.000.

**Step 2: deflate.** The trial spread of 0.5 a year is 0.1443 a month. The expected best annual Sharpe ratio is 0.73 for 8 noise trials, 1.09 for 40 and 1.38 for 200. The z-statistics fall to 2.924, 1.926 and 1.140, and the DSR to 0.998, 0.973 and 0.873. Kestrel's log lists 40 trials (planted defect (a)), so the relevant figure is 0.973. It still clears the 0.95 bar that the platform's red team uses: the trial count alone does not sink HMQ. The claim clears 0.95 up to 68 trials (DSR 0.9505) and fails from 69 (0.9498). With normal returns the 40-trial DSR would be 0.989, so the negative skewness and fat tails cost 0.016.

**Step 3: PBO on a toy.** Three strategies, A, B and C, have mean monthly returns in four blocks of (2.0%, 1.8%, −0.4%, −0.6%), (0.8%, 0.9%, 0.7%, 0.8%) and (−0.3%, 0.0%, 1.2%, 1.1%). Using the block mean as the score simplifies the Sharpe ratio that CSCV normally ranks by. The six splits, named by their in-sample blocks, give:
- blocks 0 and 1: A wins in-sample and ranks last out-of-sample, rank 1, $\omega=0.25$, $\lambda=-1.0986$;
- blocks 0 and 2: A wins and ranks 2, $\omega=0.50$, $\lambda=0$;
- blocks 0 and 3: B wins and ranks 3, $\omega=0.75$, $\lambda=1.0986$;
- blocks 1 and 2: B wins and ranks 3, $\lambda=1.0986$;
- blocks 1 and 3: B wins and ranks 2, $\lambda=0$;
- blocks 2 and 3: C wins and ranks 1, $\lambda=-1.0986$.

Four of the six logits are at or below zero, so PBO = 0.667. Strategies A and C look best exactly in the blocks where their regime holds and then fail; only B's steady record survives selection. The platform would not run this toy at all: its PBO needs at least four configurations and 168 observations, so a 144-observation monthly series like HMQ's would be skipped.

**Step 4: CPCV bookkeeping.** With 6 groups and 2 test groups there are 15 splits. Each group is tested in 5 of them, so the test pieces form 5 complete out-of-sample paths, each covering the whole sample once.""",
        "workflow": r"""**Tools.** The DSR needs only numpy and scipy:

```python
import numpy as np
from scipy import stats

def deflated_sharpe(returns, n_trials, trial_sharpe_sd):
    r = np.asarray(returns)
    sr = r.mean() / r.std(ddof=1)                  # per-period Sharpe ratio
    g3 = stats.skew(r)                             # population moments
    g4 = stats.kurtosis(r, fisher=False)           # 3 for a normal distribution
    gamma = np.euler_gamma
    sr0 = 0.0
    if n_trials > 1:
        sr0 = trial_sharpe_sd * ((1 - gamma) * stats.norm.ppf(1 - 1 / n_trials)
                                 + gamma * stats.norm.ppf(1 - 1 / (n_trials * np.e)))
    z = (sr - sr0) * np.sqrt(len(r) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return stats.norm.cdf(z)
```

Pass the trial spread in the same per-period units as the returns. For PBO, `itertools.combinations(range(S), S // 2)` enumerates the splits; rank the in-sample winner's out-of-sample Sharpe ratio among all configurations and take the logit. For CPCV, enumerate `itertools.combinations(range(n_groups), k)` and drop from each training set the observations whose label windows reach a test group, plus an embargo after it.

**What Quanta computes.** At `/research` the deflated Sharpe ratio uses daily returns. Its $N$ is the run's own grid plus the frozen count of earlier configurations under the same strategy name, but its trial spread comes from the current run's grid only, because earlier runs' Sharpe ratios are not kept per configuration. The red team passes the multiple-testing check at a DSR of at least 0.95, and the model registry's approval gate requires a DSR of at least 0.95 and a PBO of at most 0.2 by default. PBO uses CSCV with 16, 12 or 8 blocks for at least 336, 252 or 168 observations, and is skipped with fewer than four configurations or 168 observations. Nested walk-forward has purging and an embargo; it is opt-in, and because signal rules are not yet fitted, purging there only shortens training. CPCV is not implemented; run it on your own computer.

**Diagnostics.**
- Report $N$, the trial spread, $T$, the skewness and the kurtosis beside every DSR.
- Look at the whole distribution of PBO logits, not only the share at or below zero.
- Estimate the trial spread from all trials, not from the survivors of an earlier screen.

**When the model fails.** The DSR is only as honest as its trial spread. At $N=40$, a spread of 0.1 a year puts the expected best noise Sharpe ratio at 0.219 and the DSR at 1.000; a spread of 1.0 puts it at 2.189, above HMQ's 1.8, and the DSR at 0.144. A grid of near-duplicate configurations, such as lookbacks of 11, 12 and 13 months, has a small spread and flatters the result, while the real search, over signals, universes and dates, was far wider. On the platform the spread comes from the current grid alone, so a narrow grid run after a wide exploration under the same name raises $N$ but keeps the spread small. And no value of the DSR or the PBO speaks to data defects. Restated fundamentals or dropped delistings raise the observed Sharpe ratio, and the DSR deflates the inflated number as if it were genuine. HMQ's 0.973 is a statement about selection only.

**What to report.** The DSR with $N$, the trial spread and the moments; the PBO with the block count and the number of configurations; for CPCV, the groups, the test groups, the purge and embargo lengths, and the distribution of path Sharpe ratios.""",
        "formula": 'SR_0=\\sigma\\Big[(1-\\gamma)\\Phi^{-1}\\Big(1-\\frac1N\\Big)+\\gamma\\,\\Phi^{-1}\\Big(1-\\frac1{Ne}\\Big)\\Big],\\qquad \\text{DSR}=\\Phi\\!\\left(\\frac{(\\widehat{SR}-SR_0)\\sqrt{T-1}}{\\sqrt{1-g_3\\widehat{SR}+\\frac{g_4-1}{4}\\widehat{SR}^2}}\\right),\\qquad \\lambda=\\ln\\frac{\\omega}{1-\\omega},\\qquad \\varphi=\\binom{N_g}{k}\\frac{k}{N_g}',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def phi_inv(q):
    lo = -10.0
    hi = 10.0
    for i in range(60):
        mid = (lo + hi) / 2
        if phi(mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

# HMQ as claimed: monthly data, so every quantity is per month.
sr_annual = 1.8
T = 144
skew = -0.5
kurt = 6.0
sr = sr_annual / sqrt(12)
g = 0.5772156649015329

def expected_max(N, sd):
    if N < 2:
        return 0.0
    return sd * ((1 - g) * phi_inv(1 - 1 / N) + g * phi_inv(1 - 1 / (N * exp(1))))

def dsr(N, sd_annual, g3, g4):
    sr0 = expected_max(N, sd_annual / sqrt(12))
    denom = sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr * sr)
    z = (sr - sr0) * sqrt(T - 1) / denom
    return [phi(z), sr0 * sqrt(12), z]

print("Monthly Sharpe ratio:", f"{sr:.4f}")
print("Non-normality factor:", f"{sqrt(1 - skew * sr + (kurt - 1) / 4 * sr * sr):.4f}")
print("z-statistic against zero:", f"{dsr(1, 0.5, skew, kurt)[2]:.3f}")
print("PSR against zero:", f"{dsr(1, 0.5, skew, kurt)[0]:.3f}")
print("Monthly trial Sharpe sd:", f"{0.5 / sqrt(12):.4f}")
for N in [8, 40, 200]:
    d = dsr(N, 0.5, skew, kurt)
    print(f"Expected best annual Sharpe of {N} noise trials:", f"{d[1]:.2f}")
    print(f"z-statistic, N = {N}:", f"{d[2]:.3f}")
    print(f"DSR, N = {N}:", f"{d[0]:.3f}")
print("DSR, N = 40, normal returns:", f"{dsr(40, 0.5, 0.0, 3.0)[0]:.3f}")

# The largest trial count at which the claim still clears 0.95.
lo = 40
hi = 200
for i in range(8):
    mid = (lo + hi) // 2
    if dsr(mid, 0.5, skew, kurt)[0] >= 0.95:
        lo = mid
    else:
        hi = mid
print("Largest N with DSR at least 0.95:", lo)
print("DSR at that N:", f"{dsr(lo, 0.5, skew, kurt)[0]:.4f}")
print("DSR one trial later:", f"{dsr(hi, 0.5, skew, kurt)[0]:.4f}")

# PBO by CSCV on a toy: 3 strategies, 4 blocks, block mean return as the score.
names = ["A", "B", "C"]
S = [[0.020, 0.018, -0.004, -0.006], [0.008, 0.009, 0.007, 0.008], [-0.003, 0.0, 0.012, 0.011]]
n_strat = 3

def block_mean(k, a, b, inside):
    s = 0.0
    for j in range(4):
        hit = 0
        if j == a:
            hit = 1
        if j == b:
            hit = 1
        if hit == inside:
            s += S[k][j]
    return s / 2

split = 0
at_or_below = 0
for a in range(4):
    for b in range(4):
        if a < b:
            split += 1
            w = 0
            for k in range(n_strat):
                if block_mean(k, a, b, 1) > block_mean(w, a, b, 1):
                    w = k
            lower = 0
            equal = 0
            for k in range(n_strat):
                if block_mean(k, a, b, 0) < block_mean(w, a, b, 0):
                    lower += 1
                if block_mean(k, a, b, 0) == block_mean(w, a, b, 0):
                    equal += 1
            r = lower + (equal + 1) / 2
            om = r / (n_strat + 1)
            lam = log(om / (1 - om))
            if lam <= 0:
                at_or_below += 1
            print(f"Split {split}: in-sample blocks {a} and {b}, winner {names[w]}, out-of-sample rank {r:.0f}, omega", f"{om:.2f}")
            print(f"Split {split} logit:", f"{lam:.4f}")
print("PBO:", f"{at_or_below / split:.3f}")

# CPCV bookkeeping: N groups, k test groups.
def comb(n, k):
    c = 1
    for i in range(k):
        c = c * (n - i) // (i + 1)
    return c

print("CPCV splits, 6 groups, 2 test:", comb(6, 2))
print("CPCV paths, 6 groups, 2 test:", comb(6, 2) * 2 // 6)

# Failure: the trial spread V. N = 40, trial Sharpe sd 0.1 and 1.0 (annual).
for sd in [0.1, 1.0]:
    d = dsr(40, sd, skew, kurt)
    print(f"Trial sd {sd:.1f}: expected best annual Sharpe:", f"{d[1]:.3f}")
    print(f"Trial sd {sd:.1f}: DSR, N = 40:", f"{d[0]:.3f}")""",
        "expected": None,
        "task": 'Kestrel publishes a revised claim: an annual Sharpe ratio of 1.5 over 120 months, monthly skewness −0.8 and kurtosis 7, with an annual trial-Sharpe spread of 0.6. (1) Compute the DSR for N = 1, 10, 40 and 100, with the expected best annual Sharpe ratio of the noise trials for each, and find the largest N at which the DSR is still at least 0.95. (2) Compute the 40-trial DSR again with normal returns. (3) Rerun the four-block PBO toy with block means A (1.5%, 1.6%, −0.2%, −0.4%), B (0.6%, 0.7%, 0.8%, 0.7%) and C (−0.2%, 0.1%, 1.0%, 1.2%). (4) Count the CPCV splits and paths for 8 groups with 2 test groups. Then explain what a high DSR and a low PBO would and would not establish about the revised claim.',
        "solution": '(1) The monthly Sharpe ratio is 1.5/√12 = 0.4330 and the monthly trial spread 0.6/√12 = 0.1732. For N = 1 the DSR equals the PSR, 1.000 (z = 3.70). For N = 10 the expected best noise Sharpe ratio is 0.94 a year and the DSR 0.915 (z = 1.37); for N = 40, 1.31 and 0.677 (z = 0.46); for N = 100, 1.52, above the claim itself, and 0.482 (z = −0.05). The DSR stays at or above 0.95 only up to N = 7 (0.9504) and falls to 0.9384 at N = 8. (2) With normal returns the 40-trial DSR is 0.7126 against 0.6772: the skewness and kurtosis cost about 0.035. (3) The splits give winners A, B, B, B, B and C with out-of-sample ranks 1, 3, 3, 3, 3 and 1, logits −1.0986, 1.0986, 1.0986, 1.0986, 1.0986 and −1.0986, so PBO = 2/6 = 0.333. (4) C(8, 2) = 28 splits and 28 × 2/8 = 7 paths. A high DSR would establish only that the observed Sharpe ratio is unlikely to be the luck of the stated number of trials with the stated spread, under the normal approximation; it says nothing about restated or survivor-only data, costs, or trials the author did not log. A low PBO would establish that in-sample selection among the configurations supplied tends to pick configurations that also rank well out-of-sample; it says nothing about configurations left out of the matrix or about defects common to all of them. Neither is the probability that the strategy has skill.',
        "questions": [
            ("A strategy's annual Sharpe ratio is 1.2 over 60 monthly returns with skewness 0 and kurtosis 3. It was the best of 10 trials whose annual Sharpe ratios have a standard deviation of 0.4. Working in monthly units, what is its deflated Sharpe ratio?", '0.890', '0.995', '0.017', 'Monthly, the Sharpe ratio is 1.2/√12 = 0.3464 and the trial spread 0.4/√12 = 0.1155. The expected best of 10 is 0.1155 × (0.4228 × 1.2816 + 0.5772 × 1.7892) = 0.1818. Then z = (0.3464 − 0.1818) × √59/√(1 + 0.5 × 0.3464²) = 1.228 and DSR = Φ(1.228) = 0.890. The figure 0.995 is the PSR against zero, with no deflation. The figure 0.017 uses the annual spread 0.4 with a monthly Sharpe ratio, mixing units.'),
            ('A backtest reports a deflated Sharpe ratio of 0.97. What does that number say?', 'Confidence that its true Sharpe exceeds the best of N skill-less trials', 'A 97% probability that the strategy has a genuine, repeatable trading edge', 'That 97% of its out-of-sample months should earn a return above the rate', 'The DSR is Φ(z) where z standardizes the distance between the observed Sharpe ratio and the expected best of N skill-less trials, allowing for skewness and kurtosis: a frequentist confidence level that the true Sharpe ratio exceeds that benchmark. A probability of skill needs a prior, as the minimum Bayes factor of Lesson 43.1 showed. The DSR says nothing about the share of positive months.'),
            ('A CPCV design partitions a sample into 10 groups and uses every choice of 2 test groups. How many train/test splits and complete out-of-sample paths does it produce?', '45 splits, 9 paths', '45 splits, 5 paths', '90 splits, 9 paths', 'There are C(10, 2) = 45 splits, and each group is tested in C(9, 1) = 9 of them, so the test pieces form φ = 45 × 2/10 = 9 complete paths. The answer with 5 paths divides the groups by the test groups, 10/2, which is the number of test sets in one ordinary partition, not the number of paths. The answer with 90 splits counts ordered pairs, so every split twice.'),
            ("In one CSCV split with 9 configurations, five of the other eight have a lower out-of-sample Sharpe ratio than the in-sample winner, and none ties. With ω = rank/(N + 1), what is that split's logit?", '0.405', '0.693', '−0.405', "The winner's rank is 5 + 1 = 6, so ω = 6/10 = 0.6 and λ = ln(0.6/0.4) = 0.405, above zero, so this split does not count toward the PBO. The figure 0.693 uses ω = 6/9 and so ignores the N + 1 in the denominator. The figure −0.405 swaps ω and 1 − ω, which would wrongly count the split as overfit."),
        ],
        "references": [
            ('Bailey & López de Prado 2014 · The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality', 'https://doi.org/10.3905/jpm.2014.40.5.094'),
            ('Bailey, Borwein, López de Prado & Zhu 2017 · The probability of backtest overfitting', 'https://doi.org/10.21314/jcf.2016.322'),
            ('Arian, Norouzi Mobarekeh & Seco 2024 · Backtest overfitting in the machine learning era: A comparison of out-of-sample testing methods in a synthetic controlled environment', 'https://doi.org/10.1016/j.knosys.2024.112477'),
            ('López de Prado 2018 · Advances in Financial Machine Learning', 'https://www.wiley.com/en-us/Advances+in+Financial+Machine+Learning-p-9781119482086'),
        ],
        "terms": [
            ('Deflated Sharpe ratio', 'The probabilistic Sharpe ratio measured against the Sharpe ratio that the best of N skill-less trials would be expected to show, allowing for skewness and fat tails. It is a confidence level that the true Sharpe ratio exceeds that benchmark, not a posterior probability of skill.'),
            ('Probability of backtest overfitting', 'The share of combinatorial in-sample/out-of-sample splits in which the configuration chosen in-sample ranks at or below the median out-of-sample.'),
            ('Combinatorial purged cross-validation', 'A scheme that tests every choice of k groups out of N, purging training observations whose labels overlap the test groups and embargoing those just after, to produce several complete out-of-sample paths.'),
        ],
    },
    {
        "id": '43.5',
        "part": 2,
        "title": 'Model risk management and independent validation of a research strategy',
        "objective": 'Organize an independent validation of a research strategy around conceptual soundness, outcomes analysis and ongoing monitoring, rebuild its returns from the written specification, and grade the differences against a tolerance fixed by a stated materiality tier.',
        "principle": r"""Lesson 43.2 reproduced a computation from its own inputs. Validation asks a different question: is the model fit for its purpose, judged by someone with no stake in the answer? This lesson borrows its vocabulary from banking supervision and applies it to a research strategy.

**A vocabulary from bank supervision.** SR 26-2, issued on 17 April 2026 by the Federal Reserve together with the FDIC and the OCC, supersedes SR 11-7 (2011) and SR 21-8 as the U.S. agencies' guidance on model risk management. It is guidance for banking organizations. It states that it does not set enforceable standards or prescriptive requirements, that it is expected to be most relevant to banking organizations with more than USD 30 billion in total assets, and that generative and agentic AI models are outside its scope. Nothing in it binds a researcher or a fund; this lesson uses it only as a well-defined vocabulary.
- **Model risk** is the potential for adverse financial consequences associated with models, which may result from decisions based on model output. The guidance names four influences: **inherent risk** (assumptions, complexity, input quality and data constraints), **exposure** (how much the output matters to decisions, measurable for example by portfolio size), **purpose** (a qualitative judgment of what the model is for) and **use**. Purpose together with exposure determines **materiality**, and the overall magnitude of model risk reflects inherent risk in the context of materiality.
- **Effective challenge** is critical analysis by objective experts who have the expertise, the independence and the organizational standing to make a change happen.
- **Validation** has two named components, conceptual soundness (design, assumptions, data selection and developmental testing) and outcomes analysis (outputs compared with real-world outcomes), and the guidance pairs it with ongoing monitoring (whether the model still performs as expected as conditions change). The guidance also warns that reliance on common assumptions, data or methods creates aggregate risk across models.

**Validating a research strategy.** For HMQ, conceptual soundness asks whether the momentum–quality score is a defensible economic idea and whether the backtest design can test it. Outcomes analysis compares the published returns with returns rebuilt independently. Ongoing monitoring compares live results with what the backtest led one to expect (Lesson 43.8). The strongest outcomes test for a backtest is a **rebuild from the written specification alone**: the validator receives the specification, not the code or the cleaned data, and builds the returns from raw point-in-time sources. The differences then measure three things at once: errors in the developer's data or code, errors in the validator's, and ambiguity in the specification.

**Researchers add variation of their own.** Menkveld et al. (2024) gave 164 research teams the same data and the same hypotheses. The dispersion of their results, which the authors call nonstandard errors, was sizable; it was smaller for more reproducible research and fell with peer review, and the teams underestimated it. A rebuild that disagrees with the original is therefore not automatically evidence of a defect. The validator must explain each material difference.

**Comparing two return series.** Let $d_t=r^{\text{dev}}_t-r^{\text{val}}_t$. Three statistics summarize a rebuild: the mean difference $\bar d$; the number of months with $|d_t|$ above a tolerance $\tau$ that the materiality tier fixes before the comparison; and the signs. If the differences were symmetric noise, each nonzero $d_t$ would be positive with probability one half. With $n$ nonzero differences, of which $k=\max(n_+,n_-)$ share a sign, the exact two-sided sign-test p-value is
$$p=\min\Big\{1,\ 2\sum_{j\ge k}\binom{n}{j}2^{-n}\Big\}.$$
Differences that all point one way suggest a one-sided defect, such as losses that one side never sees.""",
        "case": r"""Cedar's validator receives Kestrel's written HMQ specification, but not its code or its cleaned data, and rebuilds the twelve months of 2021 from raw point-in-time sources. Kestrel's file gives monthly returns of 1.20, −0.40, 0.85, 2.10, −1.30, 0.55, 0.95, −0.20, 1.60, 0.30, −0.75 and 1.10 percent; the rebuild gives 1.20, −0.55, 0.83, 2.10, −1.75, 0.55, 0.91, −0.20, 1.38, 0.30, −1.20 and 1.08.

**Evidence.** The return series and the materiality table are synthetic. The vocabulary of materiality, effective challenge and validation components is documented supervisory guidance, used here outside its banking scope.

**Step 1: materiality, by Cedar's own table.** Cedar's validation policy, which is its own and not a regulatory rule, scores exposure by the planned allocation (below USD 25 million scores 1, USD 25–100 million scores 2, above USD 100 million scores 3) and purpose (internal research scores 1, an input to an allocation decision 2, an allocation plus a client-facing claim 3). The table maps a total of 3 or less to the low tier, with a tolerance of 50 bp a month, a total of 4 to the medium tier, with 25 bp, and a total of 5 or more to the high tier, with 10 bp. HMQ would receive USD 150 million as an input to an allocation decision, so it scores 3 + 2 = 5: the high tier, whose tolerance of 10 bp a month is fixed before the comparison.

**Step 2: the differences.** In basis points they are 0, 15, 2, 0, 45, 0, 4, 0, 22, 0, 45 and 2. The mean difference is 11.25 bp a month, 1.35% a year, and the largest is 45 bp. The mean monthly returns are 0.5000% for Kestrel and 0.3875% for the rebuild, and the annualized Sharpe ratios of the extract are 1.725 and 1.195.

**Step 3: tolerance.** Four months exceed 10 bp, two exceed 25 bp and none exceeds 50 bp. At Cedar's high tier the rebuild does not match, and the validator raises a finding. Under a low tier with a 50 bp tolerance the same rebuild would have passed, which is why the tier must be fixed before the comparison.

**Step 4: the signs.** Seven months differ at all, and in all seven Kestrel's return is the higher one. Under symmetric noise, seven of seven has a two-sided probability of 2 × 2⁻⁷ = 0.0156. The three small differences of 2 to 4 bp look like rounding or cost conventions. The four large ones are consistent with losses missing from Kestrel's file, and the validator traces them to names that left the universe in those months and that Kestrel's cleaned file no longer contains: planted defect (c), examined in Lesson 43.6.""",
        "workflow": r"""**Tools.** A rebuild comparison in pandas and scipy:

```python
import pandas as pd
from scipy import stats

idx = pd.period_range("2021-01", periods=12, freq="M")
dev = pd.Series([1.20, -0.40, 0.85, 2.10, -1.30, 0.55, 0.95, -0.20, 1.60, 0.30, -0.75, 1.10], index=idx)
val = pd.Series([1.20, -0.55, 0.83, 2.10, -1.75, 0.55, 0.91, -0.20, 1.38, 0.30, -1.20, 1.08], index=idx)
diff_bp = ((dev - val) * 100).round(6)
tolerance_bp = 10                                   # fixed by the materiality tier before comparing
breaches = diff_bp[diff_bp.abs() > tolerance_bp]
nonzero = diff_bp[diff_bp != 0]
sign_p = stats.binomtest(int((nonzero > 0).sum()), n=len(nonzero), p=0.5).pvalue
```

Keep the validator's code and data apart from the developer's, and record which sources each side used.

**A validation report.** Organize the findings under three headings:
- **Conceptual soundness:** is the score's economic rationale stated, are the universe, timing and cost assumptions defensible, and does the design test the hypothesis it claims to test?
- **Outcomes analysis:** the rebuild comparison above, plus the out-of-sample and deflation evidence of Lessons 43.3 and 43.4.
- **Ongoing monitoring:** the comparison of live and backtest results, and the triggers for a new validation (Lesson 43.8).

Give each finding a severity, an owner and a remediation date, and record the developer's response beside it.

**What Quanta records, and what it does not.** The model registry at `/models` stores each version with a frozen validation report and audits every stage change with the actor, the reason and the time. Promotion to Approved requires a look-ahead test that did not fail and, with the default settings, at least 126 out-of-sample bars, a maximum drawdown of at most 25%, a DSR of at least 0.95 and a PBO of at most 0.2. The stages are labels: a Production-ready model is deployed nowhere. The gate reads numbers produced by the run itself, so it is a consistency check, not an independent validation. A rebuild by someone else, from the specification, has to happen outside it.

**When the model fails.** Validation fails quietly when the validator shares the developer's inputs. Suppose Cedar's validator, short of time, rebuilds HMQ from Kestrel's cleaned data file instead of raw point-in-time sources. Every monthly difference is then 0.0 bp, no month exceeds the 10 bp tolerance, the sign test has nothing to test, and the rebuild "passes" at the high tier. The survivorship defect is still inside the file, and the 11.25 bp a month that the independent rebuild found, 1.35% a year, disappears from the evidence. The same logic as SR 26-2's warning about aggregate risk from common data, which the guidance states across models, applies within a single validation. An independent validation needs independent data, code and judgment; otherwise its agreement is only a reproduction in the sense of Lesson 43.2.

**What to report.** The materiality score with the table that produced it, the tolerance fixed before the comparison, every difference above it with its explanation, the sign test, the sources the validator used, and the open findings with their owners.""",
        "formula": 'd_t=r^{\\text{dev}}_t-r^{\\text{val}}_t,\\qquad \\bar d=\\frac1T\\sum_t d_t,\\qquad B_\\tau=\\#\\{t:|d_t|>\\tau\\},\\qquad p_{\\text{sign}}=\\min\\Big\\{1,\\,2\\sum_{j\\ge k}\\binom{n}{j}2^{-n}\\Big\\}',
        "language": 'python',
        "code": r"""from math import sqrt

# Twelve months of HMQ returns (percent): Kestrel's file, and Cedar's rebuild from the written specification.
dev = [1.20, -0.40, 0.85, 2.10, -1.30, 0.55, 0.95, -0.20, 1.60, 0.30, -0.75, 1.10]
val = [1.20, -0.55, 0.83, 2.10, -1.75, 0.55, 0.91, -0.20, 1.38, 0.30, -1.20, 1.08]
n = 12

def mean(xs):
    return sum(xs) / len(xs)

def sd(xs):
    m = mean(xs)
    ss = 0.0
    for x in xs:
        ss += (x - m) ** 2
    return sqrt(ss / (len(xs) - 1))

def annual_sharpe(xs):
    return mean(xs) / sd(xs) * sqrt(12)

def diffs_bp(a, b):
    return [round((a[0] - b[0]) * 100, 6), round((a[1] - b[1]) * 100, 6), round((a[2] - b[2]) * 100, 6),
            round((a[3] - b[3]) * 100, 6), round((a[4] - b[4]) * 100, 6), round((a[5] - b[5]) * 100, 6),
            round((a[6] - b[6]) * 100, 6), round((a[7] - b[7]) * 100, 6), round((a[8] - b[8]) * 100, 6),
            round((a[9] - b[9]) * 100, 6), round((a[10] - b[10]) * 100, 6), round((a[11] - b[11]) * 100, 6)]

def breaches(d, tol):
    c = 0
    for x in d:
        if abs(x) > tol:
            c += 1
    return c

def sign_test(d):
    nonzero = 0
    positive = 0
    for x in d:
        if x != 0:
            nonzero += 1
            if x > 0:
                positive += 1
    # two-sided exact binomial p-value with p = 1/2, by summing the tail
    k = positive
    if nonzero - positive > k:
        k = nonzero - positive
    tail = 0.0
    c = 1.0
    for j in range(nonzero + 1):
        if j >= k:
            tail += c
        c = c * (nonzero - j) / (j + 1)
    p = 2 * tail / 2 ** nonzero
    if p > 1:
        p = 1.0
    return [nonzero, positive, p]

d = diffs_bp(dev, val)
print("Developer mean monthly return percent:", f"{mean(dev):.4f}")
print("Validator mean monthly return percent:", f"{mean(val):.4f}")
print("Mean difference, bp a month:", f"{mean(d):.2f}")
print("Mean difference, percent a year:", f"{mean(d) * 12 / 100:.2f}")
print("Largest monthly difference, bp:", f"{max(d):.0f}")
print("Developer annualized Sharpe ratio:", f"{annual_sharpe(dev):.3f}")
print("Validator annualized Sharpe ratio:", f"{annual_sharpe(val):.3f}")
st = sign_test(d)
print("Months that differ at all:", st[0])
print("Months where the developer is higher:", st[1])
print("Two-sided sign-test p-value:", f"{st[2]:.4f}")

# Cedar's own materiality table (not a regulatory rule).
# Exposure: planned allocation in USD million: below 25 -> 1, 25 to 100 -> 2, above 100 -> 3.
# Purpose: internal research -> 1, input to an allocation decision -> 2, allocation plus a client-facing claim -> 3.
allocation = 150
purpose_score = 2
exposure_score = 1
if allocation >= 25:
    exposure_score = 2
if allocation > 100:
    exposure_score = 3
score = exposure_score + purpose_score
print("Exposure score:", exposure_score)
print("Materiality score:", score)
tol = 50
if score >= 4:
    tol = 25
if score >= 5:
    tol = 10
if tol == 10:
    print("Tier: high; tolerance 10 bp a month")
if tol == 25:
    print("Tier: medium; tolerance 25 bp a month")
if tol == 50:
    print("Tier: low; tolerance 50 bp a month")
print("Months above 10 bp:", breaches(d, 10))
print("Months above 25 bp:", breaches(d, 25))
print("Months above 50 bp:", breaches(d, 50))
if breaches(d, tol) > 0:
    print("Outcome at this tier: rebuild does not match; finding raised")
else:
    print("Outcome at this tier: rebuild matches")

# Failure: the validator reuses the developer's cleaned file.
d0 = diffs_bp(dev, dev)
print("Reused file: mean difference, bp:", f"{mean(d0):.1f}")
print("Reused file: months above 10 bp:", breaches(d0, 10))""",
        "expected": None,
        "task": "Cedar validates a second fictional Kestrel strategy, Harbor Value, over eight months. Kestrel's file gives 0.90, −0.30, 1.40, 0.20, −1.10, 0.75, 1.05 and −0.45 percent; Cedar's rebuild from the specification gives 0.88, −0.30, 1.12, 0.20, −1.42, 0.75, 1.01 and −0.47. The strategy would receive USD 60 million, for internal research only. (1) Score it with Cedar's table and state the tier and tolerance. (2) Compute the monthly differences in basis points, the mean difference a month and a year, the number of months above 10, 25 and 50 bp, the two means and the annualized Sharpe ratio of each series. (3) Run the sign test. (4) Decide whether the rebuild matches at this tier, and whether it would if the purpose became an input to an allocation decision. Then explain why passing the tolerance does not close the validation.",
        "solution": '(1) Exposure: USD 60 million is in the USD 25–100 million band, score 2; purpose: internal research, score 1; total 3, the low tier, with a tolerance of 50 bp a month. (2) The differences are 2, 0, 28, 0, 32, 0, 4 and 2 bp; the mean is 8.50 bp a month, or 1.02% a year. Two months exceed 10 bp, two exceed 25 bp and none exceeds 50 bp. The means are 0.3063% for Kestrel and 0.2213% for the rebuild, and the annualized Sharpe ratios are 1.228 and 0.858. (3) Five months differ, all with Kestrel higher, so the two-sided sign-test p-value is 2 × 2⁻⁵ = 0.0625. (4) At the low tier no month exceeds 50 bp, so the rebuild matches. If the strategy became an input to an allocation decision, purpose would score 2, the total 4, the medium tier with a 25 bp tolerance, and the two months of 28 and 32 bp would breach it, so a finding would be raised. Passing the tolerance does not close the validation because the tolerance only limits the size of each difference: here every nonzero difference points the same way and the two large ones cut the Sharpe ratio from 1.228 to 0.858, which is the signature of a one-sided defect such as missing losses. The validator should still explain the two large months, check conceptual soundness, and set the monitoring triggers; a low tier lowers the rigour required, not the need to understand what differs.',
        "questions": [
            ("A validator's rebuild differs from the developer's returns in 6 of 12 months, and in all 6 the developer's return is the higher one. Under a null of symmetric differences, what is the two-sided sign-test p-value?", '0.031', '0.016', '0.0005', 'Only the 6 months that differ enter the test. The probability that all 6 point the same named way is 2⁻⁶ = 0.0156, and the two-sided p-value doubles it: 0.031. The figure 0.016 is the one-sided value. The figure 0.0005 treats all 12 months as if they differed, 2 × 2⁻¹², counting identical months as evidence.'),
            ("In the vocabulary of SR 26-2, which two factors together determine a model's materiality?", 'Its exposure and its purpose', 'Its inherent risk and its use', 'Its complexity and its inputs', 'The guidance says that model purpose, together with model exposure, determines model materiality, and that the overall magnitude of model risk reflects inherent risk in the context of materiality. Inherent risk, which covers complexity, assumptions and input quality, is a separate influence on model risk, not a component of materiality.'),
            ('A rebuild of six months differs from the original by 3, 18, 0, 31, 7 and 12 basis points. A medium tier allows 25 bp a month and a high tier 10 bp. How many months breach each tolerance?', '1 at medium, 3 at high', '1 at medium, 2 at high', '2 at medium, 3 at high', 'Only 31 bp exceeds 25 bp, so one month breaches the medium tolerance. At 10 bp, the months of 18, 31 and 12 bp breach, three in all. Counting two at high misses the 12 bp month, which exceeds 10 even though it is small; counting two at medium wrongly includes the 18 bp month.'),
            ("Why does a validator who rebuilds a strategy from the developer's own cleaned data file add little evidence?", 'Shared data carry shared errors, so a data defect cannot show up as a difference', 'Reusing the file breaks reproducibility, because the dataset digests then differ', 'Validation reviews code and model logic, and data errors fall outside its scope', "If both sides read the same file, any defect in it, such as dropped delisted names, appears in both results and cancels in the comparison, so agreement says nothing about the data. Reusing a file keeps its digest unchanged rather than changing it. Data are within a validation's scope: SR 26-2's conceptual soundness covers data selection, and input quality is part of inherent risk."),
        ],
        "references": [
            ('Board of Governors of the Federal Reserve System 2026 · SR 26-2: Revised Guidance on Model Risk Management', 'https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm'),
            ('Federal Reserve, FDIC & OCC 2026 · Supervisory Guidance on Model Risk Management (attachment to SR 26-2)', 'https://www.federalreserve.gov/supervisionreg/srletters/SR2602a1.pdf'),
            ('Menkveld et al. 2024 · Nonstandard Errors', 'https://doi.org/10.1111/jofi.13337'),
        ],
        "terms": [
            ('Effective challenge', 'Critical analysis of a model by objective experts who have the expertise, the independence and the standing to make a change happen.'),
            ('Model materiality', 'How much a model matters, determined by its exposure (how much its output drives decisions) and its purpose. Higher materiality warrants more rigorous validation and oversight.'),
            ('Nonstandard error', 'The dispersion of results across researchers who test the same hypothesis on the same data, caused by their differing choices rather than by sampling.'),
        ],
    },
    {
        "id": '43.6',
        "part": 2,
        "title": 'Data versioning and point-in-time correctness',
        "objective": 'Select data as of a decision date from publication timestamps, measure how restated values and dropped delistings overstate a backtest, and detect rewritten vendor history by diffing content-addressed dataset versions.',
        "principle": r"""Lessons 4.9, 26.11 and 34.8 joined accounts by availability, flagged retroactive restatements and measured what backfilled rows add to alternative data. This lesson treats point-in-time correctness as a property of the data store itself, and shows how far each kind of hindsight can move a backtest.

**Four times for every fact.** A reported number carries at least four timestamps, the four that Quanta's data lab records:
- **event time**, when the thing happened, such as the end of the quarter an earnings figure describes;
- **publication time**, when it became public;
- **ingestion time**, when the database received it, which also breaks ties between revisions published at the same instant;
- **effective time**, when it starts to apply, as for an index membership change.

A backtest decision at instant $a$ may use a record only if it was public by then: its publication time is at most $a$ and, where it has one, so is its effective time. Among the visible revisions $k$ of fact $i$, the as-of value is the latest publication:
$$x^{\text{as of}}_i(a)=x_{i,k^*},\qquad k^*=\arg\max_k\big\{\text{pub}_{i,k}:\text{pub}_{i,k}\le a,\ \text{eff}_{i,k}\le a\big\}.$$
The latest value in the database is a different object, the revision with the largest publication time overall, and using it at a past decision date is look-ahead.

**Vintages and rewritten history.** Croushore and Stark (2001) built a real-time data set for macroeconomists in which each vintage records the data as they stood on a date, so that research can use only what was known then. Vendors' histories also change after the fact. Ljungqvist, Malloy and Marston (2009) found that downloads of the same historical analyst-recommendation database taken years apart differed, with records altered, added and deleted in ways that were not random and that changed backtest results. A database that overwrites rows in place destroys the evidence; one that appends each revision as a new row with its own publication time keeps it.

**Delisting returns.** A firm that leaves the market still has a last return: the change from its last price to what its holders actually received. Shumway (1997) found that delisting returns were missing for many performance-related delistings in the CRSP database, and that the missing returns were large and negative. A backtest that drops delisted names, or the month in which they delist, removes the losses from performance-related delistings that a long portfolio would have suffered. That is survivorship bias.

**Content-addressed versions.** A dataset version identified by the digest of its bytes (Lesson 43.2) makes rewrites visible: a changed digest means a changed file, and a diff of two versions lists what changed. Pinning a version lets a run be repeated on the data it first read, and keeping every download lets an auditor see what a later file quietly altered.

**The size of the bias is not a constant.** Restatements bias a backtest when the revised values carry information that arrived later, for example when they move toward the subsequent return. Survivorship bias depends on how often names delist and how badly. Both interact with the selection rule, because a top-N rule is not linear: one changed value can swap a holding, so the effect of a correction depends on the order in which corrections are applied, and an audit should report the whole grid of corrected results.""",
        "case": r"""Cedar rebuilds a single HMQ rebalance, on 30 April 2021, to measure planted defects (b) and (c). For this exercise the strategy holds the two names with the highest earnings yield, equally weighted, through May. The universe has five fictional firms. Their earnings yields for the quarter ended 31 December 2020 were published in February and early March: P 6% (published 15 February), Q 9%, R 7%, S 8% and T 5%. On 12 August, P restated its figure to 11%. May returns are P +8%, Q +5%, R +2%, S −60% and T +9%; S was delisted in May, and −60% is its delisting return.

**Evidence.** All firms, dates and returns form a synthetic experiment.

**Step 1: the point-in-time pick.** On 30 April an as-of query returns P's original 6%, because the restatement was not published until 12 August. The top two are Q (9%) and S (8%), and May returns (5% − 60%)/2 = −27.5%.

**Step 2: survivors only, defect (c).** A file built in 2022 from the firms still listed has no S. The top two become Q and R, and the month returns +3.5%. The survivorship effect is 31.0 points in a single month.

**Step 3: overwritten history, defect (b).** Suppose the vendor overwrote P's row with the restated 11% and kept the original February stamp. The stamp passes the filter, P reads 11%, and the top two become P and Q: +6.5%. The restatement effect is 3.0 points, and together with survivorship the file Kestrel used overstates the month by 34.0 points. The restated value moved in the direction of P's later return, +8%, which is why it flatters: a restatement that incorporates later information carries it back to a date when nobody had it.

**Step 4: the version diff.** The toy digests of the 2021 and 2022 downloads differ, 16781663 against 1751239404. A diff of the two lists one altered row (P) and one deleted row (S), the kind of change Ljungqvist et al. documented, and one that nobody who kept only the latest file could see.""",
        "workflow": r"""**Tools.** pandas performs as-of joins directly:

```python
import pandas as pd

facts = pd.DataFrame({
    "ticker": ["P", "P", "Q", "R", "S", "T", "T"],
    "period_end": pd.to_datetime(["2020-12-31"] * 6 + ["2021-03-31"]),
    "published_at": pd.to_datetime(["2021-02-15", "2021-08-12", "2021-02-20", "2021-02-25",
                                    "2021-02-18", "2021-03-01", "2021-05-10"]),
    "earnings_yield": [6.0, 11.0, 9.0, 7.0, 8.0, 5.0, 12.0],
}).sort_values("published_at")
decisions = pd.DataFrame({"ticker": ["P", "Q", "R", "S", "T"],
                          "decision": pd.to_datetime(["2021-04-30"] * 5)}).sort_values("decision")
known = pd.merge_asof(decisions, facts, left_on="decision", right_on="published_at",
                      by="ticker", direction="backward")
```

`direction="backward"` takes the last record published at or before the decision, so P reads 6% and T reads 5%. Store every revision as its own row and never update in place. Keep delisted securities in the security master with their delisting dates and returns, and build the universe as of each date.

**What Quanta's data lab provides.** The data lab at `/data-lab` stores event and publication times for every observation, with ingestion and effective times where they are recorded, and writes rows once: a restatement is a new row with its own publication time, and the as-of read returns the latest revision visible at an instant. Its security master keeps delisted securities with their exit type, a delisting reports its delisting return, and an as-of universe keeps a delisted security as a member until its delisting date. It ships only a labelled synthetic fixture. You can ingest your own CSV or Parquet bars, corporate actions and financial statements with publication times, but universe membership is not ingested, so an ingested store has only its derived all-securities universe. For bars, a version diff lists the records added, removed and changed between two versions; diff statement rows yourself, as Step 4 does. Dataset versions are content-addressed, Reproduce pins the version a run read, and a research run reads one member of an as-of universe, not the universe as a portfolio.

**Diagnostics.**
- Compute each record's publication lag, publication time minus period end. A lag of zero for a quarterly figure is a red flag.
- Count delisted names and delisting returns. None over a decade of small stocks is implausible.
- Diff successive vendor downloads and log every altered, added or deleted row.
- Rerun with an extra lag added to every publication time, and check whether the result survives.

**When the model fails.** A point-in-time filter is only as good as its timestamps. Suppose T's figure for the quarter ended 31 March, 12%, published on 10 May, sits in a file of first releases that stamps each row with the end of the period it describes. A naive filter, stamp no later than 30 April, admits it: 31 March passes, although the figure was published 40 days after the quarter end and 10 days after the decision. T replaces S in the top two, and May returns (9% + 5%)/2 = +7.0% instead of −27.5%, an overstatement of 34.5 points from one mislabelled column. If the same file also kept P's restated 11% under its period-end stamp, and the query broke the tie by taking the later row, P would join T at the top: May would return (9% + 8%)/2 = +8.5%, an overstatement of 36.0 points. Every stamp in the file is earlier than the decision, so a check that only asks whether anything is dated after the decision passes. The defence is to store publication time explicitly, to reject quarterly figures with no publication lag, and, when publication times are unknown, to assume a conservative lag rather than none.

**What to report.** Which timestamp the backtest filters on, the lag assumed where publication times are missing, the number of delisted names and how their returns were treated, the dataset versions used, and the result with and without each correction.""",
        "formula": 'x^{\\text{as of}}_i(a)=x_{i,k^*},\\quad k^*=\\arg\\max_k\\{\\text{pub}_{i,k}:\\text{pub}_{i,k}\\le a,\\ \\text{eff}_{i,k}\\le a\\},\\qquad \\text{bias}=R_{\\text{used file}}-R_{\\text{point in time, full universe}}',
        "language": 'python',
        "code": r"""def day(y, m, d):
    yy = y
    if m <= 2:
        yy = y - 1
    era = yy // 400
    yoe = yy - era * 400
    mp = (m + 9) % 12
    doy = (153 * mp + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468

names = ["P", "Q", "R", "S", "T"]
ret = [8.0, 5.0, 2.0, -60.0, 9.0]        # next-month return, percent; S is delisted with -60
decision = day(2021, 4, 30)

# Earnings-yield records: [firm, value percent, period end, publication, kind]; kind 1 = restatement.
q4 = day(2020, 12, 31)
rows = [[0, 6.0, q4, day(2021, 2, 15), 0], [0, 11.0, q4, day(2021, 8, 12), 1],
        [1, 9.0, q4, day(2021, 2, 20), 0], [2, 7.0, q4, day(2021, 2, 25), 0],
        [3, 8.0, q4, day(2021, 2, 18), 0], [4, 5.0, q4, day(2021, 3, 1), 0],
        [4, 12.0, day(2021, 3, 31), day(2021, 5, 10), 0]]

def point_in_time(f):
    best = -1.0
    best_pub = -1
    for r in rows:
        if r[0] == f:
            if r[3] <= decision:
                if r[3] > best_pub:
                    best_pub = r[3]
                    best = r[1]
    return best

def overwritten(f):
    # The vendor keeps one row per period, overwrites it with the latest revision, and keeps the first stamp.
    period = -1
    for r in rows:
        if r[0] == f:
            if r[3] <= decision:
                if r[4] == 0:
                    if r[2] > period:
                        period = r[2]
    value = -1.0
    last_pub = -1
    for r in rows:
        if r[0] == f:
            if r[2] == period:
                if r[3] > last_pub:
                    last_pub = r[3]
                    value = r[1]
    return value

def period_end_stamps(f):
    # Original values, but each row stamped with the end of the period it describes.
    best = -1.0
    best_end = -1
    for r in rows:
        if r[0] == f:
            if r[4] == 0:
                if r[2] <= decision:
                    if r[2] > best_end:
                        best_end = r[2]
                        best = r[1]
    return best

def top_two(vals, survivors_only):
    first = -1
    for f in range(5):
        ok = 1
        if survivors_only == 1:
            if f == 3:
                ok = 0
        if ok == 1:
            if first < 0:
                first = f
            else:
                if vals[f] > vals[first]:
                    first = f
    second = -1
    for f in range(5):
        ok = 1
        if survivors_only == 1:
            if f == 3:
                ok = 0
        if f == first:
            ok = 0
        if ok == 1:
            if second < 0:
                second = f
            else:
                if vals[f] > vals[second]:
                    second = f
    return [first, second]

def report(label, vals, survivors_only):
    pick = top_two(vals, survivors_only)
    r = (ret[pick[0]] + ret[pick[1]]) / 2
    print(f"{label}: holds {names[pick[0]]} and {names[pick[1]]}, return percent:", f"{r:.1f}")
    return r

pit = [point_in_time(0), point_in_time(1), point_in_time(2), point_in_time(3), point_in_time(4)]
ovw = [overwritten(0), overwritten(1), overwritten(2), overwritten(3), overwritten(4)]
pe = [period_end_stamps(0), period_end_stamps(1), period_end_stamps(2), period_end_stamps(3), period_end_stamps(4)]
print("P as known on 30 April, percent:", f"{pit[0]:.1f}")
print("P in the overwritten file, percent:", f"{ovw[0]:.1f}")
a = report("Point in time, full universe", pit, 0)
b = report("Point in time, survivors only", pit, 1)
c = report("Overwritten file, survivors only", ovw, 1)
print("Restatement effect, points:", f"{c - b:.1f}")
print("Survivorship effect, points:", f"{b - a:.1f}")
print("Total overstatement, points:", f"{c - a:.1f}")

# Failure: period-end stamps pass a naive filter (stamp <= decision).
t_q1_end = day(2021, 3, 31)
t_q1_pub = day(2021, 5, 10)
print("T's first-quarter figure: days from quarter end to publication:", t_q1_pub - t_q1_end)
print("T's first-quarter figure: days published after the decision:", t_q1_pub - decision)
print("T as seen through period-end stamps, percent:", f"{pe[4]:.1f}")
d = report("Period-end stamps, full universe", pe, 0)
print("Overstatement from the stamps, points:", f"{d - a:.1f}")

def period_end_all(f):
    # Every row, restatements included, stamped with its period end; a tie goes to the later row.
    best = -1.0
    best_end = -1
    best_pub = -1
    for r in rows:
        if r[0] == f:
            if r[2] <= decision:
                take = 0
                if r[2] > best_end:
                    take = 1
                if r[2] == best_end:
                    if r[3] > best_pub:
                        take = 1
                if take == 1:
                    best_end = r[2]
                    best_pub = r[3]
                    best = r[1]
    return best

pa = [period_end_all(0), period_end_all(1), period_end_all(2), period_end_all(3), period_end_all(4)]
e = report("Period-end stamps with restatements, full universe", pa, 0)
print("Overstatement with restatements kept, points:", f"{e - a:.1f}")

# Content-addressed versions: a toy hash of each download (not a cryptographic digest).
M = 2147483647
def toy_hash(vals):
    h = 0
    for v in vals:
        h = (h * 257 + int(v * 10) + 1001) % M
    return h
print("Toy digest, 2021 download:", toy_hash([6.0, 9.0, 7.0, 8.0, 5.0]))
print("Toy digest, 2022 download:", toy_hash([11.0, 9.0, 7.0, 5.0]))""",
        "expected": None,
        "task": "Rerun the 30 April rebalance with three changed inputs: R's May return is +4%, S's delisting return is −40%, and T's figure for the quarter ended 31 March (published 10 May) is 8.5%. Everything else is unchanged. (1) Compute the holdings and May return for the point-in-time file on the full universe, the point-in-time file on survivors only, and the overwritten file on survivors only, and the restatement, survivorship and total effects. (2) Compute the result through period-end stamps on the full universe and its overstatement. Then explain why the survivorship effect shrank while the restatement effect moved less, and why the size of each effect depends on the order in which the corrections are applied.",
        "solution": "(1) Point in time, full universe: P 6%, Q 9%, R 7%, S 8%, T 5%, so the holdings are Q and S and the return is (5% − 40%)/2 = −17.5%. Point in time, survivors only: Q and R, (5% + 4%)/2 = +4.5%. Overwritten file, survivors only: P reads 11%, so P and Q, (8% + 5%)/2 = +6.5%. The restatement effect is 6.5 − 4.5 = 2.0 points, the survivorship effect 4.5 − (−17.5) = 22.0 points and the total 24.0 points. (2) Through period-end stamps T reads 8.5%, above S's 8%, so the holdings are Q and T and the return is (5% + 9%)/2 = +7.0%, an overstatement of 24.5 points. The survivorship effect shrank because it is driven by S's delisting loss (−40% instead of −60%) and by the return of the name that replaces S (R's +4%); the restatement effect is the gap between P's return and R's, 8% against 4%, halved by equal weighting, so it moved only from 3.0 to 2.0 points. The order matters because the top-two rule is not linear. Correcting the restatement first, on the survivors-only file, moves the result from +6.5% to +4.5% (2.0 points) and leaves 22.0 points to survivorship. Correcting survivorship first changes nothing, because with P at its restated 11% the top two are still P and Q (+6.5%) even with S back in the universe; the restatement correction then takes all 24.0 points. An audit should therefore report the full grid of corrected results rather than a single attribution.",
        "questions": [
            ("A firm's earnings per share for one quarter has three revisions: 1.10 published on 5 May, 1.05 published on 20 May and 1.25 published on 2 August. What value does an as-of query return for a decision on 31 May?", '1.05', '1.25', '1.10', 'The visible revisions on 31 May are those published by then, 1.10 and 1.05, and the as-of value is the latest of them, 1.05. The value 1.25 is the latest in the database, published two months after the decision, so using it is look-ahead. The value 1.10 is the first release, which had already been superseded on 20 May.'),
            ("A vendor's table stamps each quarterly figure with the last day of the quarter it describes. What goes wrong with a backtest filter that keeps rows whose stamp is on or before the decision date?", 'It admits figures that were published only weeks after the quarter ended', 'It drops figures that had already been published before the decision date', 'It counts every restated figure twice, because each revision repeats a row', 'Quarterly figures are published weeks after the quarter ends, so a stamp at the period end is earlier than the publication time, and the filter admits figures that were not yet public: look-ahead. Nothing already public is dropped, because publication follows the period end. Duplicated revisions are a separate problem, solved by taking the latest visible publication.'),
            ("An equal-weight portfolio holds five stocks. In one month the four survivors return +4%, +6%, +3% and +2%, and the fifth is delisted with a delisting return of −70%. What is the portfolio's return with the delisted stock, and the return a survivors-only file would report?", '−11.0% with it, 3.75% without', '−11.0% with it, 3.00% without', '−13.75% with it, 3.75% without', "With all five names, (4 + 6 + 3 + 2 − 70)/5 = −55/5 = −11.0%. A survivors-only file averages the four survivors, 15/4 = 3.75%. Dividing the survivors' 15 points by five gives 3.00%, which keeps the delisted name's weight but not its loss; dividing the full sum by four gives −13.75% and loses a holding."),
            ('Two downloads of the same historical database, taken a year apart, give different values for the same 2015 records. Which practice lets a backtest be rerun on exactly the data it first used?', 'Keep each download as a content-addressed version and pin the run to it', 'Download the latest file before each rerun, since vendors correct errors over time', "Round every value to two decimals before computing the file's digest", 'A content-addressed version is identified by the digest of its bytes, so a run pinned to it reads the same data however the vendor later rewrites history, and a diff of versions shows what changed. The latest file is the one whose history changed, as Ljungqvist et al. documented for analyst recommendations. Rounding before hashing hides small changes instead of preserving the original data.'),
        ],
        "references": [
            ('Croushore & Stark 2001 · A real-time data set for macroeconomists', 'https://doi.org/10.1016/s0304-4076(01)00072-0'),
            ('Ljungqvist, Malloy & Marston 2009 · Rewriting History', 'https://doi.org/10.1111/j.1540-6261.2009.01484.x'),
            ('Shumway 1997 · The Delisting Bias in CRSP Data', 'https://doi.org/10.1111/j.1540-6261.1997.tb03818.x'),
        ],
        "terms": [
            ('Publication time', 'The moment a figure became public. A backtest decision may use a record only if its publication time, and its effective time where it has one, is no later than the decision.'),
            ('Vintage', 'The values of a data series as they stood on a given date, before later revisions. A real-time data set keeps every vintage.'),
            ('Survivorship bias', 'The overstatement that comes from studying only the firms that still exist, which drops the losses of firms that failed or delisted.'),
        ],
    },
    {
        "id": '43.7',
        "part": 2,
        "title": 'Replication and robustness: what a failed replication teaches',
        "objective": 'Distinguish reproduction, replication and robustness checks, quantify how weighting, publication decay, costs and statistical power change a replicated result, and decide what a failed replication does and does not show.',
        "principle": r"""Lesson 10.11 challenged a strategy with predeclared perturbations, and Lesson 43.2 separated reproducing a computation from replicating a claim. This lesson asks what a replication can establish, and why a failed one is evidence that needs its own analysis.

**Kinds of replication.** A *reproduction* reruns the original data and code. A *statistical replication* applies the same method to new data: another period, market or universe. A *robustness check* keeps the data and changes one reasonable choice, such as weighting, breakpoints, costs or the sample start. A *conceptual replication* tests the same economic idea with a different design. Each answers a different question, and a report should say which one it ran.

**What the large replications found.** Three studies frame the debate in finance, and they disagree.
- Hou, Xue and Zhang (2020) rebuilt 452 anomalies. With microcaps mitigated through NYSE breakpoints and value-weighted returns, 65% of them could not clear the single-test hurdle of an absolute t-statistic of 1.96.
- McLean and Pontiff (2016) studied 97 predictors of cross-sectional returns and found portfolio returns 26% lower out of sample and 58% lower after publication. They read the 26% as an upper bound on the statistical bias from data mining and attribute the further decline to trading on the published result: up to about a quarter of an anomaly's in-sample return may be bias, and about a third more is lost once it is known.
- Jensen, Kelly and Pedersen (2023) reach a more positive conclusion with a Bayesian model of factor replication. They find that most factors can be replicated, that they cluster into a small number of themes, that they work out of sample in a large data set covering 93 countries, and that the large number of factors strengthens rather than weakens the evidence.

The disagreement is partly about method, a hurdle on each anomaly's t-statistic alone against a posterior that pools information across related factors, and partly about construction choices such as weighting and breakpoints. A reader should know both positions before calling an anomaly dead or alive.

**Weighting is a choice that can reverse a sign.** Herndon, Ash and Pollin (2014) replicated an influential study of public debt and growth and identified coding errors, the selective exclusion of available data and an unconventional weighting of summary statistics. Weighting matters whenever groups contribute unequal numbers of observations. With group means $\bar r_g$ and counts $n_g$,
$$\bar r_{\text{group}}=\frac1G\sum_g\bar r_g,\qquad \bar r_{\text{period}}=\frac{\sum_g n_g\,\bar r_g}{\sum_g n_g},$$
and the two can differ in sign when a small group has an extreme mean.

**A failed replication can be a power failure.** If a strategy's true annual Sharpe ratio is $S$ and a replication has $Y$ years of independent data, then, under the i.i.d. normal large-sample approximation, the t-statistic of its mean return is approximately normal with mean $S\sqrt{Y}$ and unit variance. A two-sided test at level $\alpha$ rejects with probability
$$\text{power}=1-\Phi\big(z_{1-\alpha/2}-S\sqrt Y\big)+\Phi\big(-z_{1-\alpha/2}-S\sqrt Y\big),$$
and reaching a power of one minus $\beta$ needs $Y=\big((z_{1-\alpha/2}+z_{1-\beta})/S\big)^2$ years. Modest true Sharpe ratios need decades of data, so most honest replications of a real but modest effect on a few years of data will "fail".

**Costs are part of the claim.** A net return is the gross return minus trading costs, turnover times the cost per unit traded, minus financing such as borrow fees for short positions. A replication that adds costs the original omitted is not contradicting it; it is answering the question the original should have asked.""",
        "case": r"""Cedar checks HMQ against the replication literature and adds the costs Kestrel left out.

**Evidence.** The weighting example, the 0.60% premium and the HMQ series are a synthetic experiment. The study findings quoted in the Principle are historical observations reported by their authors.

**Step 1: weighting.** In an invented panel, group A contributes 16 periods averaging 3.0% and group B contributes 2 periods averaging −6.0%. Weighting each group equally gives (3.0 − 6.0)/2 = −1.50%; weighting each period equally gives (16 × 3.0 − 2 × 6.0)/18 = 2.00%. One choice of weights turns a positive average into a negative one, which is why a replication must state its weights and test the other.

**Step 2: publication decay as a base rate.** If an anomaly earned a hypothetical 0.60% a month in its original sample, McLean and Pontiff's average proportions put it at 0.444% out of sample and 0.252% after publication. These are averages across 97 predictors, a base rate for expectations, not a forecast for any one strategy.

**Step 3: costs, planted defect (d).** Kestrel's backtest charges nothing. HMQ trades 48% of its value a month, and Cedar charges 25 bp per unit traded, so costs take 0.48 × 0.25 = 0.12% a month, or 1.44% a year. On the claimed 24-month extract (the same extract Lesson 43.9 audits), the mean falls from 0.5867% to 0.4667% a month, 20.5% of the claimed mean, and because a constant charge leaves the standard deviation unchanged, the annualized Sharpe ratio falls from 1.82 to 1.44. HMQ holds stocks long only, so there is no borrow fee to add.

**Step 4: power.** Suppose HMQ's true annual Sharpe ratio were 0.5 and a replicator had 5 years of new data. The expected t-statistic is $S\sqrt{Y}=0.5\times\sqrt{5}$, about 1.118, and a two-sided 5% test rejects with probability 0.201. Four replications in five, 0.799 of them, would "fail" although the effect is real. Reaching 80% power would take 31.4 years of data.""",
        "workflow": r"""**Tools.** Power and sample size take a few lines of scipy, and the robustness grid is a loop over one choice at a time:

```python
import numpy as np
from scipy import stats

def replication_power(sharpe_annual, years, alpha=0.05):
    mean_t = sharpe_annual * np.sqrt(years)
    z = stats.norm.ppf(1 - alpha / 2)
    return stats.norm.sf(z - mean_t) + stats.norm.cdf(-z - mean_t)

def years_for_power(sharpe_annual, power=0.80, alpha=0.05):
    return ((stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)) / sharpe_annual) ** 2

print(replication_power(0.5, 5), years_for_power(0.5))   # about 0.201 and 31.4
```

For each robustness check, change one choice, rerun, and record the result beside the baseline: weighting (equal, value, capped value), breakpoints (all stocks or NYSE-only), universe filters, sample start and end, costs, and the data vintage. Keep the failed variants in the report.

**What Quanta supports.** At `/research`, a single-asset analogue of a strategy can be rerun under changed costs, sample length or parameters, though not from a different start date: synthetic data begin on 2 January 2020 and an imported file is read from its first bar, and the transaction-cost stress reports a break-even cost. Forking an experiment copies its specification into a new one for a robustness variant. New parameter values, code or data under the same strategy name add to its trial count, while changed costs do not. Cross-sectional weighting and breakpoint choices cannot be run there, because the backtester trades one asset, long or cash. Run them on your own computer.

**Diagnostics.**
- Before calling a replication a failure, compute its power for the effect size the original claimed and for a smaller, more plausible one.
- Report the replicated estimate with its confidence interval, not only whether it crossed 1.96: an interval that contains both zero and the original estimate is uninformative.
- Check whether the original and the replication differ in weighting, universe, period, costs or data vintage before comparing their numbers.

**When the model fails.** A failed replication does not by itself show that the original was wrong, and what it shows depends on which claim it tests. Suppose a replicator rebuilds HMQ on 5 new years and finds a t-statistic of 1.1. Against the claim as stated, an annual Sharpe ratio of 1.8, that is strong evidence: the expected t-statistic would be 4.025 and a two-sided 5% test would reject with power 0.981, so a t of 1.1 contradicts the published figure. It cannot rule out a modest real effect: at a true Sharpe ratio of 0.5 the expected t-statistic is 1.118 and the power 0.201, so 0.799 of honest replications would miss. The replication may also differ in its choices. HMQ's are equal weighting, a 60-name universe, the 2010–2021 period, zero costs, restated fundamentals and survivors only. Change one at a time: costs alone take the extract's Sharpe ratio from 1.82 to 1.44, and Lesson 43.9 applies the rest in turn. A failed replication counts against the original only when it uses the original's own choices, had the power to detect the claimed effect, and produced an interval that excludes the original estimate; even then it counts against the claim as stated, not against every smaller effect.

**What to report.** Which kind of replication was run, every choice that differs from the original, the power for the claimed and for a plausible effect, the estimate with its interval, the costs and their basis, and every variant tried.""",
        "formula": '\\bar r_{\\text{group}}=\\frac1G\\sum_g\\bar r_g\\ \\ne\\ \\bar r_{\\text{period}}=\\frac{\\sum_g n_g\\bar r_g}{\\sum_g n_g},\\qquad \\text{power}=1-\\Phi\\big(z_{1-\\alpha/2}-S\\sqrt Y\\big)+\\Phi\\big(-z_{1-\\alpha/2}-S\\sqrt Y\\big),\\qquad r^{\\text{net}}=r^{\\text{gross}}-\\tau\\,c-b',
        "language": 'python',
        "code": r"""from math import exp, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

# (i) Weighting: group A has 16 periods averaging 3.0%, group B 2 periods averaging -6.0%.
na = 16
ma = 3.0
nb = 2
mb = -6.0
print("Group-weighted mean percent:", f"{(ma + mb) / 2:.2f}")
print("Period-weighted mean percent:", f"{(na * ma + nb * mb) / (na + nb):.2f}")

# (ii) McLean-Pontiff proportions on a hypothetical premium of 0.60% a month.
premium = 0.60
print("Premium out of sample, percent a month:", f"{premium * (1 - 0.26):.3f}")
print("Premium after publication, percent a month:", f"{premium * (1 - 0.58):.3f}")

# (iii) Planted defect (d): HMQ's claimed 24-month extract, before and after costs.
claimed = [2.12, 0.82, -0.88, 1.62, 0.52, 1.92, -1.28, 1.22, 0.62, 1.72, -0.68, 1.42,
           0.32, 1.52, -1.48, 1.82, 0.42, 1.02, -1.08, 1.32, 0.22, 1.12, -1.18, 0.92]
n = len(claimed)
m = sum(claimed) / n
ss = 0.0
for x in claimed:
    ss += (x - m) ** 2
sd = sqrt(ss / (n - 1))
turnover = 0.48
cost_per_unit = 0.25
cost = turnover * cost_per_unit
print("Cost drag, percent a month:", f"{cost:.2f}")
print("Cost drag, percent a year:", f"{cost * 12:.2f}")
print("Claimed mean, percent a month:", f"{m:.4f}")
print("Net mean, percent a month:", f"{m - cost:.4f}")
print("Claimed annualized Sharpe ratio:", f"{m / sd * sqrt(12):.2f}")
print("Net annualized Sharpe ratio:", f"{(m - cost) / sd * sqrt(12):.2f}")
print("Share of the claimed mean lost to costs percent:", f"{cost / m * 100:.1f}")

# (iv) Power: a true annual Sharpe ratio of 0.5 tested on 5 years.
sr = 0.5
years = 5
z975 = 1.959963985
z80 = 0.841621234
et = sr * sqrt(years)
power = (1 - phi(z975 - et)) + phi(-z975 - et)
print("Expected t-statistic:", f"{et:.3f}")
print("Power of a two-sided 5% test:", f"{power:.3f}")
print("Share of honest replications that fail:", f"{1 - power:.3f}")
print("Years for 80% power:", f"{((z975 + z80) / sr) ** 2:.1f}")

# The same five years tested against the claim as stated, an annual Sharpe ratio of 1.8.
sr_claim = 1.8
et_claim = sr_claim * sqrt(years)
power_claim = (1 - phi(z975 - et_claim)) + phi(-z975 - et_claim)
print("Expected t-statistic at the claimed 1.8:", f"{et_claim:.3f}")
print("Power at the claimed 1.8:", f"{power_claim:.3f}")""",
        "expected": None,
        "task": "Rework the lesson with changed inputs. (1) Group A has 12 periods averaging 2.5% and group B 3 periods averaging −4.0%: compute the group-weighted and period-weighted means. (2) Apply McLean and Pontiff's proportions to a hypothetical premium of 0.45% a month. (3) Charge HMQ's claimed 24-month extract for a turnover of 60% a month at 25 bp per unit traded: give the monthly and annual cost, the net mean, the claimed and net annualized Sharpe ratios and the share of the mean lost. (4) For a true annual Sharpe ratio of 0.8 tested on 10 years, give the expected t-statistic, the power of a two-sided 5% test, the share of honest replications that would fail, and the years needed for 80% power. Then explain when a failed replication should count against an original result.",
        "solution": "(1) Group-weighted: (2.5 − 4.0)/2 = −0.75%; period-weighted: (12 × 2.5 − 3 × 4.0)/15 = 1.20%. (2) Out of sample 0.45 × 0.74 = 0.333% a month; after publication 0.45 × 0.42 = 0.189%. (3) Costs are 0.60 × 0.25 = 0.15% a month, 1.80% a year. The mean falls from 0.5867% to 0.4367% a month, 25.6% of the claimed mean, and the annualized Sharpe ratio from 1.82 to 1.35, since the standard deviation is unchanged. (4) The expected t-statistic is 0.8 × √10 = 2.530, the power is 0.716, so 0.284 of honest replications would fail, and 80% power needs ((1.96 + 0.8416)/0.8)² = 12.3 years. A failed replication should count against the original only when three conditions hold: the replication had enough power to detect the effect the original claimed (and preferably a smaller, plausible one); it used the original's own choices of weighting, universe, period, costs and data, or showed that the result is weak under each of them changed one at a time; and its estimate's confidence interval excludes the original estimate rather than merely including zero. Otherwise the failure may reflect low power or a different question.",
        "questions": [
            ('Country A spends 19 years in a debt category with average growth of 2.5%; country B spends 1 year there with growth of −7.5%. What are the country-weighted and the year-weighted average growth rates?', '−2.5% and 2.0%', '2.0% and −2.5%', '−2.5% and 2.5%', "Country-weighted: (2.5 − 7.5)/2 = −2.5%, because each country counts once. Year-weighted: (19 × 2.5 − 7.5)/20 = 40/20 = 2.0%, because each year counts once. The pair 2.0% and −2.5% swaps the two labels, and the pair −2.5% and 2.5% ignores country B's year in the year-weighted mean. One country-year can flip the sign when groups are weighted equally."),
            ('An anomaly published with t = 3.4 is replicated on a new five-year sample and gives t = 1.3. What can be concluded from this alone?', 'Too little to judge: a five-year test has low power for a modest effect', "The original was a false positive, because the replication's t is below 1.96", 'The anomaly was traded away after publication, because its t-statistic fell', "A five-year replication of a modest effect has low power, so t = 1.3 is a common outcome even if the effect is real, and the replication may also differ in weighting, universe or period. A t below 1.96 in a low-powered test does not make the original a false positive; that needs a powered test under the original's choices. Decay after publication is one possible explanation, consistent with McLean and Pontiff's averages, but two t-statistics cannot establish it."),
            ("A strategy's true annual Sharpe ratio is 0.4. Using a t-statistic of about S√Y for Y years, how many years of data give an 80% chance that a two-sided 5% test rejects (z = 1.96 and 0.8416)?", 'about 49 years', 'about 24 years', 'about 7 years', 'Y = ((1.96 + 0.8416)/0.4)² = 7.004² = 49.06, so about 49 years; strictly, power at 49 whole years is 0.7995, and 50 years reach 80%. The answer of about 24 years uses only the 1.96 term, (1.96/0.4)² = 24.0, which gives 50% power, not 80%. The answer of about 7 years forgets to square: 7.004 is the square root of the number of years needed.'),
            ('A long-short strategy grosses 0.70% a month. It trades 60% of its value a month at 20 bp per unit traded and pays a borrow fee of 0.05% a month. What is its net monthly return?', '0.53%', '0.58%', '0.41%', 'Trading costs are 0.60 × 0.20 = 0.12% and borrow adds 0.05%, so the net return is 0.70 − 0.12 − 0.05 = 0.53%. The figure 0.58% omits the borrow fee. The figure 0.41% charges the turnover twice, as if 60% turnover meant 60% bought plus 60% sold, when turnover already counts the value traded.'),
        ],
        "references": [
            ('Hou, Xue & Zhang 2020 · Replicating Anomalies', 'https://doi.org/10.1093/rfs/hhy131'),
            ('McLean & Pontiff 2016 · Does Academic Research Destroy Stock Return Predictability?', 'https://doi.org/10.1111/jofi.12365'),
            ('Jensen, Kelly & Pedersen 2023 · Is There a Replication Crisis in Finance?', 'https://doi.org/10.1111/jofi.13249'),
            ('Herndon, Ash & Pollin 2014 · Does high public debt consistently stifle economic growth? A critique of Reinhart and Rogoff', 'https://doi.org/10.1093/cje/bet075'),
        ],
        "terms": [
            ('Statistical replication', 'Applying the original method to new data, such as another period or market, to see whether the result holds.'),
            ('Robustness check', 'Rerunning an analysis on the same data with one reasonable choice changed, such as weighting, breakpoints, costs or the sample start.'),
            ('Statistical power', 'The probability that a test rejects the null when a given effect is real. A replication with low power often fails even when the original effect exists.'),
        ],
    },
    {
        "id": '43.8',
        "part": 2,
        "title": 'Research reports and performance presentation: linking, fees, backtests',
        "objective": 'Write a research report that links returns geometrically, shows gross and net results with their fee basis, keeps theoretical and actual performance apart, and uses the GIPS provisions as an honesty checklist without claiming compliance.',
        "principle": r"""Lesson 10.13 built honest tables and charts, Lesson 10.15 wrote a balanced conclusion, and Lesson 26.7 introduced the GIPS standards. This lesson assembles a research report that a sceptical reader can audit, and draws a hard line between performance a strategy earned and performance a backtest computed.

**What a research report contains.** A report on a quantitative claim states, in order: the claim and when it was registered; the data and their versions; the strategy and its version; every trial and how many there were; the costs and their basis; the uncertainty, including out-of-sample and deflation evidence; the limitations; and the decision, with what would change it. Each number in the summary must trace to a versioned run.

**Time-weighted linking.** Returns over consecutive periods compound, so the return over $T$ periods is
$$R_{1:T}=\prod_{t=1}^{T}(1+r_t)-1,\qquad R^{\text{ann}}=(1+R_{1:T})^{P/T}-1,$$
with $P$ periods a year. The arithmetic sum of returns is not a return, and the gap grows with volatility. A time-weighted return removes the effect of external cash flows by linking sub-period returns, which is why it measures a strategy rather than an investor's timing of contributions.

**Gross and net.** A fee $f$ charged each period lowers each return, $r^{\text{net}}_t=r_t-f$, and the linked net return is $\prod_t(1+r_t-f)-1$. That is not the linked gross return minus the summed fee, because fees also forgo compounding. A report states which costs a figure is net of: trading costs, financing, management and performance fees.

**Theoretical and actual performance.** A backtest's returns are theoretical: no money earned them. Real-money returns are actual. The two answer different questions, and joining them in one series lets the theoretical part, which was selected with hindsight, dilute the actual part, which was not. Backtests that were overfitted tend to disappoint out of sample, as Bailey, Borwein, López de Prado and Zhu (2014) show, so the actual record is the evidence that matters most.

**GIPS awareness, not compliance.** The Global Investment Performance Standards for Firms (2020) are a firm-wide undertaking. Provision 1.A.1 says that compliance must be met on a firm-wide basis and cannot be met for a composite, a pooled fund or a single portfolio. Provision 1.A.8 forbids a firm that does not meet every applicable requirement from claiming compliance "except for" something, or making any statement that suggests partial compliance. Provision 1.A.7 forbids false or misleading performance information. Provision 1.A.27 forbids linking actual performance to historical theoretical performance. When a GIPS report includes theoretical performance as supplemental information, Section 4.C requires the firm to disclose that the results are theoretical, to describe the methodology, including whether it is a backtest, to disclose whether fees and transaction costs were deducted, and to label the figures clearly as supplemental. This lesson uses those provisions as a checklist for honesty. Nothing in it, and nothing in a Quanta research note, makes a report GIPS compliant, and a course report should make no statement about compliance at all.""",
        "case": r"""Cedar drafts its report on HMQ and checks how Kestrel presented its numbers.

**Evidence.** All returns and fees are a synthetic experiment. The GIPS provisions quoted in the Principle are documented standards.

**Step 1: link and net a short extract.** A four-month extract of gross monthly returns reads 4%, −3%, 2% and 5%, and a fictional fee of 0.25% is charged each month. The arithmetic sum is 8.00%, but the linked gross return is $R=1.04\times0.97\times1.02\times1.05-1=8.0425\%$. The linked net return is $R^{\text{net}}=1.0375\times0.9675\times1.0175\times1.0475-1=6.9861\%$, so the fee costs 1.0563 points over four months, slightly more than the 1.00 points of fees charged, because each fee also forgoes compounding.

**Step 2: the report's skeleton.** Cedar's report states HMQ's claim and Kestrel's dates, the dataset versions Cedar rebuilt from, the 40 trials in the log, costs of 0.12% a month on 48% turnover, the DSR and the rebuild comparison, the limitations of synthetic extracts, and a decision.

**Step 3: planted defect (f).** An illustrative marketing summary from Kestrel, separate from the extracts audited in Lesson 43.9, shows a single "five-year record" of 9.61% a year. Cedar takes it apart: three backtest years at 15% a year, 52.09% cumulative, and two live years at 2% a year, 4.04% cumulative. Linked, they give 58.23% over five years, 9.61% a year, a figure that no investor earned and that gives the backtest three fifths of the weight. Reported correctly, the backtest's 15.00% a year appears as theoretical, supplemental information with its method and costs, and the live record's 2.00% a year appears on its own as the actual result.

**Step 4: ongoing monitoring.** How unusual is the live record if the backtest were true? Suppose the backtest's annual returns had a volatility of 10%. Two live years averaging 2% against a backtest mean of 15% give a rough z-statistic of $(2-15)/(10/\sqrt2)=-1.838$, and a live record this weak would have a one-sided probability of 0.0330. The check is rough: it treats the 15% backtest mean as known, ignoring both its three-year estimation error and its selection from 40 trials, so it is a trigger for review, not a test. That is the kind of monitoring trigger Lesson 43.5 asked for: the next report must ask whether the backtest still describes the strategy.""",
        "workflow": r"""**Tools.** Linking and netting take one line each in numpy:

```python
import numpy as np

gross = np.array([0.04, -0.03, 0.02, 0.05])
fee = 0.0025                                         # charged each month
gross_linked = np.prod(1 + gross) - 1                # 0.080425
net_linked = np.prod(1 + gross - fee) - 1            # 0.069861
backtest_annual, live_annual = 0.15, 0.02
# Never publish this figure; it is computed only to show what linking hides.
linked_annual = ((1 + backtest_annual) ** 3 * (1 + live_annual) ** 2) ** (1 / 5) - 1   # 0.0961
```

With pandas, `(1 + returns).prod() - 1` links a series, and `returns.resample("YE").apply(lambda r: (1 + r).prod() - 1)` gives calendar-year returns from a monthly series with a date index.

**A report template.** Use one section per question: the claim and its registration date; the method, with dataset and strategy versions, the parameter grid, costs and validation; results gross and net, with theoretical and actual performance in separate, labelled tables; out-of-sample and deflation evidence; robustness; risks and red-team findings; the conclusion and decision; limitations; and provenance, with every digest.

**What Quanta's research note provides.** An experiment at `/research` exports a research note as Markdown or standalone HTML. Its sections are the hypothesis with its registration date, the method (dataset and version, strategy and version, grid, costs, validation and stress settings), the results, out-of-sample validation, robustness, the research red team, the conclusion and decision, the limitations (the learner's text, then every warning and failure, then a caveat about the data source) and a provenance table of fingerprints. The HTML prints to PDF from the browser. Every note ends with the statement that research quality is not investment quality and that the note is not investment advice. Quanta has no live trading, so every return in a note is theoretical by construction; label it that way when you reuse it.

**Diagnostics.**
- Recompute every headline figure by linking, from the monthly series, and compare.
- Check that gross and net figures sit side by side, with the fee and cost basis stated.
- Search the summary for any series that spans both a backtest and a live period.
- Check that the report says nothing about compliance with any standard.

**When the model fails.** The linked figure is the failure. Kestrel's 9.61% a year is arithmetically correct and still misleading: it blends 15% of theoretical returns, chosen after 40 trials, with 2% of actual returns, and gives the backtest three fifths of the weight. A reader who sees 9.61% expects about that much from the next year, while the only evidence earned with real money, the two live years, points to 2%, and the monitoring check gives that live record a probability of 0.0330 if the backtest were true. For a firm that claims compliance with the GIPS standards, Provision 1.A.27 forbids exactly this link, and Provision 1.A.7 extends the ban on misleading performance information to all of its materials; Kestrel is not said to claim compliance, so here the provisions serve as an honesty checklist. The repair is presentational and costs nothing: show 15.00% labelled as theoretical, supplemental information with its method and cost basis, show 2.00% as the actual record, and never compute the blend for publication.

**What to report.** Linked gross and net returns with the fee basis, theoretical and actual results in separate labelled tables, the monitoring statistic comparing live with backtest, and no statement about compliance.""",
        "formula": 'R_{1:T}=\\prod_{t=1}^{T}(1+r_t)-1,\\qquad R^{\\text{net}}_{1:T}=\\prod_{t=1}^{T}(1+r_t-f)-1,\\qquad R^{\\text{ann}}=(1+R_{1:T})^{P/T}-1',
        "language": 'python',
        "code": r"""from math import exp, log, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

# A four-month extract of gross monthly returns, and a fictional fee of 0.25% a month.
gross = [0.04, -0.03, 0.02, 0.05]
fee = 0.0025
g = 1.0
nt = 1.0
s = 0.0
for r in gross:
    g = g * (1 + r)
    nt = nt * (1 + r - fee)
    s += r
print("Sum of gross monthly returns percent:", f"{s * 100:.2f}")
print("Linked gross return percent:", f"{(g - 1) * 100:.4f}")
print("Linked net return percent:", f"{(nt - 1) * 100:.4f}")
print("Fee drag over four months, points:", f"{(g - nt) * 100:.4f}")

# Planted defect (f): three backtest years at 15% and two live years at 2%.
bt = 0.15
live = 0.02
cum_bt = (1 + bt) ** 3
cum_live = (1 + live) ** 2
linked = exp(log(cum_bt * cum_live) / 5) - 1
print("Backtest cumulative, 3 years, percent:", f"{(cum_bt - 1) * 100:.2f}")
print("Live cumulative, 2 years, percent:", f"{(cum_live - 1) * 100:.2f}")
print("Linked cumulative, 5 years, percent:", f"{(cum_bt * cum_live - 1) * 100:.2f}")
print("Linked annualized return percent:", f"{linked * 100:.2f}")
print("Backtest annual return, reported separately, percent:", f"{bt * 100:.2f}")
print("Live annual return, reported separately, percent:", f"{live * 100:.2f}")
print("Weight of the backtest in the linked figure:", f"{3 / 5:.2f}")

# Ongoing monitoring: how unusual is the live record if the backtest were the truth?
# A rough check on annual returns: backtest mean 15%, annual volatility 10%, two live years averaging 2%.
vol = 0.10
z = (live - bt) / (vol / sqrt(2))
print("Live versus backtest z-statistic:", f"{z:.3f}")
print("One-sided probability of a live record this weak:", f"{phi(z):.4f}")""",
        "expected": None,
        "task": "Rework the report checks with changed inputs. (1) A five-month extract of gross monthly returns reads 3%, −2%, 1.5%, 4% and −1%, with a fictional fee of 0.30% a month: give the arithmetic sum, the linked gross and net returns and the fee drag. (2) A summary links four backtest years at 13% a year with one live year at −1%: give the backtest's cumulative return, the linked five-year cumulative return and the linked annualized figure. (3) With a backtest volatility of 9% a year, compute the monitoring z-statistic for the one live year and its one-sided probability. Then write the two sentences that should replace the linked figure in the summary, and say why the report must not describe itself as compliant with any standard.",
        "solution": '(1) The arithmetic sum is 5.50%. The linked gross return is 1.03 × 0.98 × 1.015 × 1.04 × 0.99 − 1 = 5.4867%, and the linked net return is 1.027 × 0.977 × 1.012 × 1.037 × 0.987 − 1 = 3.9301%, a fee drag of 1.5566 points against 1.50 points charged. (2) The backtest\'s cumulative return is 1.13⁴ − 1 = 63.05%. Linked with the live year, the five-year cumulative return is 1.13⁴ × 0.99 − 1 = 61.42%, or 10.05% a year: a figure that suggests a strategy earning ten percent when its only actual year lost 1%. (3) z = (−1 − 13)/(9/√1) = −1.556, with a one-sided probability of 0.0599: weak live results, not yet decisive on one year alone. Replacement sentences: "Theoretical (backtested) performance, presented as supplemental information: 13.0% a year over four years, net of the stated trading costs and before management fees, computed by the method described in the appendix." and "Actual performance: −1.0% over the first live year." The report must not describe itself as compliant because compliance with the GIPS standards can only be met on a firm-wide basis, a firm that does not meet every applicable requirement may not suggest partial compliance, and a course report is not a firm\'s presentation; it can follow the provisions as a checklist for honesty while stating nothing about compliance.',
        "questions": [
            ('Three monthly gross returns are 2%, −1% and 3%, and a fee of 0.20% is charged each month. What are the linked gross and net returns?', '4.01% gross, 3.39% net', '4.00% gross, 3.40% net', '4.01% gross, 3.41% net', 'Gross: 1.02 × 0.99 × 1.03 − 1 = 4.01%. Net: 1.018 × 0.988 × 1.028 − 1 = 3.39%. The pair 4.00% and 3.40% adds the returns and the fees instead of linking them. The pair 4.01% and 3.41% links the gross returns and then subtracts the 0.60 points of fees at the end, which ignores the compounding the fees forgo.'),
            ('A firm meets most of the requirements of the GIPS standards but not all of them. What may it say about compliance?', 'Nothing that indicates compliance or partial compliance', 'That it complies except for the requirements it has missed', 'That its calculation method is consistent with the standards', 'Provision 1.A.8 forbids a firm that does not meet all applicable requirements from stating that it complies "except for" something, or from making any other statement that may indicate compliance or partial compliance. Statements that a calculation methodology is "in accordance" or "consistent" with the standards are also prohibited.'),
            ('A summary links four backtest years at 12% a year with one live year at −3% into a single five-year record. What annualized figure does the link produce?', '8.83%', '9.00%', '4.50%', 'The linked figure is (1.12⁴ × 0.97)^(1/5) − 1 = 1.5263^0.2 − 1 = 8.83%. The figure 9.00% averages the five annual returns arithmetically, (4 × 12 − 3)/5. The figure 4.50% averages the two segments as if they were equally long. Whatever the arithmetic, the link itself is the error: actual and theoretical results must be shown separately.'),
            ('A course report includes a backtest and six months of real-money results. Which presentation meets the standard of this lesson?', 'Backtest labelled theoretical and net of stated costs, live shown apart', 'Backtest and live results linked into one record, with a methods footnote', 'Backtest called GIPS compliant, because its returns are net of all fees', 'The backtest is theoretical, so it is labelled as such, with its method and the costs it is net of, and the later results are shown separately. Linking the two blends hindsight-selected and later results into one misleading figure, footnote or not. No course report can be GIPS compliant, and netting fees has nothing to do with compliance, which is firm-wide.'),
        ],
        "references": [
            ('CFA Institute · Global Investment Performance Standards (GIPS) for Firms 2020', 'https://www.gipsstandards.org/wp-content/uploads/2021/03/2020_gips_standards_firms.pdf'),
            ('Bailey, Borwein, López de Prado & Zhu 2014 · Pseudo-Mathematics and Financial Charlatanism: The Effects of Backtest Overfitting on Out-of-Sample Performance', 'https://doi.org/10.1090/noti1105'),
        ],
        "terms": [
            ('Time-weighted return', 'A return computed by linking sub-period returns geometrically, which removes the effect of external cash flows so that it measures the strategy rather than the timing of contributions.'),
            ('Theoretical performance', 'Returns that no money earned, such as backtested or model results. They must be labelled as such and kept apart from actual performance.'),
            ('Net-of-fees return', 'A return after deducting the stated fees and costs in each period. Linked net returns differ from linked gross returns by an amount that is not the summed fees, because fees also change what compounds.'),
        ],
    },
    {
        "id": '43.9',
        "part": 3,
        "title": 'Capstone: audit and reproduce a fictional published strategy',
        "objective": 'Audit a published backtest end to end: reproduce it, rebuild it independently, quantify each planted defect, deflate for the trial count, separate theoretical from live results, and state a verdict on the claim as stated with what would change it.',
        "principle": r"""This capstone joins the course's tools into one audit. Each earlier lesson supplies a step, and the order matters, because every step changes the input to the next.
- **Governance (43.1).** Read the claim against a plan: which start date, universe, metric and trial family were fixed, and when?
- **Reproduction (43.2).** Rerun the publisher's own files and confirm that they produce the published numbers. This shows that the computation repeats, nothing more.
- **Independent rebuild (43.5, 43.6).** Rebuild the returns from the written specification and point-in-time data, with delisting returns, and compare them month by month with the publisher's.
- **Costs and robustness (43.7).** Charge realistic costs, then change one choice at a time.
- **Trial count (43.3, 43.4).** Count every configuration tried and deflate the rebuilt result for that search.
- **Presentation (43.8).** Report theoretical and actual results separately, never linked.

**Corrections interact.** The selection rule is not linear, so the effect attributed to each defect depends on the order of removal. Report the corrections cumulatively in a stated order and also one at a time from the fully corrected result, and say which defects matter most under both.

**Three verdicts, and what they mean.** Quanta's research registry records a decision of `trust`, `reject` or `inconclusive`, and an audit should use the same discipline. *Reject the claim as stated* means the published number does not survive correction: it is not a finding that the strategy has no edge. *Inconclusive* means the evidence cannot decide, for example because the trial log is missing, so that the deflation step rests on a guessed trial count. *Trust* requires a reproduction, an independent rebuild that matches within a tolerance fixed in advance, a deflated result that clears its bar, and an actual record presented on its own.

**Why open materials matter.** Chen and Zimmermann (2022) published open-source code and data that reproduce nearly all of the cross-sectional return predictors they studied, comparing their t-statistics with the original papers' results, and their open code and data make such reproduction routine for others. And when a publisher releases every variant's returns, White's (2000) Reality Check, like Romano–Wolf, can test the best of the search against a benchmark directly, by bootstrapping the maximum over all variants. Bailey, Borwein, López de Prado and Zhu (2014) show why the search must be disclosed at all: with enough trials, an impressive backtest is easy to find and tends to disappoint out of sample.

**Evidence.** Every number in this capstone is synthetic: the worksheet's 30-month extract and the project's generated data are constructed so that the six planted defects are known.""",
        "case": r"""Cedar's review desk completes its audit of HMQ on the 24-month extract Kestrel published, the same extract used in Lesson 43.7, with a claimed annualized Sharpe ratio of 1.82. It removes the defects in the order (b), (c), (d), (e), then deflates for (a) and treats (f) last.

**(b) Restated fundamentals.** Using first-release scores instead of restated ones lowers every third month, months 0, 3, …, 21 counting from 0, by 0.20 points: the Sharpe ratio falls by 0.20, to 1.62. Effects are differences of the displayed values.

**(c) Dropped delistings.** Putting back the delisting returns of four held names (−1.0, −1.2, −1.0 and −1.3 points in months 3, 10, 14 and 20, counting from 0) costs 0.73, to 0.89. This is the largest single effect, as the rebuild in Lesson 43.5 hinted.

**(d) Zero costs.** Charging 0.12% a month, from Lesson 43.7, costs 0.32, to 0.57.

**(e) The start date.** Kestrel's monthly working file, a separate extract from the annual returns studied in Lesson 43.1, shows six earlier months that the paper dropped. Rebuilt on the same corrected, net-of-cost basis, they read −1.4, 0.2, −0.9, 0.6, −1.1 and 0.3 percent. With them the 30-month Sharpe ratio is 0.26, a further 0.31 lower. The rebuilt series has a mean of 0.0933% a month, skewness −0.493 and kurtosis 2.090.

**(a) Forty trials.** On the full 144-month claim the 40-trial DSR is 0.973 (Lesson 43.4). On this 24-month extract the claimed returns already fall short: their PSR is 0.984, but with skewness −0.571, kurtosis 2.046 and an annual trial spread of 0.5, their DSR at N = 40 is 0.803. The rebuilt 30 months fail even before deflation, with a DSR of 0.656 at N = 1, and fall to 0.102 at N = 40.

**One correction at a time.** Undoing each correction alone from the corrected 0.26 gives 0.41 for the restated scores (+0.15), 0.77 for the dropped delisting returns (+0.51), 0.60 for zero costs, removed from all 30 months (+0.34), and 0.57 for the late start, the 24 months alone (+0.31). The delisting defect is the largest under both orderings.

**(f) The live record.** Six live months read 0.4, −1.3, 0.2, −0.7, 0.6 and −0.5 percent, an annualized Sharpe ratio of −1.02. Linked with the 30 rebuilt backtest months, the 36-month record shows 0.12, which hides the negative live result; Cedar reports the two separately.

**Verdict: reject the claim as stated.** The claimed 1.82 rebuilds to 0.26 before deflation, with a DSR of 0.102 at the logged trial count, and six live months cannot rescue it. The verdict is about the claim, not about whether a momentum–quality effect exists.""",
        "workflow": r"""**Running the full project.** The assignment below supplies a data generator with seed 4343. Work on your own computer with numpy, scipy, statsmodels and pandas, in this order:
1. Write and fingerprint the pre-analysis plan before generating any result.
2. Generate the data, record the NumPy version, the seed and the SHA-256 of the arrays, and keep both score versions with their publication months.
3. Build Kestrel's pipeline with all six planted switches and confirm that it reproduces the published-style headline: that is the reproduction.
4. Build the honest pipeline from your written specification: first-release scores, delisting returns kept, costs of 25 bp per unit of turnover, a start fixed by rule, the variant chosen by the plan, and the live months kept apart.
5. Remove the defects cumulatively and one at a time, and report every result.
6. Deflate: the DSR at N = 1 and N = 40 with the trial spread of the 40 variants, plus Holm or Romano–Wolf across them.
7. Write the report with the verdict, what would change it, and the limitations.

```python
import hashlib
import numpy as np
from scipy import stats

data = np.load("kestrel_hmq.npz")
print(np.__version__, hashlib.sha256(data["ret"].tobytes()).hexdigest()[:16])

def psr(monthly, sr_benchmark=0.0):
    monthly = np.asarray(monthly)
    sr = monthly.mean() / monthly.std(ddof=1)
    g3, g4 = stats.skew(monthly), stats.kurtosis(monthly, fisher=False)
    z = (sr - sr_benchmark) * np.sqrt(len(monthly) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return stats.norm.cdf(z)

universe = data["ret"][12:144].mean(axis=1)    # equal-weight universe, months 12 to 143, as a benchmark
# The generator has no market drift and about 1% of names delist each month at -60%, so the universe
# loses about 0.55% a month and its PSR is near zero: that is the design, not a coding error.
print("PSR of the equal-weight universe:", psr(universe))   # apply psr() to your rebuilt strategy too
```

**What Quanta can and cannot do here.** HMQ is cross-sectional, and `/research` backtests a single asset, long or cash, so the strategy itself cannot run there. You can register a single-asset analogue, such as a trend rule on one synthetic market, run it, use **Reproduce** to replay it on its pinned dataset version, and export the research note as Markdown or HTML for your appendix. Capstones are self-assessed against the rubric: in Quanta's lab challenges, a criterion without an automatic check is marked `self` and never counts as passed, and the same honesty applies here.

**When the model fails.** The audit itself can fail. A rerun of Kestrel's own files is `identical` and reproduces the claimed 1.82 to the last digit, because the restated scores, the missing delistings, the zero costs and the late start all sit inside the fingerprinted inputs. Only the independent rebuild from point-in-time data, which takes the figure to 0.26, and Kestrel's trial log, which supplies N = 40 and the DSR of 0.102, expose the defects. If Kestrel refuses the trial log, N becomes a guess. The verdict on defect (a) is then `inconclusive`: report the DSR across a grid of plausible trial counts, 0.656 at N = 1, 0.212 at N = 10, 0.102 at N = 40 and 0.063 at N = 100, rather than picking one; in the main audit, N = 40 came from the log. The overall verdict still stands on the data defects, because even at N = 1 the rebuilt DSR is far below 0.95. An auditor who skips the rebuild, or who borrows the publisher's cleaned files, reproduces the publisher's errors and calls them confirmed.

**What to report.** The plan's digest and date; the reproduction verdict; each defect's effect, cumulative and one at a time; the DSR with N and the trial spread; the live record on its own; the verdict on the claim as stated, what would change it, and the limitations.""",
        "formula": '\\Delta_k=SR\\big(\\text{corrections }1..k\\big)-SR\\big(\\text{corrections }1..k-1\\big),\\qquad \\text{DSR}=\\Phi\\!\\left(\\frac{(\\widehat{SR}-SR_0(N))\\sqrt{T-1}}{\\sqrt{1-g_3\\widehat{SR}+\\frac{g_4-1}{4}\\widehat{SR}^2}}\\right)',
        "language": 'python',
        "code": r"""from math import exp, sqrt

def phi(x):
    sign = 1.0
    z = x
    if z < 0:
        sign = -1.0
        z = -z
    t = 1.0 / (1.0 + 0.2316419 * z)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z * z) * poly)

def phi_inv(q):
    lo = -10.0
    hi = 10.0
    for i in range(60):
        mid = (lo + hi) / 2
        if phi(mid) < q:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2

# Kestrel's claimed 24-month extract of HMQ (percent a month).
claimed = [2.12, 0.82, -0.88, 1.62, 0.52, 1.92, -1.28, 1.22, 0.62, 1.72, -0.68, 1.42,
           0.32, 1.52, -1.48, 1.82, 0.42, 1.02, -1.08, 1.32, 0.22, 1.12, -1.18, 0.92]
dropped = [-1.4, 0.2, -0.9, 0.6, -1.1, 0.3]      # six earlier months, already rebuilt and net of costs
live = [0.4, -1.3, 0.2, -0.7, 0.6, -0.5]         # six live months, actual results
cost = 0.12

def delisting(i):
    if i == 3:
        return 1.0
    if i == 10:
        return 1.2
    if i == 14:
        return 1.0
    if i == 20:
        return 1.3
    return 0.0

def rebuilt(i, stage):
    x = claimed[i]
    if stage >= 1:
        if i % 3 == 0:
            x = x - 0.20                         # (b) point-in-time scores instead of restated ones
    if stage >= 2:
        x = x - delisting(i)                     # (c) delisting returns put back
    if stage >= 3:
        x = x - cost                             # (d) trading costs
    return x

def stats_of(stage, with_dropped, with_live):
    s = 0.0
    n = 0
    if with_dropped == 1:
        for x in dropped:
            s += x
            n += 1
    for i in range(24):
        s += rebuilt(i, stage)
        n += 1
    if with_live == 1:
        for x in live:
            s += x
            n += 1
    m = s / n
    m2 = 0.0
    m3 = 0.0
    m4 = 0.0
    if with_dropped == 1:
        for x in dropped:
            d = x - m
            m2 += d * d
            m3 += d * d * d
            m4 += d * d * d * d
    for i in range(24):
        d = rebuilt(i, stage) - m
        m2 += d * d
        m3 += d * d * d
        m4 += d * d * d * d
    if with_live == 1:
        for x in live:
            d = x - m
            m2 += d * d
            m3 += d * d * d
            m4 += d * d * d * d
    sd = sqrt(m2 / (n - 1))
    pop2 = m2 / n
    g3 = (m3 / n) / (pop2 ** 1.5)
    g4 = (m4 / n) / (pop2 * pop2)
    return [m, sd, m / sd * sqrt(12), g3, g4, n]

names = ["Claimed", "(b) point-in-time scores", "(c) delisting returns", "(d) trading costs"]
prev = 0.0
for stage in range(4):
    st = stats_of(stage, 0, 0)
    print(f"{names[stage]}: annualized Sharpe ratio", f"{st[2]:.2f}")
    if stage > 0:
        # effects are differences of the displayed (rounded) values, so they add up as shown
        print(f"Effect of {names[stage]}:", f"{round(st[2], 2) - round(prev, 2):.2f}")
    prev = st[2]
full = stats_of(3, 1, 0)
print("(e) with the six dropped months, 30 months: annualized Sharpe ratio", f"{full[2]:.2f}")
print("Effect of (e) the dropped months:", f"{round(full[2], 2) - round(prev, 2):.2f}")
print("Rebuilt monthly mean percent:", f"{full[0]:.4f}")
print("Rebuilt skewness:", f"{full[3]:.3f}")
print("Rebuilt kurtosis:", f"{full[4]:.3f}")

# One correction undone at a time, starting from the fully corrected 30 months.
def corrected(i, skip):
    x = claimed[i]
    if skip != 1:
        if i % 3 == 0:
            x = x - 0.20
    if skip != 2:
        x = x - delisting(i)
    if skip != 3:
        x = x - cost
    return x

def sharpe_undo(skip):
    # skip 1 = (b), 2 = (c), 3 = (d); undoing (d) removes the cost from all 30 months
    s = 0.0
    n = 0
    for x in dropped:
        y = x
        if skip == 3:
            y = x + cost
        s += y
        n += 1
    for i in range(24):
        s += corrected(i, skip)
        n += 1
    m = s / n
    ss = 0.0
    for x in dropped:
        y = x
        if skip == 3:
            y = x + cost
        ss += (y - m) ** 2
    for i in range(24):
        ss += (corrected(i, skip) - m) ** 2
    return m / sqrt(ss / (n - 1)) * sqrt(12)

undo_names = ["", "(b)", "(c)", "(d)"]
for k in [1, 2, 3]:
    u = sharpe_undo(k)
    print(f"Undo {undo_names[k]} alone: annualized Sharpe ratio", f"{u:.2f}")
    print(f"Effect of undoing {undo_names[k]} alone:", f"{round(u, 2) - round(full[2], 2):+.2f}")
u_e = stats_of(3, 0, 0)[2]
print("Undo (e) alone, 24 months: annualized Sharpe ratio", f"{u_e:.2f}")
print("Effect of undoing (e) alone:", f"{round(u_e, 2) - round(full[2], 2):+.2f}")

# (a) Deflate for the trial count, on the claimed extract and on the rebuilt 30 months.
g = 0.5772156649015329

def dsr_of(st, N):
    sr = st[0] / st[1]
    denom = sqrt(1 - st[3] * sr + (st[4] - 1) / 4 * sr * sr)
    sr0 = 0.0
    if N > 1:
        sd_m = 0.5 / sqrt(12)
        sr0 = sd_m * ((1 - g) * phi_inv(1 - 1 / N) + g * phi_inv(1 - 1 / (N * exp(1))))
    return phi((sr - sr0) * sqrt(st[5] - 1) / denom)

claim = stats_of(0, 0, 0)
print("(a) Claimed extract skewness:", f"{claim[3]:.3f}")
print("(a) Claimed extract kurtosis:", f"{claim[4]:.3f}")
print("(a) Claimed extract PSR:", f"{dsr_of(claim, 1):.3f}")
print("(a) Claimed extract DSR with N = 40:", f"{dsr_of(claim, 40):.3f}")
for N in [1, 10, 40, 100]:
    print(f"(a) DSR with N = {N}:", f"{dsr_of(full, N):.3f}")

# (f) The live record, alone and (wrongly) linked to the backtest.
ls = 0.0
for x in live:
    ls += x
lm = ls / 6
lss = 0.0
for x in live:
    lss += (x - lm) ** 2
print("(f) live 6 months: annualized Sharpe ratio", f"{lm / sqrt(lss / 5) * sqrt(12):.2f}")
linked = stats_of(3, 1, 1)
print("(f) backtest and live linked, 36 months: annualized Sharpe ratio", f"{linked[2]:.2f}")

# Failure: a rerun of Kestrel's own files reproduces the claim exactly.
print("Rerun of Kestrel's files: annualized Sharpe ratio", f"{stats_of(0, 0, 0)[2]:.2f}")
print("Verdict: reject the claim as stated")""",
        "expected": None,
        "task": r"""Write Cedar's audit report on a fictional strategy whose data you generate yourself.

**Start with the worksheet.** Suppose a realistic cost is 0.08% a month instead of 0.12%, and the six dropped months, rebuilt net of costs, read −0.9, 0.4, −0.6, 0.8, −0.7 and 0.5 percent. Recompute every step of the chain, the DSR at N = 1 and N = 40, and the linked 36-month figure, and say whether the verdict changes.

**Then run the project.** Generate the data with this script (NumPy 2.5.3 gave a SHA-256 for `ret` that begins `6a2b989ab8f44bee`; record yours, because a different NumPy version, build or machine may produce a different stream):

```python
import hashlib
import numpy as np

rng = np.random.default_rng(4343)
T, LIVE, N = 144, 24, 60                    # backtest months, live months, slots in the universe
rho, beta, vol = 0.9, 0.004, 0.08           # score persistence, score effect, idiosyncratic volatility
M = T + LIVE
score = np.empty((M, N))                    # score published at the end of month t (first release)
restated = np.full((M, N), np.nan)          # that score as restated, published in month t + 6 (5% of cells)
ret = np.empty((M, N))                      # return in month t on positions set at the end of month t - 1
sec = np.empty((M, N), dtype=int)           # security id in each slot during month t
delisted = np.zeros((M, N), dtype=bool)     # True in the month a security delists (return -0.60)
s = rng.standard_normal(N)
ids = np.arange(N)
next_id = N
for t in range(M):
    b = beta if t < T else 0.0              # the live months carry no true score effect
    r = b * s + vol * rng.standard_normal(N)
    out = rng.random(N) < 0.02 / (1.0 + np.exp(1.7 * s))   # about 1% a month; low scores delist more
    r = np.where(out, -0.60, r)
    ret[t], sec[t], delisted[t] = r, ids, out
    if t > 0:                               # restate 5% of last month's scores toward this month's surprise
        flip = rng.random(N) < 0.05
        restated[t - 1] = np.where(flip, score[t - 1] + 0.5 * (r - b * score[t - 1]) / vol, np.nan)
    s = rho * s + np.sqrt(1 - rho ** 2) * rng.standard_normal(N)
    s = np.where(out, rng.standard_normal(N), s)            # an entrant takes each delisted slot
    ids = ids.copy()
    ids[out] = np.arange(next_id, next_id + int(out.sum()))
    next_id += int(out.sum())
    score[t] = s
print(np.__version__, hashlib.sha256(ret.tobytes()).hexdigest()[:16])
np.savez("kestrel_hmq.npz", score=score, restated=restated, ret=ret, sec=sec, delisted=delisted)
```

The strategy holds, each month, the top fraction q of names ranked by the average of each security's last L published scores, equally weighted, with L in {1, 3, 6, 12} and q in {0.10, 0.15, …, 0.55}: 40 variants. The reference figures rest on five conventions. Turnover is the sum of the absolute changes in target weights, security by security, buys plus sells, with no adjustment for drift, and costs are 25 bp per unit of turnover. The first month of any evaluation pays for building the portfolio from cash. A security with fewer than L published scores, such as an entrant, averages the scores it has. Kestrel's variant and start month are chosen jointly, as the pair with the highest Sharpe ratio. The 24 live months are actual results (first-release scores, delisting returns kept and costs charged) and start from cash at month 144. Build Kestrel's version with all six planted switches: restated scores used as if known, delisting returns dropped (a held name that delists vanishes from that month's average), zero costs, the best of the 40 variants, the best start month among months 12, 15, …, 45, and the 24 live months linked to the backtest. Then build your own audit from a specification you write first. Optionally, register a single-asset analogue at `/research`, reproduce it and export its note. Score your report against this rubric; each criterion earns full marks only when its evidence is in the report or its appendix, and no mark depends on the verdict being favourable to the strategy.

1. **Pre-analysis plan.** Dated and fingerprinted before any result, fixing the hypothesis, universe, start rule, metric, trial family, decision rule and stop rule.
2. **Reproduction.** Kestrel's pipeline reproduces its headline from the generated data, with the NumPy version, seed, data digest and environment recorded and the reproduction verdict stated.
3. **Six defects, each with its effect.** Restatement, delistings, costs, variant selection, start date and linking are each found and quantified, cumulatively in a stated order and one at a time.
4. **Trial count and deflation.** The 40 trials are disclosed, the DSR is reported at N = 1 and N = 40 with the trial spread, and Holm or Romano–Wolf is applied across the variants.
5. **Point-in-time and delisting checks.** First-release and restated scores are compared, every delisting return is kept, and the timing of each input is checked against the decision date.
6. **Presentation.** Theoretical and live results appear separately, costs are shown with their basis, and the report makes no claim of compliance with any standard.
7. **What would change the verdict.** The report states the evidence that would move it to `trust` or `inconclusive`, including how many live years a powered test would need, and lists its limitations.
8. **Rerunnable.** A second person or a clean environment reruns the plan, script and lockfile and obtains the same digests and figures.""",
        "solution": "Worksheet variant: the chain is 1.82 claimed, 1.62 after (b), 0.89 after (c), 0.68 after costs of 0.08% (an effect of −0.21) and 0.54 with the six dropped months (−0.14), on a rebuilt mean of 0.1853% a month with skewness −0.578 and kurtosis 2.292. The DSR is 0.787 at N = 1 and 0.203 at N = 40; the live record is still −1.02, and the linked 36-month figure 0.36. The verdict does not change: the claim as stated does not survive, and deflation for 40 trials leaves no support. Project, reference implementation (NumPy 2.5.3, data digest beginning 6a2b989ab8f44bee): Kestrel's pipeline picks L = 1, q = 0.15 and a start at month 45, for an annualized Sharpe ratio of 1.43. Removing the defects cumulatively gives 1.12 with first-release scores, 1.02 with delisting returns kept, 0.85 with costs and 0.66 with the start fixed at month 12. One at a time from the corrected 0.66: restated scores alone give 0.96, dropped delisting returns 0.82, zero costs 0.84 and the late start 0.85, while Kestrel's chosen variant gives 0.66 against 0.38 for the variant a plan fixed in advance (L = 6, q = 0.20). Linking behaves differently: Kestrel's linked record, 1.35, sits slightly below its backtest's 1.43, but it presents 24 live months whose true score effect is zero inside a 1.35 record; on their own, starting from cash at month 144, those months show 0.97 (0.98 if the backtest portfolio is carried into them), by luck, since the generator gives the score no effect then. Across the 40 honest variants the Sharpe ratios run from −0.53 to 0.67 with a spread of 0.32. The chosen variant's DSR falls from 0.98 at N = 1 to 0.45 at N = 40, and Holm over the 40 variants gives the best one (t = 2.22, a normal two-sided p-value of 0.026; Student's t with 131 degrees of freedom gives 0.028) an adjusted p-value of 1.00. How robust the design is, measured on seeds 4344 to 4363 with each switch applied alone to the corrected result: restated scores flattered in 19 of 20 (seed 4361 reverses, by −0.022); missing delisting returns in 19 (seed 4348 ties, because no held name delisted); zero costs in all 20; the late start in 14 (seeds 4346, 4350, 4351, 4352 and 4357 tie because Kestrel's best start was month 12, and seed 4359 reverses); the variant choice in 11 (seeds 4344, 4345, 4346, 4351, 4355, 4357, 4358, 4361 and 4363 reverse); and linking raised the live record in all 20. Your figures will differ in detail, so report what your data show. Verdict: reject the claim as stated, and call the underlying effect inconclusive. The generator does contain a modest true effect in the backtest months, which an honest 132-month audit cannot establish at the 0.95 bar once the 40 trials are counted: that is the difference between rejecting a claim and finding no effect. A full-marks report contains the dated plan with its digest, the reproduction with versions and digests, a table of every correction cumulative and one at a time, the DSR at both trial counts with Holm or Romano–Wolf results, the point-in-time and delisting checks, separate theoretical and live tables with costs, a section on what would change the verdict with a power calculation (for a true Sharpe ratio of 0.66 about 18 years of live data for 80% power), the limitations, and a note that a second person reran it.",
        "questions": [
            ("A strategy's monthly returns have a mean of 0.80% and a standard deviation of 2.0%. An audit charges costs of 0.15% a month, which leave the standard deviation unchanged. What is the annualized Sharpe ratio after costs?", '1.13', '1.39', '0.87', "After costs the mean is 0.65%, so the annualized Sharpe ratio is 0.65/2.0 × √12 = 1.13. The figure 1.39 is the ratio before costs, 0.80/2.0 × √12. The figure 0.87 charges the costs twice, (0.80 − 0.30)/2.0 × √12, as if each month's cost applied to both the buy and the sell side separately."),
            ("A rerun of a publisher's own files reproduces its claimed Sharpe ratio exactly. What does that establish?", 'That the computation repeats, not that its data or trial count are right', 'That the claim is replicated, since the same numbers came out on a second run', 'That the data are point in time, because the dataset digests match exactly', "A rerun on the publisher's files repeats the publisher's computation, including any restated data, missing delistings or undisclosed trials inside those files. Getting the same numbers twice is a reproduction; replication needs new data or an independent rebuild, and matching digests prove only that the bytes are the same, not when the information in them became available."),
            ('An audit rebuilds a 36-month record with a monthly mean of 0.30% and a monthly standard deviation of 1.5%, with skewness 0 and kurtosis 3. What is its probabilistic Sharpe ratio against zero?', '0.879', '0.578', '1.000', 'The monthly Sharpe ratio is 0.30/1.5 = 0.2, so z = 0.2 × √35/√(1 + 0.5 × 0.2²) = 1.172 and PSR = Φ(1.172) = 0.879. The figure 0.578 forgets the √(T − 1) factor. The figure 1.000 uses the annualized Sharpe ratio of 0.69 with monthly observations, mixing units.'),
            ('A publisher refuses to release its trial log. How should an auditor treat the multiple-testing part of the verdict?', 'Report it as inconclusive and show the DSR across plausible trial counts', 'Assume a single trial, since the publisher reported no other configuration', "Use Quanta's trial count for the strategy's name in place of the missing log", "Without the log, N is unknown, so the deflation step cannot decide; the honest report shows the DSR over a range of plausible N and states which conclusions hold across all of them. Assuming one trial silently accepts the publisher's framing, and Quanta's trial count covers only configurations run on the platform by one owner under one strategy name, not the publisher's own search."),
        ],
        "references": [
            ('Bailey, Borwein, López de Prado & Zhu 2014 · Pseudo-Mathematics and Financial Charlatanism: The Effects of Backtest Overfitting on Out-of-Sample Performance', 'https://doi.org/10.1090/noti1105'),
            ('Chen & Zimmermann 2022 · Open Source Cross-Sectional Asset Pricing', 'https://doi.org/10.1561/104.00000112'),
            ('White 2000 · A Reality Check for Data Snooping', 'https://doi.org/10.1111/1468-0262.00152'),
        ],
        "terms": [
            ('Claim as stated', 'The specific published result, with its numbers, sample and conditions. Rejecting it means that result does not survive correction, not that no effect exists.'),
            ('Independent rebuild', "A reconstruction of a strategy's returns from its written specification and independently sourced data, without the publisher's code or cleaned files."),
            ('Inconclusive verdict', 'A decision that the evidence cannot settle the question, for example because a needed input such as the trial log is missing.'),
        ],
    },
]

APPLICATIONS = [
    ('43.1', 'ml_pipeline', 'The case describes a stock-ranking model whose preprocessing and feature selection must be learned on training data only. A pre-analysis plan applies the same rule to the researcher: the pipeline, the holdout and the decision rule are fixed before the holdout is scored.', 'A fictional team freezes its ranking pipeline and plans to score it once on a 24-month holdout. Its plan accepts the model only if the holdout t-statistic of the information coefficient exceeds the hurdle implied by prior odds of 4 to 1 and a 5% posterior bound. The holdout gives t = 2.6. Compute the minimum Bayes factor and the bound, and state the decision.', 'The minimum Bayes factor is exp(−2.6²/2) = exp(−3.38) = 0.0340. The posterior odds of the null are at least 4 × 0.0340 = 0.1362, so P(null | data) is at least 0.1199, well above 5%. Equivalently, 2.6 is below the hurdle of 2.943 that this prior implies, so the plan does not accept the model. The limitation: the bound assumes the holdout was scored once with a pipeline frozen in advance. If the team re-tuned after a first look, 2.6 is no longer the statistic of a single pre-chosen test, and even this bound understates the probability of the null.'),
    ('43.2', 'model_release', 'The case stresses that a model file is only part of a release: preprocessing, feature order, dependency versions and input assumptions also decide what the model outputs. Fingerprinting each of those inputs is what lets a reloaded model be checked against its training-time behaviour.', 'A fictional team reloads its stock-ranking model after a library upgrade and scores three reference rows. Before the upgrade the scores are 0.6120345170, 0.4875112030 and 0.5532088460; after it they are 0.6120345170, 0.4875112030 and 0.5532088462. A second change also reorders two input columns, and the second score becomes 0.4410973520. Apply a relative tolerance of 1e-9 to each comparison and give the verdicts.', "After the upgrade only the third score moves, by 2e-10 on 0.5532088462, a relative gap of 3.6e-10, so the reload is equivalent but not identical. After the column swap the second score moves by 0.0464138510 on 0.4875112030, a relative gap of 0.0952, so the verdict is different: the model now computes something else, and the cause is the feature order, which no digest covers unless the feature order is part of the fingerprinted configuration. The limitation: three reference rows can miss a change elsewhere in the input space, and a tolerance check says nothing about whether the model file itself came from a trusted source, which scikit-learn's persistence guidance treats as a separate risk."),
    ('43.3', 'factors', "The case uses published factor definitions to ask whether a fund's returns reflect common exposures or something left unexplained. A desk that tests the alphas of several funds, or of several variants of one strategy, is testing a family, and the alphas' t-statistics are correlated through shared exposures.", "A fictional desk regresses five fictional funds' monthly returns on the market, size and value factors and finds alpha t-statistics of 2.9, 2.2, 1.8, 1.1 and 0.4. Compute the two-sided normal p-values and the Holm and Benjamini–Hochberg adjusted p-values, and say how many funds show an alpha at the 5% level under each.", "The p-values are 0.0037, 0.0278, 0.0719, 0.2713 and 0.6892. Holm gives 0.0187, 0.1112, 0.2156, 0.5427 and 0.6892, and BH gives 0.0187, 0.0695, 0.1198, 0.3392 and 0.6892, so both methods find an alpha for the first fund only; the second fund's raw 0.0278 does not survive either correction. The limitation: these are U.S. research factors, not a model of another market, and the five alphas share exposures, so a Romano–Wolf test would need the funds' return series to resample jointly; the normal p-values also ignore serial correlation in the residuals."),
    ('43.4', 'ml_pipeline', 'The case describes a stock-ranking model whose preprocessing must be learned on training data only. Tuning such a model over many configurations is a multiple-testing problem as well as a leakage problem, and the deflated Sharpe ratio prices the first while purging and embargoes address the second.', "A fictional team tuned 25 configurations of its ranking model. The best has an annual Sharpe ratio of 1.4 over 96 months, monthly skewness −0.3 and kurtosis 4.5, and the 25 configurations' annual Sharpe ratios have a standard deviation of 0.6. Compute the expected best annual Sharpe ratio of 25 noise trials and the deflated Sharpe ratio.", "In monthly units the Sharpe ratio is 1.4/√12 = 0.4041 and the spread 0.6/√12 = 0.1732, so the expected best of 25 noise trials is 1.198 a year. The z-statistic is (0.4041 − 0.3459) × √95/√(1 + 0.3 × 0.4041 + 0.875 × 0.4041²) = 0.505, and the DSR is 0.693, against a PSR of 1.000: the tuning, not the market, explains much of the result. The limitation: the DSR assumes the 25 trials are the whole search and their spread is honest; it cannot see leakage from preprocessing fitted on the full sample, which is the case's main pitfall and which raises every configuration's Sharpe ratio at once."),
    ('43.5', 'model_release', 'The case stresses that a model file is only part of a release: preprocessing, feature order, dependency versions and input assumptions also decide its output. An independent validator who reimplements the preprocessing from the written specification tests exactly those parts.', "A fictional team hands its stock-ranking model to a validator, who reimplements the preprocessing from the specification and scores eight holdout stocks. The developer's expected-return forecasts exceed the validator's by 0, 1, 0, 14, 0, 0, 13 and 1 bp. The team's own policy sets a tolerance of 5 bp for this tier. Count the breaches, compute the mean difference and the two-sided sign test, and state the finding.", 'Two forecasts breach the 5 bp tolerance (14 and 13 bp), so a finding is raised; the mean difference is 3.625 bp. Four forecasts differ, all with the developer higher, giving a sign-test p-value of 2 × 2⁻⁴ = 0.125, which alone would not be convincing. The validator traces both breaches to a feature that the release standardizes with statistics from a different window than the specification states, a preprocessing mismatch of the kind the case warns about. The limitation: eight rows cover a small part of the input space and give the sign test little power, so the validator should rerun the comparison on a large holdout before closing the finding.'),
    ('43.6', 'alfred', "The case describes ALFRED's historical vintages, which let a researcher tell the latest revised value apart from the value published at an earlier decision date. A macro signal backtested on latest values uses numbers that were not known when the trades would have been made.", 'A fictional growth series shows first-quarter growth first released at 2.1% on 28 April, revised to 1.6% on 28 May and to 1.2% on 25 June. A rule holds equities when the latest known growth figure exceeds 1.5%. Find the value known and the position on 15 May, 15 June and 15 July, and compare with a backtest that uses the latest value, 1.2%, at every date.', 'As of 15 May the known value is 2.1%, so the rule holds equities; as of 15 June it is 1.6%, still above 1.5%, so it holds; as of 15 July it is 1.2%, so it is out. A backtest on the latest value, 1.2%, is out on all three dates, so it misses exactly the two months in which the signal was live and reports results for a strategy nobody could have run. The limitation: vintages give the release date but not the time of day, so a decision taken on a release day may still use a figure that arrived after its cut-off, and revisions that are partly predictable make even vintage-correct backtests sensitive to how the revision process is modelled.'),
    ('43.7', 'factors', 'The case audits returns against published factor definitions, which fix choices such as breakpoints and value weighting. A desk that rebuilds a factor with different choices is running a robustness check, and its result can differ for reasons that have nothing to do with whether the factor is real.', 'A fictional desk rebuilds a long-short value factor over 120 months. Equal-weighted, it averages 0.60% a month with a monthly standard deviation of 3.0%; value-weighted, it averages 0.30% with a standard deviation of 3.3%. Compute both t-statistics as mean times √120 over the standard deviation, and say what the difference suggests.', "The equal-weighted t-statistic is 0.60 × √120/3.0 = 2.19 and the value-weighted one is 0.30 × √120/3.3 = 1.00, so the factor clears 1.96 only when small stocks get the same weight as large ones. That pattern is what Hou, Xue and Zhang's microcap treatment targets: an effect concentrated in small, costly-to-trade stocks can look strong equal-weighted and vanish value-weighted. The limitation: these are U.S.-style research definitions, not a model of another market, and the simple t-statistics ignore autocorrelation and the trading costs that small stocks would add."),
    ('43.8', 'reporting', 'The case asks for a strategy report that someone who did not build the strategy can read, borrowing the GIPS emphasis on fair representation and full disclosure. Linking, netting and the separation of theoretical from actual results are where such reports most often mislead.', "A fictional desk reports a quarter of gross monthly returns of 1.5%, −0.8% and 2.2% with a fee of 0.15% a month, and its summary also links a two-year backtest at 11% a year with one live year at 4%. Compute the quarter's linked gross and net returns and the three-year linked annual figure, and say how the summary should present the record instead.", "The quarter's linked gross return is 1.015 × 0.992 × 1.022 − 1 = 2.90%, and its linked net return is 1.0135 × 0.9905 × 1.0205 − 1 = 2.45%. The linked three-year figure is (1.11² × 1.04)^(1/3) − 1 = 8.62% a year, which blends a theoretical 11% with an actual 4%; the summary should show 11% as theoretical, supplemental information with its method and cost basis and 4% as the actual record, side by side and never linked. The limitation: following these practices does not make the report GIPS compliant, which only a firm can be and only on a firm-wide basis, and one quarter and one live year are far too short to judge the strategy."),
    ('43.9', 'reporting', 'The case asks for a report that someone who did not build the strategy can rely on, borrowing the GIPS emphasis on fair representation and full disclosure. An audit report is that hand-off in its sharpest form: the reader must be able to see each correction, the trial count and the live record without trusting the author.', "A fictional manager's deck claims an annualized Sharpe ratio of 1.5 over eight years. Cedar's rebuild with point-in-time data, delisting returns and costs gives 0.4; the manager's log shows 25 configurations, and the deflated Sharpe ratio at that count is 0.31. The manager also shows 18 live months at 0.2. Write the decision line, say how the record should be presented, and compute how many years of live data would give 80% power to detect a true Sharpe ratio of 0.4.", "Decision: reject the claim as stated, because 1.5 rebuilds to 0.4 and the deflated Sharpe ratio of 0.31 at the logged 25 configurations is far below 0.95. The rebuilt backtest appears as theoretical, supplemental information with its method and costs, and the 18 live months at 0.2 appear separately, never linked. Detecting a true Sharpe ratio of 0.4 with 80% power at the 5% level needs ((1.96 + 0.8416)/0.4)² = 49.1 years of live data, so the live record cannot settle the question soon. The limitation: the report can follow GIPS-style disclosure without establishing GIPS compliance, which only a firm can claim on a firm-wide basis, and Cedar's rebuild rests on its own data choices, which another team might make differently."),
]
