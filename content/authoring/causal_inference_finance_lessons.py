"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 38.1-38.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_causal_inference_finance.py."""

LESSONS = [
    {
        "id": '38.1',
        "part": 1,
        "title": 'Potential outcomes, DAGs and identification',
        "objective": 'Define a causal estimand with potential outcomes, split a naive comparison into the effect on the treated plus selection bias, and use a DAG and the back-door criterion to decide whether an adjustment set identifies the effect before you estimate anything.',
        "principle": r"""Lesson 3.12 described endogeneity as a correlation between a regressor and the error term, and Lessons 3.24 and 3.25 gave two designs that escape it: instrumental variables and difference-in-differences. This course starts one step earlier. Before any regression, a causal study has to say which quantity it wants and which assumptions turn that quantity into a function of data that can actually be observed. That step is identification. An estimator applied to a quantity that is not identified is precise about the wrong thing, and no sample size repairs it.

**Potential outcomes.** Following Rubin (1974), give every unit two outcomes. For stock $i$, $Y_i(1)$ is the quoted spread it would have if it joined a liquidity programme and $Y_i(0)$ the spread it would have if it did not; the unit effect is $\tau_i=Y_i(1)-Y_i(0)$. With treatment indicator $D_i$, the data reveal only $Y_i=D_iY_i(1)+(1-D_i)Y_i(0)$. Holland (1986) called this the fundamental problem of causal inference: one of the two outcomes is always missing, so unit effects are never observed, and causal claims are claims about averages over a stated population. Three averages answer three different questions:
- the average treatment effect, $\tau_{ATE}=E[Y(1)-Y(0)]$: every stock joins, against none;
- the effect on the treated, $\tau_{ATT}=E[Y(1)-Y(0)\mid D=1]$: what the programme did for the stocks that joined;
- the effect on the untreated, $\tau_{ATU}=E[Y(1)-Y(0)\mid D=0]$: what extending it to the others would do.

The notation already carries an assumption, the stable unit treatment value assumption (SUTVA): a stock's outcome depends only on its own treatment, and the treatment comes in one version. Market making strains the first half. A dealer who commits capital to quote programme stocks may quote other stocks less, so untreated outcomes move too. Where that interference is plausible, the estimand has to be redefined at the level of the dealer or of the whole market.

**The naive comparison, decomposed.** Add and subtract $E[Y(0)\mid D=1]$, the spread the joiners would have had without the programme, which is never observed:
$$\underbrace{E[Y\mid D=1]-E[Y\mid D=0]}_{\text{naive difference}}=\underbrace{E[Y(1)-Y(0)\mid D=1]}_{\tau_{ATT}}+\underbrace{E[Y(0)\mid D=1]-E[Y(0)\mid D=0]}_{\text{selection bias}}$$
The second term measures how the joiners differed from everyone else before any treatment. Random assignment makes $D$ independent of $(Y(0),Y(1))$, so the bias is zero and the naive difference equals both the ATT and the ATE. Without randomization the bias has no reason to be small, and its sign is not known in advance.

**Identification by adjustment.** Suppose that within groups defined by covariates $X$ assignment is as good as random, which is **unconfoundedness**, $(Y(0),Y(1))\perp D\mid X$, and that every group contains both joiners and non-joiners, which is **overlap**: $P(D=1\mid X=x)$ lies strictly between 0 and 1 for every $x$. Then
$$E[Y(d)]=\sum_x E[Y(d)\mid X=x]\,P(x)=\sum_x E[Y(d)\mid D=d,X=x]\,P(x)=\sum_x E[Y\mid D=d,X=x]\,P(x).$$
The middle step uses unconfoundedness, the last uses $Y=Y(d)$ whenever $D=d$, and overlap guarantees that every conditional mean exists. The ATE weights the stratum contrasts by $P(X=x)$; the ATT weights them by $P(X=x\mid D=1)$. Unconfoundedness cannot be checked in the data, because $E[Y(0)\mid D=1,X]$ is never observed. Overlap can be checked, and must be.

**DAGs make the adjustment set explicit.** A directed acyclic graph draws each variable as a node and each direct cause as an arrow. Three local shapes govern what to condition on:
- a **fork**, $D\leftarrow X\rightarrow Y$, where $X$ is a confounder: the path carries a non-causal association, and conditioning on $X$ blocks it;
- a **chain**, $D\rightarrow M\rightarrow Y$, where $M$ is a mediator: the path carries part of the effect, and conditioning on $M$ removes that part from a total-effect estimate;
- a **collider**, $D\rightarrow C\leftarrow U$: the path carries nothing until you condition on $C$ or on a descendant of $C$, which opens it and makes $D$ and $U$ dependent.

Pearl's (1995) back-door criterion turns these shapes into a test. A set $Z$ identifies the effect of $D$ on $Y$ if no member of $Z$ is a descendant of $D$ and $Z$ blocks every path between $D$ and $Y$ that begins with an arrow into $D$. The adjustment formula then holds with $X=Z$. Imbens (2020) compares the two languages: potential outcomes are explicit about the estimand and the assignment mechanism, while DAGs are explicit about which conditional independences a design assumes. He concludes that much empirical work in economics is closer in spirit to the potential-outcome perspective. This course uses both, the graph to choose $Z$ and the potential outcomes to say what is being estimated.""",
        "case": r"""**Evidence.** Synthetic experiment: both potential outcomes of every stock are planted, so the true effects are known exactly and no historical data are involved.

Cedar Capital's market-structure desk studies the Nusa Exchange liquidity programme, a fictional obligation under which a designated market maker quotes a stock continuously in return for a fee rebate. Eight stocks are in scope. Four large caps, L1 to L4, would have a quoted spread of 14 bps without the programme; four small caps, S1 to S4, would have 32 bps. The programme narrows a large cap's spread by 1 bp and a small cap's by 4 bps, so $Y(1)$ is 13 bps and 28 bps. Sign-up is voluntary, and L1, L2, L3 and S1 joined.

**Step 1: the estimands.** The ATE averages all eight unit effects, (4 × (−1) + 4 × (−4))/8 = −2.5 bps. The ATT averages the four joiners, (3 × (−1) + (−4))/4 = −1.75 bps. The ATU averages the other four, ((−1) + 3 × (−4))/4 = −3.25 bps. The programme helps most where it is used least, so the three estimands differ by almost a factor of two.

**Step 2: what the data show.** The joiners' observed mean spread is (13 + 13 + 13 + 28)/4 = 16.75 bps and the non-joiners' is (14 + 32 + 32 + 32)/4 = 27.5 bps. The naive difference is −10.75 bps, more than four times the ATE.

**Step 3: the decomposition.** Without the programme the joiners would have averaged (14 + 14 + 14 + 32)/4 = 18.5 bps, against 27.5 bps for the non-joiners, so the selection bias is 18.5 − 27.5 = −9.0 bps. The ATT of −1.75 plus the bias of −9.0 reproduces the naive −10.75 exactly. Most of the naive gap is a size effect: large caps had tight spreads before the programme, and they joined more often.

**Step 4: the graph and the adjustment set.** Size causes sign-up (three of four large caps joined, against one of four small caps) and causes spreads. The graph is $\text{size}\rightarrow D$, $\text{size}\rightarrow Y$ and $D\rightarrow Y$, and the set $\{\text{size}\}$ satisfies the back-door criterion: the programme does not cause size, and size blocks the only back-door path. Overlap holds, with propensities of 0.75 for large caps and 0.25 for small caps.

**Step 5: estimate by adjustment.** Within large caps the contrast is 13 − 14 = −1 bp, and within small caps 28 − 32 = −4 bps. Weighting by the population shares 0.5 and 0.5 gives an adjusted ATE of −2.5 bps; weighting by the joiners' shares 0.75 and 0.25 gives an adjusted ATT of −1.75 bps. Both match the truth because in these planted data untreated spreads are identical within each size group, so unconfoundedness given size holds by construction. Real data do not announce that, and the failure analysis below shows what the same arithmetic reports when it is false.""",
        "workflow": r"""**Tools.** Draw the graph before touching the data, then let the graph choose the adjustment set. For discrete strata the adjustment formula is a group-by (pandas 3.0, statsmodels 0.15):

```python
import pandas as pd
import statsmodels.formula.api as smf

df = pd.DataFrame({
    "size": ["large"] * 4 + ["small"] * 4,
    "d": [1, 1, 1, 0, 1, 0, 0, 0],
    "y": [13.0, 13.0, 13.0, 14.0, 28.0, 32.0, 32.0, 32.0],
})
cells = df.groupby(["size", "d"])["y"].mean().unstack("d")
effect = cells[1] - cells[0]                                   # large -1, small -4
p_x = df["size"].value_counts(normalize=True)                  # P(X = x)
p_x_treated = df.loc[df["d"] == 1, "size"].value_counts(normalize=True)
print("ATE", (effect * p_x).sum())                             # -2.5
print("ATT", (effect * p_x_treated).sum())                     # -1.75
print(df.groupby("size")["d"].mean())                          # overlap: 0.75, 0.25
ols = smf.ols("y ~ d + C(size)", data=df).fit(cov_type="HC1")
print(ols.params["d"])                                         # -2.5 here, by coincidence
```

The additive regression in the last two lines does not estimate the ATE in general. It weights each stratum's contrast by its size times the variance of treatment within it, $p_s(1-p_s)$. Both strata here have $p_s(1-p_s)=0.1875$, so it returns −2.5 by coincidence; Lesson 38.7 returns to these weights. With many covariates the same formula is estimated by weighting or matching on the propensity score $e(x)=P(D=1\mid X=x)$: fit it with `sklearn.linear_model.LogisticRegression` and weight each stock by $D/\hat e(X)+(1-D)/(1-\hat e(X))$.

**Diagnostics.**
- Check overlap first. Tabulate propensities by stratum, and trim or redefine the population wherever they reach 0 or 1; an estimate outside the region of overlap is an extrapolation.
- Compare pre-programme spreads of joiners and non-joiners within strata. A gap there is direct evidence of selection that size did not absorb.
- Audit the timing of every control. A variable that sign-up can affect, such as quoted depth under the programme, is a mediator or a collider, never a valid control.
- Ask how sign-up was decided. The graph is a claim about an institution, and the people who ran the sign-up know arrows the data cannot show.

**When the model fails.** Keep the eight stocks but change S1's untreated spread from 32 to 26 bps: the one small cap that joined was already the most liquid small cap, perhaps because its own dealer pushed it to join. Its treated spread is 26 − 4 = 22 bps. The small-cap contrast becomes 22 − 32 = −10 bps instead of −4, the naive difference becomes −12.25 bps, and the adjusted ATE becomes (−1 − 10)/2 = −5.5 bps against a true ATE that is still −2.5. Nothing in the data used here, size, sign-up and one post-programme spread per stock, flags the problem: overlap still holds, the strata look the same, and the arithmetic is unchanged. A pre-programme spread for each stock would reveal it, with S1 at 26 bps against 32 for the other small caps, which is why the second diagnostic above matters. Without such a variable, only a design that removes the choice (Lessons 38.2 to 38.5) would catch it. A second failure comes from conditioning on a collider. Suppose invitations had been random, so that L1, L2, S1 and S2 joined, and that the analyst kept only stocks still in the exchange's liquidity index, which drops any stock whose spread exceeds 30 bps. The full sample gives the correct −2.5 bps (20.5 against 23.0). The survivors give +6.5 bps (20.5 against 14.0): the screen removed the small-cap non-joiners and kept the small-cap joiners. Survival depends on treatment and on size, so conditioning on it made treatment and size dependent among the survivors, even though the invitations were random. On the self-selected data the same screen turns −10.75 into +2.75 bps. Both signs are wrong.

**What to report.** State the estimand (ATE, ATT or ATU) and the population it refers to; the graph and the adjustment set, with a reason for every variable you included or left out; the range of the propensities; and, in plain words, the unconfoundedness assumption the estimate rests on, naming the variable you most fear is missing.""",
        "formula": 'E[Y\\mid D=1]-E[Y\\mid D=0]=\\tau_{ATT}+\\big(E[Y(0)\\mid D=1]-E[Y(0)\\mid D=0]\\big),\\qquad E[Y(d)]=\\sum_x E[Y\\mid D=d,X=x]\\,P(X=x)',
        "language": 'python',
        "code": r"""import numpy as np

# Eight fictional Nusa Exchange stocks: L1-L4 (large caps), then S1-S4 (small caps).
# Both potential outcomes are planted, in basis points of quoted spread.
large = np.array([1, 1, 1, 1, 0, 0, 0, 0])
y0 = np.array([14.0, 14.0, 14.0, 14.0, 32.0, 32.0, 32.0, 32.0])
tau = np.array([-1.0, -1.0, -1.0, -1.0, -4.0, -4.0, -4.0, -4.0])
y1 = y0 + tau
d = np.array([1, 1, 1, 0, 1, 0, 0, 0])   # L1, L2, L3 and S1 joined

def avg(v, mask):
    return sum(v * mask) / sum(mask)

def observed(dd, u0, u1):
    return dd * u1 + (1 - dd) * u0

# Step 1: the estimands, from the planted potential outcomes.
print("ATE (bps):", round(np.mean(tau), 2))
print("ATT (bps):", round(avg(tau, d), 2))
print("ATU (bps):", round(avg(tau, 1 - d), 2))

# Steps 2-3: the naive comparison and its decomposition.
y = observed(d, y0, y1)
print("Mean spread of joiners (bps):", round(avg(y, d), 2))
print("Mean spread of non-joiners (bps):", round(avg(y, 1 - d), 2))
naive = avg(y, d) - avg(y, 1 - d)
print("Naive difference (bps):", round(naive, 2))
print("Joiners' untreated mean (bps):", round(avg(y0, d), 2))
bias = avg(y0, d) - avg(y0, 1 - d)
print("Selection bias (bps):", round(bias, 2))
print("ATT plus selection bias (bps):", round(avg(tau, d) + bias, 2))

# Steps 4-5: adjust for size, the back-door set.
def adjusted(dd, yy):
    e_large = avg(yy, dd * large) - avg(yy, (1 - dd) * large)
    e_small = avg(yy, dd * (1 - large)) - avg(yy, (1 - dd) * (1 - large))
    p = np.mean(large)
    q = sum(dd * large) / sum(dd)
    return [e_large, e_small, p * e_large + (1 - p) * e_small, q * e_large + (1 - q) * e_small]

print("Propensity, large caps:", round(avg(d, large), 2))
print("Propensity, small caps:", round(avg(d, 1 - large), 2))
adj = adjusted(d, y)
print("Large-cap contrast (bps):", round(adj[0], 2))
print("Small-cap contrast (bps):", round(adj[1], 2))
print("Adjusted ATE (bps):", round(adj[2], 2))
print("Adjusted ATT (bps):", round(adj[3], 2))

# Failure 1: an unobserved confounder. S1 was already the most liquid small cap.
y0_conf = np.array([14.0, 14.0, 14.0, 14.0, 26.0, 32.0, 32.0, 32.0])
y_conf = observed(d, y0_conf, y0_conf + tau)
adj_conf = adjusted(d, y_conf)
print("Confounded naive difference (bps):", round(avg(y_conf, d) - avg(y_conf, 1 - d), 2))
print("Confounded small-cap contrast (bps):", round(adj_conf[1], 2))
print("Confounded adjusted ATE (bps):", round(adj_conf[2], 2))

# Failure 2: a collider. Random invitations, then keep index survivors (spread <= 30).
d_rand = np.array([1, 1, 0, 0, 1, 1, 0, 0])
y_rand = observed(d_rand, y0, y1)
print("Randomized joiners' mean (bps):", round(avg(y_rand, d_rand), 2))
print("Randomized non-joiners' mean (bps):", round(avg(y_rand, 1 - d_rand), 2))
print("Randomized naive difference (bps):", round(avg(y_rand, d_rand) - avg(y_rand, 1 - d_rand), 2))
keep = np.where(y_rand <= 30, 1, 0)
print("Surviving non-joiners' mean (bps):", round(avg(y_rand, (1 - d_rand) * keep), 2))
print("Survivors' difference, randomized (bps):", round(avg(y_rand, d_rand * keep) - avg(y_rand, (1 - d_rand) * keep), 2))
keep_self = np.where(y <= 30, 1, 0)
print("Survivors' difference, self-selected (bps):", round(avg(y, d * keep_self) - avg(y, (1 - d) * keep_self), 2))""",
        "expected": None,
        "task": 'A second fictional universe has ten stocks. Five large caps would have a 12 bps spread without the programme and five small caps 30 bps; the programme narrows them by 2 bps and 5 bps. Four large caps and one small cap join. Compute the ATE, the ATT, the naive difference and the selection bias, and confirm that the ATT plus the bias equals the naive difference. Then compute the size-adjusted ATE and ATT. Finally, suppose the small cap that joined would have had 24 bps without the programme rather than 30: what does the size-adjusted ATE report now, why can no test on these data (size, sign-up and post-programme spreads) detect the change, and which additional variable would?',
        "solution": "Treated spreads are 10 bps (large) and 25 bps (small). ATE = (5 × (−2) + 5 × (−5))/10 = −3.5 bps. ATT = (4 × (−2) + (−5))/5 = −2.6 bps. Joiners average (4 × 10 + 25)/5 = 13.0 bps and non-joiners (12 + 4 × 30)/5 = 26.4 bps, so the naive difference is −13.4 bps. Without the programme the joiners would have averaged (4 × 12 + 30)/5 = 15.6 bps, so the selection bias is 15.6 − 26.4 = −10.8 bps, and −2.6 + (−10.8) = −13.4. Size-adjusted: the large-cap contrast is 10 − 12 = −2 and the small-cap contrast 25 − 30 = −5; with population shares 0.5 and 0.5 the adjusted ATE is −3.5, and with the joiners' shares 0.8 and 0.2 the adjusted ATT is 0.8 × (−2) + 0.2 × (−5) = −2.6, both correct. If the joining small cap's untreated spread was 24 bps, its treated spread is 19 bps, the small-cap contrast becomes 19 − 30 = −11, and the adjusted ATE becomes (−2 − 11)/2 = −6.5 bps against a true −3.5. These data contain only one post-programme outcome per stock, so a joiner whose untreated spread was unusually low looks exactly like a joiner with a large effect; the difference lives in the missing potential outcome, which no test on these data can see. A pre-programme spread for each stock would expose it, showing the joining small cap at 24 bps against 30 for the others. Interpretation: the naive −13.4 is about five times the ATT of −2.6 because large caps both joined more and had tight spreads anyway, and the exchange's question of what happens if every stock joins is the ATE, not the ATT.",
        "questions": [
            ('Stocks that joined a programme have a mean spread of 12 bps and stocks that did not have 20 bps. Had the joiners stayed out, their mean spread would have been 15 bps. What are the ATT and the selection bias?', 'ATT −3 bps and selection bias −5 bps', 'ATT −8 bps and selection bias 0 bps', 'ATT −5 bps and selection bias −3 bps', "The ATT is E[Y(1) | D = 1] − E[Y(0) | D = 1] = 12 − 15 = −3 bps, and the selection bias is E[Y(0) | D = 1] − E[Y(0) | D = 0] = 15 − 20 = −5 bps; together they reproduce the naive −8. Reading the naive −8 as the ATT assumes zero bias, which the counterfactual 15 rules out, and swapping the two terms confuses the joiners' own gain with their head start."),
            ('Firm size X affects both programme sign-up D and spreads Y. Sign-up also raises quoted depth M, which in turn narrows spreads. Which adjustment set identifies the total effect of D on Y?', '{X}: it blocks the back-door path and leaves the path through M open', '{X, M}: adding depth removes the remaining confounding that runs via M', '{M}: depth is the channel, so holding it fixed isolates the effect', 'The back-door criterion needs a set with no descendant of D that blocks every path beginning with an arrow into D. X blocks D ← X → Y. M is a descendant of D, so adjusting for it strips out the part of the effect that runs through depth and leaves only a direct effect. It removes no confounding, because D → M → Y is a causal path, not a back-door path.'),
            ('A broker assigned research coverage at random across 200 stocks. An analyst compares spreads of covered and uncovered stocks using only the 150 still listed five years later. Coverage and high unobserved firm quality both make survival more likely, and quality also narrows spreads. What does the restriction do?', 'It makes coverage and quality dependent among survivors, biasing the contrast', 'It costs 50 stocks of precision but leaves the randomized contrast unbiased', 'It holds quality roughly fixed, so it removes the bias the full sample contained', 'Survival is a collider on the path coverage → survival ← quality → spread. Randomization made coverage independent of quality in the full sample, so the full-sample contrast is unbiased. Conditioning on survival opens the path: uncovered survivors needed higher quality to survive, so they have narrower spreads for reasons unrelated to coverage. The restriction is not merely a loss of precision, and it holds nothing fixed.'),
            ('Two equal-sized strata satisfy unconfoundedness. In stratum A the effect is −2 bps and 80% of stocks are treated; in stratum B the effect is −6 bps and 20% are treated. What are the ATE and the ATT?', 'ATE −4.0 bps; ATT −2.8 bps', 'ATE −2.8 bps; ATT −4.0 bps', 'ATE −4.0 bps; ATT −5.2 bps', "ATE = 0.5 × (−2) + 0.5 × (−6) = −4.0. Stratum A holds 0.5 × 0.8 = 0.40 of all stocks as treated and B holds 0.5 × 0.2 = 0.10, so P(A | D = 1) = 0.8 and ATT = 0.8 × (−2) + 0.2 × (−6) = −2.8. The value −5.2 weights by the untreated shares 0.2 and 0.8, which gives the ATU, and the option 'ATE −2.8 bps; ATT −4.0 bps' swaps the two."),
        ],
        "references": [
            ('Rubin 1974 · Estimating causal effects of treatments in randomized and nonrandomized studies', 'https://doi.org/10.1037/h0037350'),
            ('Holland 1986 · Statistics and causal inference', 'https://doi.org/10.1080/01621459.1986.10478354'),
            ('Pearl 1995 · Causal diagrams for empirical research', 'https://doi.org/10.1093/biomet/82.4.669'),
            ('Imbens 2020 · Potential outcome and directed acyclic graph approaches to causality: relevance for empirical practice in economics', 'https://doi.org/10.1257/jel.20191597'),
        ],
        "terms": [
            ('Potential outcomes', 'The outcomes a unit would have under each treatment state, of which only one is ever observed. A causal effect compares them, so it is defined before any data are collected.'),
            ('Selection bias', 'The difference in untreated outcomes between the units that took a treatment and the units that did not. It is what separates a naive comparison of means from the effect on the treated.'),
            ('Back-door criterion', "Pearl's graphical rule for an adjustment set: the set contains no descendant of the treatment and blocks every path that enters the treatment. Adjusting for such a set identifies the causal effect."),
        ],
    },
    {
        "id": '38.2',
        "part": 1,
        "title": 'Instrumental variables at depth: LATE, weak instruments and Anderson–Rubin sets',
        "objective": 'Interpret a Wald ratio as a local average treatment effect for compliers, judge first-stage strength, and build an Anderson–Rubin confidence set that stays valid when the instrument is weak.',
        "principle": r"""Lesson 3.24 introduced the instrumental-variables ratio, the relevance and exclusion conditions, and the warning that a weak first stage ruins inference. This lesson asks three harder questions. What does the ratio estimate when the effect differs across units? Why does its sampling distribution break down when the first stage is weak, and what should replace the t-test? And what happens when a study piles up many instruments?

**Potential treatments.** Let $Z_i\in\{0,1\}$ be a randomized invitation to the programme and $D_i(z)$ the participation a stock would choose under invitation status $z$. Every stock is one of four types: always-takers ($D_i(1)=D_i(0)=1$), never-takers ($D_i(1)=D_i(0)=0$), compliers ($D_i(1)=1$, $D_i(0)=0$) and defiers ($D_i(1)=0$, $D_i(0)=1$). The type is never observed: an invited stock that joins may be a complier or an always-taker. The LATE framework of Imbens and Angrist (1994) rests on four assumptions:
- **Independence:** $Z$ is independent of the potential outcomes and potential treatments, which randomization delivers.
- **Exclusion:** the invitation affects spreads only through participation, $Y_i(d,1)=Y_i(d,0)$.
- **Relevance:** $E[D(1)-D(0)]\neq 0$.
- **Monotonicity:** $D_i(1)\ge D_i(0)$ for every $i$, so there are no defiers.

**The LATE theorem.** Under independence and exclusion, the reduced form is
$$E[Y\mid Z=1]-E[Y\mid Z=0]=E\big[(D(1)-D(0))\,(Y(1)-Y(0))\big]=\pi_C\,\tau_C-\pi_{DF}\,\tau_{DF},$$
because $D(1)-D(0)$ is zero for always-takers and never-takers, $+1$ for compliers and $-1$ for defiers; $\pi$ is a type's population share and $\tau$ its average effect. The first stage is $E[D\mid Z=1]-E[D\mid Z=0]=\pi_C-\pi_{DF}$. Monotonicity sets $\pi_{DF}=0$, and the Wald ratio becomes
$$\beta_{\text{Wald}}=\frac{E[Y\mid Z=1]-E[Y\mid Z=0]}{E[D\mid Z=1]-E[D\mid Z=0]}=E[Y(1)-Y(0)\mid\text{complier}],$$
the local average treatment effect (LATE). It is local in a precise sense: it describes the stocks whose participation the invitation changed, and a different instrument moves a different set of compliers and identifies a different LATE. The type shares are identified even though the types are not: $\pi_A=P(D=1\mid Z=0)$, $\pi_N=P(D=0\mid Z=1)$, and $\pi_C$ equals the first stage. Without monotonicity the ratio mixes compliers and defiers with a negative weight on defiers, and it can be zero when every unit's effect is negative.

**Weak instruments.** The Wald estimator divides one noisy estimate by another. When the first-stage estimate has a real chance of landing near zero, the ratio inherits heavy tails; in the just-identified case it has no finite mean. The delta method linearizes the ratio,
$$\operatorname{Var}(\hat\beta)\approx\frac{V_\rho-2\beta\,C_{\rho\pi}+\beta^2V_\pi}{\pi^2},$$
with $\rho$ the reduced form, $\pi$ the first stage, $V$ their sampling variances and $C_{\rho\pi}$ their covariance. The linearization is accurate only when $\pi$ sits many standard errors from zero, which is why the first-stage $F=(\hat\pi/\text{se}(\hat\pi))^2$ is screened. Andrews, Stock and Sun (2019) survey the theory and practice and recommend, for a single instrument, the Anderson–Rubin test in place of the screen-then-t-test routine.

**The Anderson–Rubin set.** Anderson and Rubin (1949) test $H_0:\beta=\beta_0$ by asking whether $Z$ predicts $Y-\beta_0D$. Under $H_0$ and exclusion that reduced-form coefficient, $\rho-\beta_0\pi$, is zero however weak the instrument, so
$$AR(\beta_0)=\frac{(\hat\rho-\beta_0\hat\pi)^2}{V_\rho-2\beta_0C_{\rho\pi}+\beta_0^2V_\pi}\;\xrightarrow{d}\;\chi^2_1 .$$
The 95% confidence set collects every $\beta_0$ with $AR(\beta_0)\le c=3.841459$. Clearing the denominator gives a quadratic inequality $a\beta_0^2+b\beta_0+c_0\le 0$ with
$$a=\hat\pi^2-c\,V_\pi,\qquad b=-2\,(\hat\rho\hat\pi-c\,C_{\rho\pi}),\qquad c_0=\hat\rho^2-c\,V_\rho .$$
The signs fix the shape. At the 95% level, with $F$ computed from the same variance estimates as the AR statistic, the set is a bounded interval exactly when $a>0$, that is when $F>3.84$. When $F<3.84$ the set is unbounded: the whole real line if the discriminant is negative, two rays otherwise. If the reduced form is also significant on its own ($c_0>0$), zero lies outside the set, so the data show that the effect is not zero without bounding its size. An unbounded set is not a failure of the method. It is the honest statement that the data cannot rule out arbitrarily large effects.

**Many instruments.** Splitting one invitation into many instruments, for instance by interacting it with 30 sector dummies, raises the first-stage fit mechanically. The fitted participation then absorbs sampling noise that is correlated with the structural error, and 2SLS drifts toward OLS by an amount that grows with the number of instruments. Bekker (1994) derived approximations in which the number of instruments grows in proportion to the sample size; under them 2SLS is inconsistent, limited-information maximum likelihood (LIML) remains consistent, and its standard errors need a correction.""",
        "case": r"""**Evidence.** Synthetic experiment: invitation counts and take-up are planted; the reduced-form standard error (0.30 bps) and its covariance with the first stage (−0.0052) are stated inputs, not estimates from stock-level data.

To learn what the programme does when sign-up is not voluntary, the Nusa Exchange randomizes invitations across 200 stocks. Of the 100 invited stocks, 50 join; of the 100 uninvited stocks, 10 join anyway by applying directly. Cedar Capital's desk measures the invited group's mean quoted spread at 1.2 bps below the uninvited group's.

**Step 1: compliance types.** Under monotonicity, the uninvited joiners can only be always-takers, a share of 0.1, and the invited non-joiners can only be never-takers, a share of 0.5. The first stage, 0.5 − 0.1 = 0.4, is the complier share.

**Step 2: the LATE.** The Wald ratio is −1.2/0.4 = −3.0 bps. For the 40% of stocks that join exactly when invited, the programme narrows spreads by 3 bps. The ratio says nothing about the always-takers, who would have joined anyway, or about the never-takers.

**Step 3: first-stage strength.** The first stage's standard error is √(0.5 × 0.5/100 + 0.1 × 0.9/100) = 0.0583, so $F$ = (0.4/0.0583)² = 47.06. Rounding the standard error to 0.058 before squaring would give 47.6, an error of one percent that matters near a threshold; carry full precision.

**Step 4: the delta method.** With $V_\rho=0.09$, $V_\pi=0.0034$ and $C_{\rho\pi}=-0.0052$, the variance is (0.09 − 2 × (−3) × (−0.0052) + 9 × 0.0034)/0.16, so the standard error is 0.7475 bps. The Wald interval −3.0 ± 1.959964 × 0.7475 runs from −4.465 to −1.535 bps.

**Step 5: the Anderson–Rubin set.** The quadratic's coefficients are $a$ = 0.1469, $b$ = 0.92 and $c_0$ = 1.0943, with discriminant 0.2033. Because $a>0$ (the F of 47.06 exceeds 3.84), the set is the bounded interval between the two roots, from −4.665 to −1.596 bps. It nearly agrees with the Wald interval at the end near zero but reaches 0.2 bps further from zero: a first stage drawn a little below 0.4 is compatible with a larger effect, and the AR set keeps an asymmetry that the symmetric interval throws away. With an F near 47 the two procedures broadly agree, as they should. The rest of the lesson is about what happens when they do not.""",
        "workflow": r"""**Tools.** linearmodels estimates 2SLS with robust standard errors and reports the first-stage diagnostics. The AR set is easiest to obtain by inverting the robust AR test on a grid with statsmodels (linearmodels 7.1, statsmodels 0.15; `df` holds one row per stock with spread `y`, participation `d` and invitation `z`):

```python
import numpy as np
import statsmodels.api as sm
from linearmodels.iv import IV2SLS

res = IV2SLS.from_formula("y ~ 1 + [d ~ z]", data=df).fit(cov_type="robust")
print(res.params["d"], res.std_errors["d"])
print(res.first_stage.diagnostics)            # partial R-squared, partial F and its p-value

def ar_stat(beta0):
    fit = sm.OLS(df["y"] - beta0 * df["d"], sm.add_constant(df["z"])).fit(cov_type="HC1")
    return float(fit.tvalues["z"] ** 2)

grid = np.linspace(-15.0, 10.0, 2501)
accepted = grid[np.array([ar_stat(b) for b in grid]) <= 3.841459]
print(accepted.min(), accepted.max(), len(accepted) == len(grid))
```

Inspect the accepted points rather than only their extremes. If the set touches either end of the grid, widen the grid: a two-ray or whole-line set is truncated by any finite grid, and the last line flags the case in which every point is accepted. With several instruments, estimate LIML with `IVLIML` from the same module as well, and report the first-stage F of every specification you ran, not only the one you kept. Under `cov_type="robust"` the diagnostics' `f.stat` is a Wald statistic that equals an F only with one instrument; with $q$ instruments divide it by $q$, and Andrews, Stock and Sun recommend the effective F of Montiel Olea and Pflueger for judging strength.

**Diagnostics.**
- Report the reduced form and the first stage separately, with standard errors, before the ratio. The reduced form is the intention-to-treat effect of the invitation and needs no exclusion restriction to interpret.
- Describe the compliers. Their share is the first stage, and the mean of any pre-programme covariate $X$ among them is the invitation's effect on $X\cdot D$ divided by its effect on $D$. A LATE for a small or unusual group should not be presented as a programme-wide effect.
- Argue monotonicity from the institution. If some issuers would refuse the programme because being invited signals that the exchange considers them illiquid, defiers exist.
- Argue exclusion from the institution too. If invitations are public and the market reads them as news, the invitation can move spreads by itself.

**When the model fails.** Keep the standard errors and the covariance but take a weaker invitation, with a first stage of 0.06 and a reduced form of −0.18 bps. The Wald estimate is still −3.0 bps; nothing in the point estimate signals that anything changed. The first-stage F is 1.06. The delta-method standard error is 4.983 bps, so the nominal interval runs from −12.767 to 6.767 bps, and even that understates the uncertainty, because the linearization assumes a first stage far from zero. The AR quadratic now has $a$ = −0.0095 and a discriminant of −0.0115, so the inequality holds for every $\beta_0$: the 95% AR set is the whole real line. The data are consistent with any effect of either sign and any size, and the honest report says exactly that. Weakness also magnifies any failure of exclusion. If the invitation by itself narrows spreads by 0.1 bp, the ratio is biased by −0.1/0.4 = −0.25 bps with the strong first stage but by −0.1/0.06 = −1.67 bps with the weak one, more than half the reported effect.

**What to report.** The first stage, the reduced form and their covariance; the first-stage F; the LATE with its AR set rather than only a Wald interval; the complier share and a description of the compliers; and the arguments for exclusion and monotonicity, stated as assumptions that the data cannot confirm.""",
        "formula": '\\beta_{\\text{Wald}}=\\frac{E[Y\\mid Z=1]-E[Y\\mid Z=0]}{E[D\\mid Z=1]-E[D\\mid Z=0]}=E[Y(1)-Y(0)\\mid\\text{complier}],\\qquad AR(\\beta_0)=\\frac{(\\hat\\rho-\\beta_0\\hat\\pi)^2}{V_\\rho-2\\beta_0C_{\\rho\\pi}+\\beta_0^2V_\\pi}\\le\\chi^2_{1,0.95}',
        "language": 'python',
        "code": r"""from math import sqrt

# Randomized invitations to the fictional Nusa programme: 100 invited, 100 not (synthetic).
take_invited = 50 / 100
take_uninvited = 10 / 100
rf = -1.2           # invited minus uninvited mean spread, bps (planted)
v_rf = 0.30 ** 2    # reduced-form variance: standard error 0.30 bps, a stated input
cov = -0.0052       # covariance of the reduced-form and first-stage estimates, a stated input
crit = 3.841459     # 95% critical value of the chi-square distribution with 1 df
z975 = sqrt(crit)

print("Always-taker share:", round(take_uninvited, 2))
print("Never-taker share:", round(1 - take_invited, 2))
fs = take_invited - take_uninvited
print("Complier share (first stage):", round(fs, 2))
v_fs = take_invited * (1 - take_invited) / 100 + take_uninvited * (1 - take_uninvited) / 100
print("First-stage SE:", round(sqrt(v_fs), 4))

def wald(pi, rho):
    beta = rho / pi
    se = sqrt((v_rf - 2 * beta * cov + beta * beta * v_fs) / (pi * pi))
    return [beta, pi * pi / v_fs, se, beta - z975 * se, beta + z975 * se]

def ar(pi, rho):
    a = pi * pi - crit * v_fs
    b = -2 * (rho * pi - crit * cov)
    c0 = rho * rho - crit * v_rf
    disc = b * b - 4 * a * c0
    lo = 0.0
    hi = 0.0
    if disc > 0:
        r1 = (-b - sqrt(disc)) / (2 * a)
        r2 = (-b + sqrt(disc)) / (2 * a)
        lo = min(r1, r2)
        hi = max(r1, r2)
    return [a, b, c0, disc, lo, hi]

def shape(a, disc):
    if a > 0:
        return "bounded interval"
    if disc < 0:
        return "whole real line"
    return "two rays"

s = wald(fs, rf)
print("Wald estimate, LATE (bps):", round(s[0], 2))
print("First-stage F:", round(s[1], 2))
print("Delta-method SE (bps):", round(s[2], 4))
print("Wald interval lower (bps):", round(s[3], 3))
print("Wald interval upper (bps):", round(s[4], 3))
q = ar(fs, rf)
print("AR coefficient a:", round(q[0], 4))
print("AR coefficient b:", round(q[1], 4))
print("AR coefficient c0:", round(q[2], 4))
print("AR discriminant:", round(q[3], 4))
print("AR set shape:", shape(q[0], q[3]))
print("AR set lower (bps):", round(q[4], 3))
print("AR set upper (bps):", round(q[5], 3))

# Failure: a weak invitation with the same standard errors and covariance.
w = wald(0.06, -0.18)
print("Weak case Wald estimate (bps):", round(w[0], 2))
print("Weak case first-stage F:", round(w[1], 2))
print("Weak case delta-method SE (bps):", round(w[2], 3))
print("Weak case Wald interval lower (bps):", round(w[3], 3))
print("Weak case Wald interval upper (bps):", round(w[4], 3))
qw = ar(0.06, -0.18)
print("Weak case AR coefficient a:", round(qw[0], 4))
print("Weak case AR discriminant:", round(qw[3], 4))
print("Weak case AR set shape:", shape(qw[0], qw[3]))

# An exclusion violation of 0.1 bp is divided by the first stage.
print("Exclusion bias, strong first stage (bps):", round(-0.1 / fs, 2))
print("Exclusion bias, weak first stage (bps):", round(-0.1 / 0.06, 2))""",
        "expected": None,
        "task": 'A second fictional exchange invites 100 of 200 stocks at random; 30 invited and 20 uninvited stocks join. The reduced form is −1.2 bps with a standard error of 0.30 bps, and its covariance with the first stage is −0.0052. Compute the three compliance shares, the first stage, its standard error and F, the Wald estimate with its delta-method 95% interval, and the Anderson–Rubin quadratic and 95% set. Explain why the AR set excludes zero yet does not determine the sign of the effect, and why the delta-method interval misleads in the opposite direction.',
        "solution": "Always-takers 0.20 (uninvited joiners), never-takers 0.70 (invited non-joiners), compliers 0.10, which is the first stage 0.30 − 0.20. V_π = 0.3 × 0.7/100 + 0.2 × 0.8/100 = 0.0037, so the first stage's standard error is 0.0608 and F = 0.01/0.0037 = 2.70. The Wald estimate is −1.2/0.1 = −12.0 bps. The delta-method variance is (0.09 − 2 × (−12) × (−0.0052) + 144 × 0.0037)/0.01 = 49.8, so the standard error is 7.057 bps and the nominal interval is [−25.83, 1.83], which contains zero. AR coefficients: a = 0.01 − 3.841459 × 0.0037 = −0.00421, b = −2 × (−0.12 + 3.841459 × 0.0052) = 0.20005 and c0 = 1.44 − 3.841459 × 0.09 = 1.09427, with discriminant 0.05846 > 0. With a < 0 the inequality holds outside the roots, so the AR set is two rays: β ≤ −4.953 or β ≥ 52.432. Zero is excluded because c0 > 0: the reduced form alone has t = −1.2/0.30 = −4.0, so the invitation clearly moved spreads. But F = 2.70 < 3.84, so a true first stage near zero, or even slightly negative, cannot be ruled out, and dividing a clearly non-zero reduced form by such a first stage produces effects of any large size, including large positive ones. The delta-method interval errs the other way: it is bounded and contains zero, suggesting a moderate effect that might be nil, when the data in fact rule out zero and every value between −4.953 and 52.432, leaving only effects at least that large in either direction.",
        "questions": [
            ('In a randomized-invitation study, 70% of invited stocks and 15% of uninvited stocks join the programme. Under monotonicity, what are the complier, always-taker and never-taker shares?', 'Compliers 0.55, always-takers 0.15, never-takers 0.30', 'Compliers 0.70, always-takers 0.15, never-takers 0.15', 'Compliers 0.55, always-takers 0.30, never-takers 0.15', 'Uninvited joiners can only be always-takers, so their share is 0.15; invited non-joiners can only be never-takers, so their share is 1 − 0.70 = 0.30; the rest, 1 − 0.15 − 0.30 = 0.55, are compliers, which equals the first stage 0.70 − 0.15. Reading 0.70 as the complier share counts the always-takers among the invited joiners, and the option with always-takers 0.30 and never-takers 0.15 swaps the two shares.'),
            ('A single-instrument study reports a first-stage F of 2.5, and its reduced-form coefficient is significant at the 5% level. What shape does the 95% Anderson–Rubin confidence set take?', 'Two unbounded rays, with zero lying outside both of them', 'A bounded interval that excludes zero but is extremely wide', 'The whole real line, because the instrument is far too weak', "The quadratic's leading coefficient, the squared first stage minus 3.84 times its variance, is negative whenever F < 3.84, so the set is unbounded. A significant reduced form makes the constant term positive, so the AR statistic at zero exceeds the critical value and zero is excluded. An unbounded set that excludes a point must have a positive discriminant, hence two rays. A bounded interval needs F > 3.84, and the whole line would contain zero."),
            ('A broker randomly offers clients a fee discount to encourage algorithmic execution. Compliers (30% of clients) cut costs by 2 bps when they use algorithms; defiers (10%) stop using algorithms when offered the discount, and algorithms would cut their costs by 6 bps. What does the Wald ratio return?', '0.0 bps', '−2.0 bps', '−3.0 bps', 'The reduced form is 0.30 × (−2) − 0.10 × (−6) = −0.6 + 0.6 = 0, because defiers enter with a negative sign, and the first stage is 0.30 − 0.10 = 0.20, so the ratio is 0 although algorithms lower costs for every type. −2.0 bps would hold only without defiers, and −3.0 bps is the share-weighted average (0.3 × (−2) + 0.1 × (−6))/0.4, which the ratio does not estimate.'),
            ("An instrument's first stage is 0.05. The instrument also has a direct effect of +0.2 bps on spreads, which violates exclusion. By how much is the Wald ratio biased?", '+4.0 bps', '+0.2 bps', '+0.01 bps', 'The reduced form picks up the direct effect, so the ratio becomes (0.05 τ + 0.2)/0.05 = τ + 0.2/0.05 = τ + 4.0 bps. The direct effect is divided by the first stage, not passed through unchanged (+0.2) or multiplied by it (+0.01), which is why a weak first stage turns a tiny exclusion violation into a large bias.'),
        ],
        "references": [
            ('Imbens and Angrist 1994 · Identification and estimation of local average treatment effects', 'https://doi.org/10.2307/2951620'),
            ('Anderson and Rubin 1949 · Estimation of the parameters of a single equation in a complete system of stochastic equations', 'https://doi.org/10.1214/aoms/1177730090'),
            ('Bekker 1994 · Alternative approximations to the distributions of instrumental variable estimators', 'https://doi.org/10.2307/2951662'),
            ('Andrews, Stock and Sun 2019 · Weak instruments in instrumental variables regression: theory and practice', 'https://doi.org/10.1146/annurev-economics-080218-025643'),
        ],
        "terms": [
            ('Complier', 'A unit whose treatment status the instrument changes: it takes the treatment when encouraged and not otherwise. The LATE is the average effect for this group.'),
            ('Monotonicity', "The assumption that the instrument moves every unit's treatment in the same direction, so that there are no defiers. Without it the Wald ratio mixes effects with weights of opposite sign."),
            ('Anderson–Rubin set', 'The set of effect values that a test of whether the instrument predicts the outcome, net of the hypothesized effect, does not reject. It stays valid however weak the instrument, and with one instrument its 95% version is unbounded when the first-stage F, computed from the same variance estimates, is below 3.84.'),
        ],
    },
    {
        "id": '38.3',
        "part": 1,
        "title": 'Difference-in-differences with staggered adoption and heterogeneous effects',
        "objective": 'Decompose a two-way fixed-effects estimate into cell weights and 2×2 comparisons, show how it fails when adoption is staggered and effects change over time, and estimate group-time effects against not-yet-treated controls instead.',
        "principle": r"""Lesson 3.25 estimated a 2×2 difference-in-differences and warned that two-way fixed effects (TWFE) can mislead when units adopt a treatment at different dates; its research extension showed a three-cell panel in which TWFE returned −0.5 while every effect was positive. This lesson derives where that failure comes from, measures it, and replaces the regression with estimands that compare only like with like.

**Setup.** Units $i$ adopt an absorbing treatment at date $G_i$, with $G_i=\infty$ for units never treated, so $D_{it}=\mathbf{1}[t\ge G_i]$. Two identifying assumptions carry over from the 2×2 case. **Parallel trends:** without treatment, every cohort's mean outcome would have moved in parallel, so that $E[Y_{it}(0)]=\alpha_i+\lambda_t$. **No anticipation:** outcomes do not respond before $G_i$. Then $Y_{it}=\alpha_i+\lambda_t+\tau_{it}D_{it}+\varepsilon_{it}$, where the effect $\tau_{it}$ may differ by cohort and by time since adoption. That heterogeneity is the whole problem.

**What TWFE estimates.** The regression $Y_{it}=\alpha_i+\lambda_t+\beta D_{it}+u_{it}$ gives, by the Frisch–Waugh–Lovell theorem (Lesson 3.1), $\hat\beta=\sum_{it}\tilde D_{it}Y_{it}/\sum_{it}\tilde D_{it}^2$, where $\tilde D$ is the treatment net of unit and period effects; in a balanced panel $\tilde D_{it}=D_{it}-\bar D_i-\bar D_t+\bar D$. Because $\tilde D$ sums to zero within every unit and every period, the fixed effects drop out, and since $\sum\tilde D^2=\sum\tilde D D$, in expectation
$$\hat\beta=\sum_{(i,t):\,D_{it}=1}w_{it}\,\tau_{it},\qquad w_{it}=\frac{\tilde D_{it}}{\sum_{(j,s):\,D_{js}=1}\tilde D_{js}},\qquad \sum_{(i,t):\,D_{it}=1} w_{it}=1 .$$
The weights sum to one but need not be positive. $\tilde D_{it}$ is small for a unit treated in most periods (large $\bar D_i$) in a period when most units are treated (large $\bar D_t$), so early adopters' late periods receive the smallest weights, often negative ones. If effects grow with time since adoption, the largest effects sit in exactly those cells, and $\hat\beta$ can be close to zero or have the wrong sign. With a constant effect, $\tau_{it}=\tau$, the same algebra returns $\tau$ exactly: the failure needs heterogeneous effects, not merely staggered timing.

**The same estimate as 2×2 comparisons.** Goodman-Bacon (2021) shows that $\hat\beta$ is a weighted average of every 2×2 DiD that can be formed between timing groups: early against late adopters before the late ones start, late against early adopters after the early ones have started, and each against never-treated units. Each weight is proportional to the squared share of the panel the comparison uses times the variance of treatment inside it, so the weights are non-negative and favour large comparisons with treatment switching on near the middle of their window. The trouble is the second kind of comparison. When late adopters are compared with already-treated early adopters, the early adopters' change in outcome includes the change in their own treatment effect, and that change is subtracted as if it were a common trend. Positive weights on biased comparisons and negative weights on cell effects are two views of the same arithmetic.

**Clean comparisons.** Callaway and Sant'Anna (2021) target the group-time effect $ATT(g,t)=E[Y_t(g)-Y_t(0)\mid G=g]$, the average effect in period $t$ for the cohort first treated at $g$. Under parallel trends and no anticipation it is identified, for $t\ge g$, by a 2×2 contrast from the cohort's last pre-treatment period against units not yet treated at $t$:
$$ATT(g,t)=E[Y_t-Y_{g-1}\mid G=g]-E[Y_t-Y_{g-1}\mid G>t];$$
never-treated units can serve as the control instead. For a pre-period, $t<g$, the same contrast is a placebo, and its controls must be untreated at both $t$ and $g-1$ and must exclude cohort $g$ itself. Each such contrast uses a valid control under the two assumptions, and every summary is an explicit average, by event time, by cohort or overall, with weights you choose and report. The price is honesty about identification: when no unit is untreated at $t$, $ATT(g,t)$ is not identified, and no regression can manufacture it. Sun and Abraham (2021) show that the leads and lags of a TWFE event-study regression are contaminated in the same way, each coefficient picking up effects from other relative periods when effects differ across cohorts, and propose an interaction-weighted estimator: cohort-by-relative-period effects against a clean control cohort, averaged with cohort shares. Baker, Larcker and Wang (2022) argue that staggered designs are common in finance and accounting research and that these biases can be large enough to change published conclusions.""",
        "case": r"""**Evidence.** Synthetic experiment: a noise-free panel with planted effects that grow with time in the programme; no historical data are used.

The Nusa Exchange phases the programme in. An early cohort of stocks joins in quarter 2 and a late cohort in quarter 4, and Cedar Capital's desk follows both for six quarters; no stock stays outside the programme. Without it, the early cohort's spread would stay at 20 bps and the late cohort's at 24 bps. Dealers learn as they go, so the programme narrows a cohort's spread by 2 bps in its first quarter, 4 bps in its second, and so on. The early cohort's spreads are 20, 18, 16, 14, 12 and 10 bps; the late cohort's are 24, 24, 24, 22, 20 and 18 bps.

**Step 1: the truth.** The eight treated cells have effects of −2, −4, −6, −8 and −10 bps for the early cohort and −2, −4 and −6 bps for the late cohort. Their average is −42/8 = −5.25 bps.

**Step 2: TWFE.** The early cohort is treated in five of six quarters and the late cohort in three; the share of treated cohorts by quarter is 0, 0.5, 0.5, 1, 1 and 1, with grand mean 2/3. The residual treatment $\tilde D$ is −0.1667, 0.3333, 0.3333, −0.1667, −0.1667 and −0.1667 for the early cohort and the mirror image for the late cohort. Its sum of squares is 0.6667, and its products with the outcomes sum to zero, so the TWFE estimate is 0.0 bps.

**Step 3: the cell weights.** Dividing $\tilde D$ by its sum over treated cells, 0.6667, gives weights of 0.5 on the early cohort's quarters 2 and 3, −0.25 on its quarters 4, 5 and 6, and 0.25 on each of the late cohort's three treated quarters; they sum to one. The weighted effects are 0.5 × (−2 − 4) − 0.25 × (−6 − 8 − 10) + 0.25 × (−2 − 4 − 6) = −3 + 6 − 3 = 0. The three largest effects, −6, −8 and −10 bps, enter with negative weight.

**Step 4: the 2×2 decomposition.** Over quarters 1 to 3, the early cohort against the not-yet-treated late cohort gives (17 − 20) − (24 − 24) = −3 bps. Over quarters 2 to 6, the late cohort against the already-treated early cohort gives (20 − 24) − (12 − 17) = +1 bp: the early cohort's spreads fell a further 5 bps because its effect kept growing, and the comparison reads that as a trend. The first window covers half the panel with treatment variance 0.25 × (2/3) × (1/3); the second covers five-sixths with variance 0.25 × (3/5) × (2/5). Normalized, the weights are 0.25 and 0.75, and 0.25 × (−3) + 0.75 × 1 is again 0.

**Step 5: group-time effects.** Against the late cohort while it is not yet treated, with quarter 1 as the base, ATT(2,2) = (18 − 20) − (24 − 24) = −2 bps and ATT(2,3) = (16 − 20) − (24 − 24) = −4 bps, both exactly right. Nothing else is identified. From quarter 4 every stock is treated, so no comparison group remains, and the late cohort never has one. The estimator reports that gap instead of filling it with a number.""",
        "workflow": r"""**Tools.** linearmodels fits TWFE with clustered standard errors, and group-time effects take a few lines of pandas when cohorts are few (linearmodels 7.1, pandas 3.0). Here `panel` holds one row per stock and quarter, with columns `stock`, `quarter`, `cohort` (the first treated quarter, `np.inf` if never) and `y`:

```python
from linearmodels.panel import PanelOLS

panel["d"] = (panel["quarter"] >= panel["cohort"]).astype(float)
twfe = PanelOLS.from_formula("y ~ d + EntityEffects + TimeEffects",
                             data=panel.set_index(["stock", "quarter"])).fit(cov_type="clustered", cluster_entity=True)
print(twfe.params["d"])

def att_gt(df, g, t):
    # Callaway-Sant'Anna ATT(g, t) with not-yet-treated controls and base period g - 1.
    # Controls must be untreated at both t and g - 1 and must exclude cohort g itself.
    wide = df.pivot(index="stock", columns="quarter", values="y")
    cohort = df.groupby("stock")["cohort"].first()
    change = wide[t] - wide[g - 1]
    control = (cohort > max(t, g - 1)) & (cohort != g)
    return change[cohort == g].mean() - change[control].mean()   # NaN if no control is left
```

On the case data the regression returns zero (up to rounding), `att_gt(panel, 2, 2)` and `att_gt(panel, 2, 3)` return −2 and −4, and every later cell returns NaN because no control is left. The late cohort's pre-period cells return NaN too, since the early cohort is already treated at the base quarter 3; with a never-treated stock added, they return 0.0, the true pre-trend. For many cohorts, covariates and proper inference, use the authors' R package `did` (`att_gt` with `control_group = "notyettreated"`, then `aggte` to aggregate), and cluster standard errors by the unit that adopts.

**Diagnostics.**
- Decompose before you report. List the 2×2 comparisons with their weights; a large weight on late-versus-already-treated comparisons is a warning whenever effects may change over time.
- Compute the cell weights over treated cells and count the negative ones.
- Plot $ATT(g,t)$ by event time for each cohort, including pre-periods ($t<g$). These are placebo effects that test no anticipation and parallel trends cohort by cohort, provided the controls exclude the cohort itself and are untreated at its base period; a cohort used as its own control returns a placebo of zero by construction.
- State which cells are not identified and which control group each estimate uses; never-treated and not-yet-treated controls can differ when cohorts were chosen for different reasons.

**When the model fails.** In this panel the programme narrows spreads by 5.25 bps on average across treated cells, and TWFE reports exactly 0.0: a rule that works is presented as doing nothing, in a regression table that looks clean. The cause is visible in Step 4. Three-quarters of the weight sits on the comparison that uses the already-treated early cohort as a control, and that cohort's spreads fell by 5 bps as its effect deepened. Change only the dynamics, giving every treated cell a constant effect of −3 bps, and the same regression returns −3.0, because weights that sum to one return a constant exactly. Adding a never-treated stock with flat spreads, at any level because its unit effect absorbs the level, moves the estimate to −3.0 bps; that it matches the constant-effect run is a coincidence. The estimate is closer but still wrong: its comparisons with the two cohorts are clean, but the comparison against the already-treated cohort still carries weight. A clustered standard error does not rescue any of this; it measures sampling noise around a weighted average that is the wrong target.

**What to report.** The adoption calendar and cohort sizes; the TWFE estimate only together with its decomposition; group-time effects with the control group named and the aggregation weights stated; the cells that are not identified; and the pre-period estimates for each cohort.""",
        "formula": '\\hat\\beta_{TWFE}=\\sum_{D_{it}=1}w_{it}\\,\\tau_{it},\\quad w_{it}=\\frac{\\tilde D_{it}}{\\sum_{D_{js}=1}\\tilde D_{js}},\\qquad ATT(g,t)=E[Y_t(g)-Y_t(0)\\mid G=g]=E[Y_t-Y_{g-1}\\mid G=g]-E[Y_t-Y_{g-1}\\mid G>t]\\ \\ (t\\ge g)',
        "language": 'python',
        "code": r"""import numpy as np

# Two cohorts of fictional Nusa stocks over six quarters (synthetic, noise-free).
# The early cohort joins in quarter 2, the late cohort in quarter 4; no stock stays out.
q = np.array([1, 2, 3, 4, 5, 6])
d_e = np.where(q >= 2, 1.0, 0.0)
d_l = np.where(q >= 4, 1.0, 0.0)
tau_e = np.where(q >= 2, -2.0 * (q - 1), 0.0)   # -2, -4, ... bps by quarter in the programme
tau_l = np.where(q >= 4, -2.0 * (q - 3), 0.0)
y_e = 20.0 + tau_e
y_l = 24.0 + tau_l

def mean_of(xs):
    return sum(xs) / len(xs)

true_avg = (sum(tau_e) + sum(tau_l)) / (sum(d_e) + sum(d_l))
print("True average effect on treated cells (bps):", round(true_avg, 2))

def twfe2(ya, da, yb, db):
    dbar_t = (da + db) / 2
    dbar = (np.mean(da) + np.mean(db)) / 2
    ra = da - np.mean(da) - dbar_t + dbar
    rb = db - np.mean(db) - dbar_t + dbar
    return [(sum(ra * ya) + sum(rb * yb)) / (sum(ra * ra) + sum(rb * rb)), ra, rb, sum(ra * ra) + sum(rb * rb)]

fit = twfe2(y_e, d_e, y_l, d_l)
ra = fit[1]
rb = fit[2]
print("Residual treatment, early cohort, quarter 1:", round(ra[0], 4))
print("Residual treatment, early cohort, quarter 2:", round(ra[1], 4))
print("Residual treatment, early cohort, quarter 4:", round(ra[3], 4))
print("Residual treatment, late cohort, quarter 2:", round(rb[1], 4))
print("Sum of squared residual treatment:", round(fit[3], 4))
print("TWFE estimate (bps):", round(fit[0], 4) + 0.0)

# Cell weights over treated cells.
wsum = sum(ra * d_e) + sum(rb * d_l)
w_e = ra * d_e / wsum
w_l = rb * d_l / wsum
print("Weight, early cohort, quarters 2-3:", round(w_e[1], 4))
print("Weight, early cohort, quarters 4-6:", round(w_e[3], 4))
print("Weight, late cohort, quarters 4-6:", round(w_l[3], 4))
print("Sum of cell weights:", round(sum(w_e) + sum(w_l), 4))
print("Weighted sum of cell effects (bps):", round(sum(w_e * tau_e) + sum(w_l * tau_l), 4) + 0.0)

# Goodman-Bacon: the two 2x2 comparisons and their weights.
dd_a = (mean_of(y_e[1:3]) - y_e[0]) - (mean_of(y_l[1:3]) - y_l[0])
dd_b = (mean_of(y_l[3:6]) - mean_of(y_l[1:3])) - (mean_of(y_e[3:6]) - mean_of(y_e[1:3]))
print("2x2 early vs not-yet-treated late (bps):", round(dd_a, 2))
print("2x2 late vs already-treated early (bps):", round(dd_b, 2))
p_a = mean_of(d_e[0:3])          # early cohort treated in 2 of quarters 1-3
p_b = mean_of(d_l[1:6])          # late cohort treated in 3 of quarters 2-6
s_a = (3 / 6) ** 2 * 0.25 * p_a * (1 - p_a)
s_b = (5 / 6) ** 2 * 0.25 * p_b * (1 - p_b)
print("Weight on early vs not-yet-treated:", round(s_a / (s_a + s_b), 4))
print("Weight on late vs already-treated:", round(s_b / (s_a + s_b), 4))
print("Weighted 2x2 sum (bps):", round((s_a * dd_a + s_b * dd_b) / (s_a + s_b), 4) + 0.0)

# Callaway-Sant'Anna group-time effects for the early cohort, base quarter 1.
print("ATT(2,2) vs not-yet-treated (bps):", round((y_e[1] - y_e[0]) - (y_l[1] - y_l[0]), 2))
print("ATT(2,3) vs not-yet-treated (bps):", round((y_e[2] - y_e[0]) - (y_l[2] - y_l[0]), 2))

# Constant effects: TWFE is exact.
const = twfe2(20.0 - 3.0 * d_e, d_e, 24.0 - 3.0 * d_l, d_l)
print("TWFE with a constant effect of -3 bps (bps):", round(const[0], 4))

# A never-treated stock with a flat 22 bps spread joins the panel.
d_n = q * 0.0
y_n = 22.0 + d_n
dbar_t3 = (d_e + d_l + d_n) / 3
dbar3 = (np.mean(d_e) + np.mean(d_l) + np.mean(d_n)) / 3
r_e = d_e - np.mean(d_e) - dbar_t3 + dbar3
r_l = d_l - np.mean(d_l) - dbar_t3 + dbar3
r_n = d_n - np.mean(d_n) - dbar_t3 + dbar3
num3 = sum(r_e * y_e) + sum(r_l * y_l) + sum(r_n * y_n)
den3 = sum(r_e * r_e) + sum(r_l * r_l) + sum(r_n * r_n)
print("TWFE with a never-treated stock added (bps):", round(num3 / den3, 4))""",
        "expected": None,
        "task": "The exchange runs a second phase-in over six quarters: a first cohort joins in quarter 3 and a second in quarter 5, with no never-treated stock. Untreated spreads are flat at 30 and 35 bps, and the programme narrows a cohort's spread by 3 bps in its first quarter, 6 bps in its second, and so on. Compute the average effect on treated cells, the TWFE estimate, the cell weights, the two Goodman-Bacon 2×2 comparisons with their weights, and every group-time effect that is identified against not-yet-treated controls. Then add a never-treated stock with a flat 33 bps spread and recompute TWFE. Explain why the weight on the comparison against already-treated stocks differs from the lesson's panel, and why the never-treated stock moves the estimate without making it correct.",
        "solution": "Spreads are 30, 30, 27, 24, 21, 18 bps for the first cohort and 35, 35, 35, 35, 32, 29 bps for the second. The six treated cells have effects −3, −6, −9, −12 (first cohort) and −3, −6 (second), averaging −39/6 = −6.5 bps. The first cohort is treated in 4 of 6 quarters and the second in 2; the share treated by quarter is 0, 0, 0.5, 0.5, 1, 1 with grand mean 0.5. The residual treatment is −0.1667, −0.1667, 0.3333, 0.3333, −0.1667, −0.1667 for the first cohort and the mirror image for the second; its sum over the six treated cells is 0.3333 + 0.3333 − 0.1667 − 0.1667 + 0.1667 + 0.1667 = 0.6667, giving weights 0.5 on the first cohort's quarters 3 and 4, −0.25 on its quarters 5 and 6, and 0.25 on the second cohort's quarters 5 and 6. TWFE = 0.5 × (−3 − 6) − 0.25 × (−9 − 12) + 0.25 × (−3 − 6) = −4.5 + 5.25 − 2.25 = −1.5 bps. Goodman-Bacon: over quarters 1–4 the first cohort against the not-yet-treated second gives (25.5 − 30) − (35 − 35) = −4.5 bps; over quarters 3–6 the second cohort against the already-treated first gives (30.5 − 35) − (19.5 − 25.5) = +1.5 bps. Both windows cover two-thirds of the panel and both have treatment variance 0.25 × 0.5 × 0.5, so the weights are 0.5 and 0.5, and 0.5 × (−4.5) + 0.5 × 1.5 = −1.5. Identified group-time effects: ATT(3,3) = (27 − 30) − (35 − 35) = −3 bps and ATT(3,4) = (24 − 30) − (35 − 35) = −6 bps, both exact; nothing is identified from quarter 5 on. With a never-treated stock added, TWFE becomes −4.5 bps against a true −6.5. Interpretation: the weight on the forbidden comparison is 0.5 rather than 0.75 because here the late cohort's window is no longer than the early cohort's and treatment switches on exactly halfway through both, whereas in the lesson's panel the late-versus-early window covered five of six quarters. The never-treated stock adds clean comparisons with each cohort, but the late-versus-already-treated comparison keeps positive weight, so the estimate moves toward the truth without reaching it.",
        "questions": [
            ('A TWFE regression puts weights 0.6, 0.6, −0.2, −0.2 and 0.2 on five treated cells whose effects are −1, −2, −5, −6 and −1 bps. What does TWFE return, and what is the average effect on treated cells?', 'TWFE +0.2 bps; average effect −3.0 bps', 'TWFE −3.0 bps; average effect −3.0 bps', 'TWFE −4.2 bps; average effect −3.0 bps', 'TWFE = 0.6 × (−1) + 0.6 × (−2) − 0.2 × (−5) − 0.2 × (−6) + 0.2 × (−1) = −0.6 − 1.2 + 1.0 + 1.2 − 0.2 = +0.2 bps, while the simple average of the five effects is −15/5 = −3.0 bps. The negative weights fall on the largest effects and flip the sign; −4.2 drops the minus sign of the two negative weights, and −3.0 assumes the weights are equal.'),
            ('Inside a staggered TWFE regression, which 2×2 comparison can be biased even when parallel trends and no anticipation both hold?', 'Late adopters against early adopters that are already treated', 'Early adopters against late adopters that are not yet treated', 'Any treated cohort against units that are never treated at all', "Comparing late adopters with already-treated early adopters subtracts the early adopters' change in outcome, which includes any change in their own treatment effect, as if it were a common trend. Comparisons with not-yet-treated or never-treated units use controls whose outcomes move only with the trend, so under the two assumptions they are clean."),
            ('Cohort g = 3 has a mean spread of 15.0 bps in period 2 and 12.5 bps in period 4. Units not yet treated in period 4 have 18.0 bps in period 2 and 17.5 bps in period 4. What is ATT(3, 4)?', '−2.0 bps', '−2.5 bps', '−3.0 bps', "ATT(3,4) = (12.5 − 15.0) − (17.5 − 18.0) = −2.5 − (−0.5) = −2.0 bps, using period g − 1 = 2 as the base. −2.5 ignores the control group's own decline of 0.5 bps, and −3.0 adds that decline with the wrong sign."),
            ('In a staggered panel with no never-treated units, under which pattern of effects does the TWFE coefficient equal the average effect on treated cells exactly?', 'When every treated cell has the same effect', 'When effects grow steadily with time treated', 'When the late cohort outnumbers the early one', 'TWFE is a weighted sum of cell effects whose weights sum to one, so a constant effect τ gives τ whatever the weights are. Effects that grow with time treated put the largest effects on the cells with negative weight, which is the failure case, and changing cohort sizes changes the weights without making them all positive.'),
        ],
        "references": [
            ('Goodman-Bacon 2021 · Difference-in-differences with variation in treatment timing', 'https://doi.org/10.1016/j.jeconom.2021.03.014'),
            ("Callaway and Sant'Anna 2021 · Difference-in-differences with multiple time periods", 'https://doi.org/10.1016/j.jeconom.2020.12.001'),
            ('Sun and Abraham 2021 · Estimating dynamic treatment effects in event studies with heterogeneous treatment effects', 'https://doi.org/10.1016/j.jeconom.2020.09.006'),
            ('Baker, Larcker and Wang 2022 · How much should we trust staggered difference-in-differences estimates?', 'https://doi.org/10.1016/j.jfineco.2022.01.004'),
        ],
        "terms": [
            ('Staggered adoption', 'A design in which units start an absorbing treatment at different dates. Two-way fixed effects then mixes clean comparisons with comparisons against units that are already treated.'),
            ('Forbidden comparison', 'A 2×2 comparison inside a TWFE regression that uses already-treated units as the control. If their treatment effect changes over time, that change is subtracted as if it were a common trend.'),
            ('Group-time effect', "The average effect in period t for the cohort first treated in period g. Under parallel trends and no anticipation it equals that cohort's change since period g − 1 minus the change for units not yet treated, or never treated, at t."),
        ],
    },
    {
        "id": '38.4',
        "part": 1,
        "title": 'Synthetic control methods for a single treated unit',
        "objective": 'Build a synthetic control from donor weights that are non-negative and sum to one, read its pre-period fit and effect path, and judge it with a placebo-in-space test whose smallest attainable p-value you can state in advance.',
        "principle": r"""Lessons 3.25 and 38.3 compared groups of treated units with groups of controls. Many questions in finance have one treated unit: one exchange changes its rules, one sector index enters a programme, one country moves its policy rate. A difference-in-differences against the average of all other units then assumes that every control is equally comparable, which is rarely true. The synthetic control method of Abadie and Gardeazabal (2003) and Abadie, Diamond and Hainmueller (2010) builds the comparison unit from data instead.

**The estimator.** Let unit 1 be treated from period $T_0+1$ and units $j=2,\dots,J+1$ form the donor pool. Choose weights $w=(w_2,\dots,w_{J+1})$ with
$$w_j\ge 0,\qquad \sum_{j=2}^{J+1}w_j=1,\qquad \hat w=\arg\min_w\sum_{t\le T_0}\Big(Y_{1t}-\sum_j w_jY_{jt}\Big)^2 ,$$
so that the weighted donors track the treated unit before treatment. The effect estimate in each post period is the gap $\hat\tau_t=Y_{1t}-\sum_j\hat w_jY_{jt}$ for $t>T_0$. In the original papers the weights match a vector of predictors, pre-period outcomes and covariates, each with an importance weight; matching pre-period outcomes alone, as here, is the simplest version.

**Why convex weights.** Non-negative weights that sum to one make the synthetic unit an interpolation between real donors, never an extrapolation beyond them. A regression of the treated unit on donors would allow negative weights and fit the pre-period better, but its counterfactual can lie outside anything observed. The constraint also makes weights sparse and readable: you can say which donors build the counterfactual, and check whether that makes institutional sense. The cost is that a treated unit outside the donors' range, the most or least liquid of all units, cannot be matched closely, and a poor pre-period fit is then a verdict on the design rather than something to tune away.

**Why pre-period fit matters, and when it misleads.** Abadie, Diamond and Hainmueller justify the method with a linear factor model, $Y_{it}(0)=\delta_t+\lambda_t\mu_i+\varepsilon_{it}$, where $\mu_i$ are unobserved unit loadings on common factors $\lambda_t$. If the synthetic unit reproduces the treated unit's outcomes over a long pre-period, it must approximately reproduce its loadings too, and the bias of the post-period gap shrinks as the number of pre-periods grows relative to the noise. Over a short pre-period the same close fit can come from fitting noise. With four quarters and three free weights, as below, a near-perfect fit is cheap. Abadie (2021) sets out the data requirements: a long pre-period, a donor pool of units subject to similar forces and unaffected by the intervention, no anticipation, and a treated unit inside the donors' range.

**Inference by placebos.** There is one treated unit, so classical standard errors do not apply. The placebo-in-space test reassigns the treatment to each donor in turn, builds its synthetic control from the remaining units, the actually treated unit included, and computes the ratio
$$R_i=\frac{\text{post-period MSPE}_i}{\text{pre-period MSPE}_i},\qquad \text{MSPE}=\text{mean squared gap},$$
which penalizes placebos whose pre-period fit is poor. If the treated unit's ratio ranks $k$-th largest among the $J+1$ units, the permutation p-value is $k/(J+1)$. This has a hard floor: with $J$ donors the smallest attainable p-value is $\tfrac{1}{J+1}$, so a test at the 5% level needs at least 19 donors, whatever the size of the effect. Read as a p-value, the rank is classical randomization inference only if the treated unit was chosen at random among the $J+1$ units, a condition Abadie, Diamond and Hainmueller (2010) call rather restrictive; otherwise it is a benchmark for how unusual the treated unit's gap is among comparable units.

**Threats.** Donor contamination, when the intervention also moves a donor, shifts the gap by that donor's weight times its own response: toward zero if the donor moves with the treated unit, away from zero if liquidity migrates from the donors to the treated unit. Anticipation, when the treated unit responds before $T_0$, shows up as pre-period gaps that grow toward the treatment date; moving $T_0$ back is the fix. Interpolation bias arises when donors are mixed across very different units whose relation to the outcome is not linear. Synthetic difference-in-differences (Arkhangelsky et al. 2021) combines unit weights in the spirit of synthetic control, allowing a level shift, with time weights and a difference-in-differences comparison, and relaxes the need to match the treated unit's level exactly.""",
        "case": r"""**Evidence.** Synthetic experiment: the treated index is built from planted donor weights, planted noise and a planted effect of −3 bps; no historical index data are used.

From quarter 5 the Nusa Exchange applies the programme to one sector index only. Cedar Capital's desk tracks that index's average quoted spread for four quarters before and two after, together with four untouched sector indices, D1 to D4, as donors. The donors' spreads are D1 = (20, 21, 22, 21, 22, 23), D2 = (30, 29, 28, 29, 28, 27), D3 = (25, 27, 26, 28, 27, 26) and D4 = (40, 41, 43, 42, 44, 45) bps. The treated index is 0.5 D1 + 0.3 D2 + 0.2 D3, plus noise of (0.2, −0.2, 0.1, −0.1, 0, 0), minus 3 bps in both post quarters: (24.2, 24.4, 24.7, 24.7, 21.8, 21.8) bps.

**Step 1: the weights.** The worksheet cannot call an optimizer, so it searches every weight vector on a grid of step 0.1 that is non-negative and sums to one: 286 vectors. The best is 0.5, 0.3, 0.2 and 0.0 on D1 to D4, with pre-period gaps of 0.2, −0.2, 0.1 and −0.1 bps and a pre-period MSPE of 0.025. The grid is a modelling choice; the Workflow shows what a continuous optimizer returns.

**Step 2: the effect path.** The synthetic index is 24.8 bps in both post quarters, so the gaps are −3.0 and −3.0 bps. The post-period MSPE is 9.0, and the ratio is 9.0/0.025 = 360.

**Step 3: placebos.** Each donor in turn is treated as if it had entered the programme, with the other four units, the actually treated index included, as its donors in their original order:
- D1's best fit puts all its weight on the treated index, with a pre-period MSPE of 12.545. D1's pre-period spreads of 20 to 22 bps lie below every other unit's, so no convex combination reaches them. Its ratio is 0.059: the treated index's own fall of 3 bps in the post quarters closes most of D1's gap.
- D2 puts 0.6 on the treated index, with a pre-period MSPE of 1.5372 and a ratio of 1.2246.
- D3 puts 0.8 on the treated index, with a pre-period MSPE of 1.0298 and a ratio of 3.6023.
- D4's pre-period spreads of 40 to 43 bps lie above every other unit's; its best fit, all weight on D2, has a pre-period MSPE of 159.5, and its ratio is 1.8182.

Three of the four placebos lean on the treated index, so its −3 bps enters their post-period synthetics. Holding their weights fixed and removing the effect, their ratios would be 0.4416 for D1, 6.0958 for D2 and 0.5259 for D3, instead of 0.059, 1.2246 and 3.6023. Keeping the treated unit in the placebo donor pools follows Abadie, Diamond and Hainmueller (2010); the contamination it causes has no fixed sign, and the treated ratio of 360 ranks first either way.

**Step 4: the test.** The treated ratio of 360 ranks first of five, so the placebo p-value is 1/5 = 0.2, the smallest value this design can produce. The exchange chose the index rather than drawing it at random, so 0.2 is a benchmark for how unusual the gap is, not a randomization p-value. The evidence is a stable gap of −3 bps against a pre-period fit forty times tighter than any placebo's, which is persuasive descriptively but cannot reach conventional significance with four donors.""",
        "workflow": r"""**Tools.** With an optimizer the weights come from a constrained least-squares problem; scipy's SLSQP handles the simplex constraint (scipy 1.18):

```python
import numpy as np
from scipy.optimize import minimize

donors = np.array([[20, 21, 22, 21, 22, 23],
                   [30, 29, 28, 29, 28, 27],
                   [25, 27, 26, 28, 27, 26],
                   [40, 41, 43, 42, 44, 45]], dtype=float)
treated = np.array([24.2, 24.4, 24.7, 24.7, 21.8, 21.8])
pre = slice(0, 4)

def loss(w):
    return np.mean((treated[pre] - w @ donors[:, pre]) ** 2)

res = minimize(loss, x0=np.full(4, 0.25), method="SLSQP",
               bounds=[(0.0, 1.0)] * 4,
               constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0}],
               options={"ftol": 1e-12, "maxiter": 500})
gaps = treated - res.x @ donors
print(np.round(res.x, 4), round(loss(res.x), 5), np.round(gaps[4:], 3))
```

It returns weights of about 0.559, 0.355, 0.073 and 0.013, a pre-period MSPE of 0.0063 and post-period gaps of −2.973 and −3.118 bps. The continuous solution fits the planted noise better than the true weights do, which is the short-pre-period warning in action: three free weights and four quarters leave little to discipline the fit, and a smaller pre-period MSPE inflates the ratio without making the counterfactual more credible. For predictor weighting, covariates and the placebo machinery, the `Synth` packages for R and Stata from the method's authors are the reference implementations.

**Diagnostics.**
- Report the pre-period root MSPE beside the scale of the effect. A gap of 3 bps means little if the pre-period fit misses by 2 bps.
- Read the weights. A synthetic sector index built mostly from an unrelated sector needs an institutional explanation.
- Leave one donor out at a time and re-estimate. An effect that depends on one donor is that donor's story.
- Backdate the treatment: pretend it started in quarter 3 and check that no gap opens before quarter 5.
- Check the range: a treated unit outside the donors' minimum and maximum in the pre-period cannot be fitted well by any convex combination.

**When the model fails.** The first failure is arithmetic. With four donors the treated unit can at best rank first of five, so the smallest attainable p-value is 1/5 = 0.2, and a ratio of 360 cannot reach 0.05: a p-value of 0.05 needs at least 19 donors. Reporting "p = 0.2" without the floor makes a strong pattern look weak; reporting the ratio without the p-value makes it look stronger than any test supports. The second failure is contamination. Suppose dealers who joined the programme also tighten their quotes in D1, so that D1's post-period spreads fall by 3 bps, from 22 and 23 to 19 and 20. The pre-period is unchanged, so the weights stay at 0.5, 0.3, 0.2 and 0.0, but the synthetic index falls by 0.5 × 3 = 1.5 bps in each post quarter. The gaps shrink to −1.5 and −1.5 bps: half the effect disappears, and nothing in the pre-period fit warns you. Donors must be chosen for being out of reach of the intervention, not for fitting well.

**What to report.** The donor pool and the reasons for each inclusion; the pre-period and the matching variables; the weights; the pre-period root MSPE; the effect path; the full placebo distribution with the p-value and its floor; leave-one-out and backdating results; and a statement that the design assumes no donor was affected.""",
        "formula": '\\hat w=\\arg\\min_{w_j\\ge 0,\\ \\sum_j w_j=1}\\ \\sum_{t\\le T_0}\\Big(Y_{1t}-\\sum_j w_jY_{jt}\\Big)^2,\\qquad \\hat\\tau_t=Y_{1t}-\\sum_j\\hat w_jY_{jt},\\qquad R=\\frac{\\text{MSPE}_{\\text{post}}}{\\text{MSPE}_{\\text{pre}}}',
        "language": 'python',
        "code": r"""# Quoted spreads (bps), quarters 1-4 before and 5-6 after the programme (synthetic).
tr = [24.2, 24.4, 24.7, 24.7, 21.8, 21.8]
d1 = [20.0, 21.0, 22.0, 21.0, 22.0, 23.0]
d2 = [30.0, 29.0, 28.0, 29.0, 28.0, 27.0]
d3 = [25.0, 27.0, 26.0, 28.0, 27.0, 26.0]
d4 = [40.0, 41.0, 43.0, 42.0, 44.0, 45.0]

def synth(y, a, b, c, d):
    # Grid search over weights of step 0.1 that are non-negative and sum to one.
    best = 1.0e9
    wa = 0
    wb = 0
    wc = 0
    for i in range(11):
        for j in range(11 - i):
            for k in range(11 - i - j):
                m = 10 - i - j - k
                e0 = y[0] - (i * a[0] + j * b[0] + k * c[0] + m * d[0]) / 10
                e1 = y[1] - (i * a[1] + j * b[1] + k * c[1] + m * d[1]) / 10
                e2 = y[2] - (i * a[2] + j * b[2] + k * c[2] + m * d[2]) / 10
                e3 = y[3] - (i * a[3] + j * b[3] + k * c[3] + m * d[3]) / 10
                sse = e0 * e0 + e1 * e1 + e2 * e2 + e3 * e3
                if sse < best - 1.0e-12:
                    best = sse
                    wa = i
                    wb = j
                    wc = k
    wd = 10 - wa - wb - wc
    g4 = y[4] - (wa * a[4] + wb * b[4] + wc * c[4] + wd * d[4]) / 10
    g5 = y[5] - (wa * a[5] + wb * b[5] + wc * c[5] + wd * d[5]) / 10
    pre = best / 4
    post = (g4 * g4 + g5 * g5) / 2
    return [wa / 10, wb / 10, wc / 10, wd / 10, pre, post, post / pre, g4, g5]

count = 0
for i in range(11):
    for j in range(11 - i):
        for k in range(11 - i - j):
            count += 1
print("Grid size:", count)

t = synth(tr, d1, d2, d3, d4)
print("Treated weight on D1:", round(t[0], 2))
print("Treated weight on D2:", round(t[1], 2))
print("Treated weight on D3:", round(t[2], 2))
print("Treated weight on D4:", round(t[3], 2))
print("Treated pre-period MSPE:", round(t[4], 4))
print("Treated gap, quarter 5 (bps):", round(t[7], 3))
print("Treated gap, quarter 6 (bps):", round(t[8], 3))
print("Treated post-period MSPE:", round(t[5], 4))
print("Treated post/pre ratio:", round(t[6], 2))

# Placebos: each donor treated in turn; the other four units, in order, are its donors.
p1 = synth(d1, tr, d2, d3, d4)
p2 = synth(d2, tr, d1, d3, d4)
p3 = synth(d3, tr, d1, d2, d4)
p4 = synth(d4, tr, d1, d2, d3)
print("Placebo D1 weight on the treated index:", round(p1[0], 2))
print("Placebo D1 pre-period MSPE:", round(p1[4], 4))
print("Placebo D1 ratio:", round(p1[6], 4))
print("Placebo D2 pre-period MSPE:", round(p2[4], 4))
print("Placebo D2 ratio:", round(p2[6], 4))
print("Placebo D3 pre-period MSPE:", round(p3[4], 4))
print("Placebo D3 ratio:", round(p3[6], 4))
print("Placebo D2 weight on the treated index:", round(p2[0], 2))
print("Placebo D3 weight on the treated index:", round(p3[0], 2))

# Contamination inside the placebos: remove the treated index's -3 bps, holding placebo weights fixed.
def ratio_without_effect(p):
    g4 = p[7] - 3.0 * p[0]
    g5 = p[8] - 3.0 * p[0]
    return (g4 * g4 + g5 * g5) / 2 / p[4]

print("Placebo D1 ratio without the treated effect:", round(ratio_without_effect(p1), 4))
print("Placebo D2 ratio without the treated effect:", round(ratio_without_effect(p2), 4))
print("Placebo D3 ratio without the treated effect:", round(ratio_without_effect(p3), 4))
print("Placebo D4 weight on D2:", round(p4[2], 2))
print("Placebo D4 pre-period MSPE:", round(p4[4], 4))
print("Placebo D4 ratio:", round(p4[6], 4))

rank = 1
for r in [p1[6], p2[6], p3[6], p4[6]]:
    if r >= t[6]:
        rank += 1
print("Rank of the treated ratio:", rank)
print("Placebo p-value:", round(rank / 5, 2))
print("Smallest attainable p-value:", round(1 / 5, 2))

# Contamination: D1 also responds, its post-period spreads falling by 3 bps.
d1c = [20.0, 21.0, 22.0, 21.0, 19.0, 20.0]
tc = synth(tr, d1c, d2, d3, d4)
print("Contaminated weight on D1:", round(tc[0], 2))
print("Gap with a contaminated donor, quarter 5 (bps):", round(tc[7], 3))
print("Gap with a contaminated donor, quarter 6 (bps):", round(tc[8], 3))""",
        "expected": None,
        "task": 'Rebuild the case with a planted effect of −2 bps instead of −3 and larger pre-period noise of (0.4, −0.4, 0.2, −0.2, 0, 0), so that the treated index is (24.4, 24.2, 24.8, 24.6, 22.8, 22.8) bps; the donors are unchanged. Using the same grid of step 0.1, find the treated weights, the pre-period MSPE, the two post-period gaps and the post/pre ratio. Then run the four placebos, each with the other four units as donors in their original order, and report each ratio, the rank and the p-value. Interpret: did the noisier pre-period or the smaller effect change the conclusion, and what would have to change in the design for the test to reach the 5% level?',
        "solution": 'The grid again selects weights 0.5, 0.3, 0.2 and 0.0. The pre-period gaps are 0.4, −0.4, 0.2 and −0.2 bps, so the pre-period MSPE is (0.16 + 0.16 + 0.04 + 0.04)/4 = 0.1. The synthetic index is 24.8 bps in both post quarters, so the gaps are −2.0 and −2.0 bps, the post-period MSPE is 4.0, and the ratio is 4.0/0.1 = 40. Placebos: D1 puts all its weight on the treated index, with a pre-period MSPE of 12.6 and a post-period MSPE of 0.34, ratio 0.027; D2 has a ratio of 2.4438 (pre-period MSPE 1.497); D3 now puts weights 0.6, 0.2 and 0.2 on D1, D2 and D4, with a ratio of 2.2807 (pre-period MSPE 1.14); D4, fitted entirely by D2, keeps a pre-period MSPE of 159.5 and a ratio of 1.8182. The treated ratio of 40 still ranks first of five, so the p-value is 0.2. The conclusion did not change: the ratio fell from 360 to 40 because the effect shrank and the pre-period noise doubled, but no placebo comes close, and the p-value was already at its floor. To reach the 5% level the design needs at least 19 comparable, unaffected donors, because the smallest attainable p-value is 1/(J + 1); a larger effect or a cleaner fit cannot lower it. Even then, the rank is a randomization p-value only if the treated index was chosen at random; an index the exchange picked gives a benchmark, not a test.',
        "questions": [
            ("A synthetic control's pre-period gaps are 0.4, −0.4, 0.2 and −0.2, and its two post-period gaps are −2 and −4. What is its post/pre MSPE ratio?", '100', '200', '10', 'The pre-period MSPE is (0.16 + 0.16 + 0.04 + 0.04)/4 = 0.1 and the post-period MSPE is (4 + 16)/2 = 10, so the ratio is 10/0.1 = 100. The value 200 uses the sum of the squared post gaps, 20, instead of their mean, and 10 is the ratio of root MSPEs, √10/√0.1, a different number that gives the same ranking, because the square root preserves order.'),
            ('Why does the synthetic control method restrict donor weights to be non-negative and to sum to one?', "To keep the counterfactual an interpolation within the donors' range", 'To guarantee an exact pre-period fit whatever the donors happen to look like', 'To make the placebo p-value exact even in samples with very few donors', "Convex weights build the counterfactual as a weighted average of real donors, so it cannot extrapolate beyond them, and the weights stay sparse and readable. They do not guarantee a good fit: a treated unit outside the donors' range cannot be matched closely. The placebo p-value's validity comes from the permutation logic, not from the weight constraint."),
            ("A synthetic-control study of one country's capital-control change uses 9 donor countries, and the treated country's post/pre ratio is the largest of all 10 units. What is the placebo p-value, and how many donors would a p-value of 0.05 require at minimum?", '0.10; at least 19 donors', '0.05; at least 9 donors', '0.10; at least 20 donors', 'Ranking first among J + 1 = 10 units gives p = 1/10 = 0.10. A p-value of 0.05 needs 1/(J + 1) ≤ 0.05, so J + 1 ≥ 20 units, that is at least 19 donors plus the treated unit. Twenty donors would also work but is not the minimum, and the 9-donor design can never reach 0.05.'),
            ("Donor A carries a weight of 0.6 in a synthetic control. After the intervention, spillovers lower donor A's outcome by 2 units in every post period, while the true effect on the treated unit is −5. What gap does the method report?", '−3.8', '−5.0', '−6.2', "The synthetic unit falls by 0.6 × 2 = 1.2 because of the contaminated donor, so the gap is −5 − (−1.2) = −3.8, biased toward zero. −5.0 ignores the contamination, and −6.2 adds the donor's response instead of subtracting it."),
        ],
        "references": [
            ('Abadie and Gardeazabal 2003 · The economic costs of conflict: a case study of the Basque Country', 'https://doi.org/10.1257/000282803321455188'),
            ("Abadie, Diamond and Hainmueller 2010 · Synthetic control methods for comparative case studies: estimating the effect of California's tobacco control program", 'https://doi.org/10.1198/jasa.2009.ap08746'),
            ('Abadie 2021 · Using synthetic controls: feasibility, data requirements, and methodological aspects', 'https://doi.org/10.1257/jel.20191450'),
            ('Arkhangelsky et al. 2021 · Synthetic difference-in-differences', 'https://doi.org/10.1257/aer.20190159'),
        ],
        "terms": [
            ('Synthetic control', 'A weighted average of untreated donor units, with non-negative weights summing to one, chosen to track a single treated unit before the intervention. Its post-period path is the counterfactual.'),
            ('Donor pool', 'The untreated units from which a synthetic control is built. They must face similar forces to the treated unit and be unaffected by the intervention.'),
            ('Placebo-in-space test', "A permutation test that applies the method to each donor as if it had been treated and ranks the treated unit's post/pre MSPE ratio among all units; with J donors its smallest p-value is 1/(J + 1)."),
        ],
    },
    {
        "id": '38.5',
        "part": 2,
        "title": 'Regression discontinuity designs: local fits, bandwidths and manipulation',
        "objective": 'Estimate a sharp regression-discontinuity effect with local linear fits, explain where its bias and variance come from as the bandwidth changes, and test the running variable for manipulation before trusting the estimate.',
        "principle": r"""Lessons 3.25, 38.3 and 38.4 compared groups over time. A regression discontinuity (RD) design compares units at one point of a rule. When treatment switches on at a threshold of a score, units just above and just below the threshold differ in treatment and, if nothing else jumps there, in little else. Hahn, Todd and van der Klaauw (2001) set out the identification argument and the estimators.

**Sharp design and continuity.** Let $X$ be the running variable (the score), $c$ the cutoff and $D=\mathbf{1}[X\ge c]$. If $E[Y(0)\mid X=x]$ and $E[Y(1)\mid X=x]$ are both continuous in $x$ at $c$, then
$$\tau_{RD}=\lim_{x\downarrow c}E[Y\mid X=x]-\lim_{x\uparrow c}E[Y\mid X=x]=E[Y(1)-Y(0)\mid X=c].$$
Above the cutoff the observed outcome is $Y(1)$ and below it $Y(0)$, and continuity lets each one-sided limit stand in for the potential-outcome mean at $c$ itself. Nothing like unconfoundedness with overlap is needed: assignment is a deterministic function of $X$, so there is no overlap anywhere except in the limit, and the design trades overlap for continuity. The estimand is local, the effect for units at the cutoff. Continuity cannot be tested directly, but it has testable implications: covariates fixed before the score was measured should not jump at $c$, and neither should the density of $X$.

**Fuzzy design.** When crossing $c$ changes the probability of treatment without fixing it, the effect is the jump in the outcome divided by the jump in treatment, $\tau=\Delta E[Y\mid X]/\Delta E[D\mid X]$ at $c$: a Wald ratio at the cutoff, which under monotonicity is the LATE of Lesson 38.2 for compliers at the cutoff. If participation jumps from 0.2 to 0.8 and spreads jump by −1.8 bps, the estimate is −1.8/0.6 = −3.0 bps.

**Local linear estimation.** Fit a separate line on each side within a bandwidth $h$ and difference the two fitted values at $c$. Each one-sided fit is a boundary problem whose bias is of order $h^2m''(c^\pm)$, where $m(x)=E[Y\mid X=x]$; with the same kernel and bandwidth on both sides the two leading terms share one constant, so the bias of the RD estimate is proportional to $h^2\,[m''(c^+)-m''(c^-)]$. The variance falls as more observations enter the window. The bandwidth therefore trades bias for variance, and at the mean-squared-error-optimal $h$ the bias is of the same order as the standard error, so a conventional 95% interval centred on the estimate undercovers. Calonico, Cattaneo and Titiunik (2014) subtract an estimate of the bias, from a local quadratic fit with its own bandwidth, and widen the standard error to include the sampling variability of that correction. The result is the robust bias-corrected interval.

**Discrete scores.** The textbook cancellation assumes data on a continuum. With integer scores the right-hand window contains the cutoff, while the left-hand window stops one unit short of it, so the left fit has to extrapolate. A line fitted to a convex curve lies below the curve at and beyond the edges of its window, and the extra unit of extrapolation leaves a bias even when the curvature is identical on both sides. The case shows its size. Inference needs care too: with a discrete score, conventional intervals, and intervals clustered by score value, can undercover; report bias-aware intervals or rdrobust's mass-point adjustment, and treat the estimate as an extrapolation from the nearest scores.

**Manipulation.** If units can move their score across the threshold, those just above are a selected group. McCrary (2008) proposes a density test: estimate the density of $X$ separately on each side of $c$, by smoothing a fine histogram with local linear fits, and test whether the log difference of the two estimates at $c$ is zero. A jump means sorting, and then the design fails however good the fit is.

**Why not a global polynomial.** Gelman and Imbens (2019) argue against fitting high-order polynomials over the whole range. The fitted value at the cutoff is a weighted average of all outcomes, and high-order fits give large weights, some positive and some negative, to observations far from the cutoff. The estimates are noisy and sensitive to the chosen degree, and their confidence intervals undercover. Local linear or local quadratic fits are the default.""",
        "case": r"""**Evidence.** Synthetic experiment: spreads come from a planted quadratic, a planted jump of −3 bps and listed noise; no historical data are used.

The Nusa Exchange imposes the obligation on its least liquid stocks: those whose illiquidity score, built from last year's volume and quote counts and centred at the threshold, is at least 0. Cedar Capital's desk has 20 stocks with integer scores from −10 to 9. Spreads follow $y=20+0.4x+0.03x^2-3\cdot\mathbf{1}[x\ge 0]$ plus listed noise (0.3, −0.2, 0.1, … , 0.3, −0.2) whose standard deviation is 0.1936 bps. The stock at $x=-1$ has a spread of 19.63 bps and the stock at $x=0$ has 16.9 bps.

**Step 1: the naive comparison.** The ten obligated stocks average 0.69 bps more than the ten others. The sign is wrong, because the rule selects illiquid stocks, whose spreads are wide whether or not they are obligated.

**Step 2: local linear fits.** With $h=3$ the right window holds $x$ = 0, 1, 2 and the left window $x$ = −3, −2, −1. The right line's intercept is 17.0233 bps and the left line's value at zero is 20.0667 bps, so the estimate is −3.0433 bps. With $h=5$ it is −2.96 bps and with $h=10$ it is −2.6909 bps.

**Step 3: where the drift comes from.** Without noise the three estimates would be −2.91, −2.85 and −2.7 bps. The quadratic coefficient is 0.03 on both sides, so $m''=0.06$ on both sides and the textbook leading bias cancels. The drift, exactly 0.03 times $h$, comes from the integer grid: the left fit ends at $x=-1$ and extrapolates one unit to the cutoff, where a line fitted to a convex curve falls short of it. Widening the window buys precision. The variance multipliers, the sums of squared weights that multiply the noise variance, are 3.1667, 1.7 and 0.8121 for $h$ = 3, 5 and 10.

**Step 4: the global quartic.** A quartic fitted to each side's ten points gives −3.4248 bps. Without noise it would give exactly −3.0, because the true curve is a quadratic, so the error of 0.42 bps is noise, not bias. The quartic's variance multiplier is 11.8537, about seven times the 1.7 of the local fit with $h=5$; with the planted noise its standard error is 0.6665 bps against 0.2524 bps. Its left-side weights change sign several times: 2.5 on the stock at $x=-1$, −1.25 on the stock at $x=-3$, and 0.5 even on the stock at $x=-10$, the farthest from the cutoff.""",
        "workflow": r"""**Tools.** A local linear fit with a uniform kernel is an interacted regression on the window; rdrobust adds data-driven bandwidths and robust bias-corrected intervals, and rddensity runs the manipulation test (statsmodels 0.15, rdrobust 2.1, rddensity 3.0; `df` holds the score `x` and the spread `y`):

```python
import statsmodels.formula.api as smf
from rdrobust import rdrobust
from rddensity import rddensity

h = 5.0
win = df[(df["x"] >= -h) & (df["x"] < h)].assign(right=lambda d: (d["x"] >= 0).astype(float))
fit = smf.ols("y ~ right * x", data=win).fit(cov_type="HC1")
print(fit.params["right"], fit.bse["right"])          # jump at x = 0, uniform kernel

est = rdrobust(df["y"], df["x"], c=0.0, p=1, kernel="triangular", bwselect="mserd")
print(est)                                            # conventional and robust bias-corrected results
dens = rddensity(X=df["x"], c=0.0)
print(dens.test)                                      # t_jk and p_jk: density test at the cutoff
```

With only 20 integer scores, as in the case, these data-driven procedures are fragile; they are meant for hundreds of observations, and rdrobust warns about mass points when the score is discrete.

**Diagnostics.**
- Plot binned means of the outcome against the score with the local fits overlaid, and look at the raw data before any estimate.
- Re-estimate at several bandwidths and report the path, not the best-looking point.
- Test pre-determined covariates, such as last year's spread, for jumps at the cutoff. A covariate that jumps is evidence that the stocks on the two sides differ.
- Run placebo cutoffs at scores where nothing happens; jumps there measure how often the procedure finds an effect in noise.
- Test the density of the score at the cutoff.

**When the model fails.** Three failures sit in this one data set. The naive difference of means, +0.69 bps, has the wrong sign. The global quartic, −3.42 bps, looks sharper than the local fits but is noise amplified by its weights: with its standard error of 0.6665 bps, an error larger than 1 bp has probability 0.1335, against 0.0004 for the local fit with $h=5$, whose standard error is 0.2524 bps and bias 0.15 bps. The third failure, manipulation, cannot be seen in any fit of the outcome. Suppose that in a wider universe of 182 scored stocks, counted in bins of two score points, the counts are:
- 30, 29 and 18 stocks in the three bins below the cutoff, from [−6, −4) up to [−2, 0);
- 44, 31 and 30 stocks in the three bins above it, from [0, 2) up to [4, 6).

With a smooth density the 62 stocks in the two bins next to the cutoff would split about evenly. Instead 44 sit above and 18 below, giving z = 3.302 and a one-sided p-value of 0.0005 by the normal approximation, and a log ratio of 0.8938, the bin-count analogue of McCrary's statistic. Some issuers just below the threshold appear to have pushed their scores up, for instance by curbing share buybacks or their liquidity provider's quoting during the measurement window, to qualify for free market making. Those stocks differ from their neighbours below, continuity fails, and the RD estimate mixes the programme's effect with whatever made those issuers act. The remedies are design choices, not estimation tricks: a score measured before the rule was announced, or a donut RD that drops the bins next to the cutoff at the cost of more extrapolation.

**What to report.** The rule, the score and when it was measured; binned plots; estimates at several bandwidths with robust bias-corrected intervals; the density test and covariate balance at the cutoff; placebo cutoffs; and the reminder that the effect is local to stocks at the threshold.""",
        "formula": '\\tau_{RD}=\\lim_{x\\downarrow c}E[Y\\mid X=x]-\\lim_{x\\uparrow c}E[Y\\mid X=x]=E[Y(1)-Y(0)\\mid X=c],\\qquad \\hat\\tau=\\hat\\alpha_+(h)-\\hat\\alpha_-(h)',
        "language": 'python',
        "code": r"""import numpy as np
from math import sqrt, log, exp

# Twenty fictional Nusa stocks with illiquidity scores -10 ... 9; the obligation applies at score >= 0.
noise = np.array([0.3, -0.2, 0.1, -0.3, 0.2, -0.1, 0.2, -0.2, 0.1, 0.0,
                  -0.1, 0.2, -0.3, 0.1, 0.2, -0.2, 0.1, -0.1, 0.3, -0.2])
x = np.array(range(20)) - 10.0
right = np.where(x >= 0, 1.0, 0.0)
m = 20.0 + 0.4 * x + 0.03 * x * x - 3.0 * right      # noiseless spreads (bps)
y = m + noise
sd = np.std(noise)
print("Spread at score -1 (bps):", round(y[9], 2))
print("Spread at score 0 (bps):", round(y[10], 2))
print("Noise standard deviation (bps):", round(sd, 4))
print("Naive difference of means (bps):", round(sum(y * right) / 10 - sum(y * (1 - right)) / 10, 2))

def line_at_zero(yy, mask):
    s0 = sum(mask)
    s1 = sum(mask * x)
    s2 = sum(mask * x * x)
    w = mask * (s2 - s1 * x) / (s0 * s2 - s1 * s1)
    return [sum(w * yy), sum(w * w)]

def local_linear(yy, h):
    rmask = right * np.where(x < h, 1.0, 0.0)
    lmask = (1 - right) * np.where(x >= -h, 1.0, 0.0)
    r = line_at_zero(yy, rmask)
    l = line_at_zero(yy, lmask)
    return [r[0] - l[0], r[0], l[0], r[1] + l[1]]

f3 = local_linear(y, 3)
print("Right intercept, h = 3 (bps):", round(f3[1], 4))
print("Left value at zero, h = 3 (bps):", round(f3[2], 4))
for h in [3, 5, 10]:
    f = local_linear(y, h)
    print(f"Local linear estimate, h = {h} (bps):", round(f[0], 4))
    print(f"Noiseless local linear estimate, h = {h} (bps):", round(local_linear(m, h)[0], 4))
    print(f"Variance multiplier, h = {h}:", round(f[3], 4))
print("Implied SE, h = 5 (bps):", round(sd * sqrt(local_linear(y, 5)[3]), 4))

def quartic_at_zero(yy, mask):
    u = x / 10.0
    p1 = mask * u
    p2 = p1 * u
    p3 = p2 * u
    p4 = p3 * u
    p5 = p4 * u
    p6 = p5 * u
    p7 = p6 * u
    p8 = p7 * u
    r0 = np.array([sum(mask), sum(p1), sum(p2), sum(p3), sum(p4), 1.0])
    r1 = np.array([sum(p1), sum(p2), sum(p3), sum(p4), sum(p5), 0.0])
    r2 = np.array([sum(p2), sum(p3), sum(p4), sum(p5), sum(p6), 0.0])
    r3 = np.array([sum(p3), sum(p4), sum(p5), sum(p6), sum(p7), 0.0])
    r4 = np.array([sum(p4), sum(p5), sum(p6), sum(p7), sum(p8), 0.0])
    r1 = r1 - r0 * (r1[0] / r0[0])
    r2 = r2 - r0 * (r2[0] / r0[0])
    r3 = r3 - r0 * (r3[0] / r0[0])
    r4 = r4 - r0 * (r4[0] / r0[0])
    r2 = r2 - r1 * (r2[1] / r1[1])
    r3 = r3 - r1 * (r3[1] / r1[1])
    r4 = r4 - r1 * (r4[1] / r1[1])
    r3 = r3 - r2 * (r3[2] / r2[2])
    r4 = r4 - r2 * (r4[2] / r2[2])
    r4 = r4 - r3 * (r4[3] / r3[3])
    a4 = r4[5] / r4[4]
    a3 = (r3[5] - r3[4] * a4) / r3[3]
    a2 = (r2[5] - r2[3] * a3 - r2[4] * a4) / r2[2]
    a1 = (r1[5] - r1[2] * a2 - r1[3] * a3 - r1[4] * a4) / r1[1]
    a0 = (r0[5] - r0[1] * a1 - r0[2] * a2 - r0[3] * a3 - r0[4] * a4) / r0[0]
    w = a0 * mask + a1 * p1 + a2 * p2 + a3 * p3 + a4 * p4    # weights giving the fit at x = 0
    return [sum(w * yy), sum(w * w), w]

qr = quartic_at_zero(y, right)
ql = quartic_at_zero(y, 1 - right)
print("Quartic estimate (bps):", round(qr[0] - ql[0], 4))
print("Noiseless quartic estimate (bps):", round(quartic_at_zero(m, right)[0] - quartic_at_zero(m, 1 - right)[0], 4))
print("Variance multiplier, quartic:", round(qr[1] + ql[1], 4))
print("Implied SE, quartic (bps):", round(sd * sqrt(qr[1] + ql[1]), 4))
wl = ql[2]
print("Quartic weight on score -1:", round(wl[9], 4))
print("Quartic weight on score -3:", round(wl[7], 4))
print("Quartic weight on score -10:", round(wl[0], 4))

# Manipulation check in a wider universe: counts in score bins of width 2 around the cutoff.
below = 18
above = 44
n_near = below + above
z = (above - n_near / 2) / sqrt(n_near / 4)

def phi(v):
    sign = 1.0
    t0 = v
    if t0 < 0:
        sign = -1.0
        t0 = -t0
    t = 1.0 / (1.0 + 0.2316419 * t0)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * t0 * t0) * poly)

se_q = sd * sqrt(qr[1] + ql[1])
se_l = sd * sqrt(local_linear(y, 5)[3])
bias_l = local_linear(m, 5)[0] + 3.0
print("Bias of the local fit, h = 5 (bps):", round(bias_l, 4))
print("Chance of an error above 1 bp, quartic:", round(2 * (1 - phi(1 / se_q)), 4))
print("Chance of an error above 1 bp, local fit h = 5:", round(1 - phi((1 - bias_l) / se_l) + phi((-1 - bias_l) / se_l), 4))
print("Stocks in the bin just below the cutoff:", below)
print("Stocks in the bin just above the cutoff:", above)
print("Stocks in the wider universe:", 30 + 29 + below + above + 31 + 30)
print("Stocks in the two bins next to the cutoff:", n_near)
print("Bunching z-statistic:", round(z, 3))
print("Bunching one-sided p-value:", round(1 - phi(z), 4))
print("Log ratio of adjacent bin counts:", round(log(above / below), 4))

# A fuzzy design: participation jumps from 0.2 to 0.8, spreads jump by -1.8 bps.
print("Fuzzy RD example estimate (bps):", round(-1.8 / (0.8 - 0.2), 2))""",
        "expected": None,
        "task": "Keep the 20 scores, the cutoff and the noise, but change the truth: the jump is −2 bps, and the curvature differs by side, with spreads 20 + 0.4x on the left and 20 + 0.4x + 0.06x² − 2 on the right. Compute the naive difference of means, the local linear estimates and their noiseless counterparts at h = 3, 5 and 10 (uniform window, 0 ≤ x < h on the right and −h ≤ x < 0 on the left), and the global quartic estimate with its noiseless counterpart. Explain why the local estimates now drift with h faster than in the lesson's case, and say which estimate you would report and how you would present the uncertainty.",
        "solution": 'The naive difference of means is +3.70 bps, wrong in sign by a wide margin because the obligated stocks also sit on the steep, curved part of the spread schedule. Local linear: h = 3 gives a right intercept of 18.0133 and a left value at zero of 20.1667, an estimate of −2.1533 bps; h = 5 gives −2.23 bps; h = 10 gives −2.7109 bps. Without noise the estimates would be −2.02, −2.12 and −2.72 bps: the left side is linear, so its fit is exact, and the right-side line fitted to 0.06x² over x = 0 … h − 1 falls short at zero by 0.01(h − 1)(h − 2) bps, which is 0.02, 0.12 and 0.72 bps. The quartic gives −2.4248 bps; without noise it would be exactly −2.0, so its error of 0.42 bps is noise, as in the lesson. The drift is faster because the curvature now differs across the cutoff, so the leading bias term, proportional to h² times the difference in curvature, no longer cancels; in the lesson the curvature was equal and only the one-unit extrapolation of the discrete grid (0.03h) remained. A defensible report gives the h = 3 or h = 5 local linear estimate, about −2.2 bps, together with the path of estimates across bandwidths and a robust bias-corrected interval of the Calonico–Cattaneo–Titiunik kind, and notes that 20 integer scores are too few for data-driven bandwidth choice; the h = 10 estimate of −2.71 bps should be presented as biased, not as the most precise answer.',
        "questions": [
            ('On the right of a cutoff at 0, three stocks have (score, spread) = (0, 10), (1, 11) and (2, 12). On the left, three have (−3, 12), (−2, 12.5) and (−1, 13). What is the local linear RD estimate?', '−3.5 bps', '−3.0 bps', '−1.5 bps', "The right line has slope 1 and intercept 10. The left line has slope 0.5 and passes through (−2, 12.5), so its value at zero is 12.5 + 0.5 × 2 = 13.5. The estimate is 10 − 13.5 = −3.5 bps. −3.0 compares the two stocks nearest the cutoff without extrapolating the left side to zero, and −1.5 compares the two sides' means, 11 − 12.5."),
            ('In a sharp RD design, the density of the running variable jumps upward just above the cutoff. What does this most directly threaten?', 'Continuity: units just above may differ from units just below', 'Precision: the side with more stocks dominates the local fit', 'Overlap: too few stocks remain just below the cutoff to compare', "A density jump signals that units sorted across the threshold, so those just above are a selected group and the potential-outcome means need not be continuous at the cutoff; the estimate then mixes the treatment effect with selection. Each side's local fit uses only its own stocks, so unequal counts change precision, not the target, and RD does not rely on overlap at the cutoff in the first place."),
            ("At a credit-rating cutoff, the share of bonds that enter a bond index jumps from 0.30 to 0.70, and the bonds' yield spread drops by 12 bps at the cutoff. What is the fuzzy RD estimate of index inclusion's effect on the spread?", '−30 bps', '−12 bps', '−4.8 bps', 'A fuzzy RD divides the outcome jump by the treatment jump: −12/(0.70 − 0.30) = −30 bps, the effect for bonds whose inclusion the cutoff changes. −12 bps is the reduced-form jump, which understates the effect because only 40% of bonds switch status, and −4.8 bps multiplies by 0.4 instead of dividing.'),
            ('A study fits a sixth-order polynomial on each side of a cutoff over the full range of the running variable and reports a large jump. What is the main objection of Gelman and Imbens to this practice?', 'Distant points get large weights that change sign in the fit at the cutoff', 'Sixth-order polynomial terms are so collinear the jump has no unique estimate', 'High-order fits shrink the estimated jump toward zero as the sample grows', "The estimate at the cutoff is a weighted average of all outcomes, and high-order global fits put large weights that change sign on observations far from the cutoff, which makes the estimate noisy, sensitive to the degree and poorly covered by its intervals. Collinear powers make the coefficients unstable but still give a unique fit, and the error has no fixed direction: in this lesson's quartic it overstated the jump."),
        ],
        "references": [
            ('Hahn, Todd and van der Klaauw 2001 · Identification and estimation of treatment effects with a regression-discontinuity design', 'https://doi.org/10.1111/1468-0262.00183'),
            ('Calonico, Cattaneo and Titiunik 2014 · Robust nonparametric confidence intervals for regression-discontinuity designs', 'https://doi.org/10.3982/ECTA11757'),
            ('McCrary 2008 · Manipulation of the running variable in the regression discontinuity design: a density test', 'https://doi.org/10.1016/j.jeconom.2007.05.005'),
            ('Gelman and Imbens 2019 · Why high-order polynomials should not be used in regression discontinuity designs', 'https://doi.org/10.1080/07350015.2017.1366909'),
        ],
        "terms": [
            ('Running variable', 'The score that determines treatment by crossing a cutoff. Its values near the cutoff define the comparison, so units must not be able to sort precisely around the threshold.'),
            ('Continuity assumption', 'The assumption that average potential outcomes change smoothly with the running variable at the cutoff, so that any jump in observed outcomes there is the treatment effect.'),
            ('Fuzzy regression discontinuity', 'A design in which crossing the cutoff changes the probability of treatment rather than fixing it. The effect is the outcome jump divided by the treatment jump, a local average effect for compliers at the cutoff.'),
        ],
    },
    {
        "id": '38.6',
        "part": 2,
        "title": 'Event studies done right: shared event dates and long-horizon returns',
        "objective": 'Correct an event-study test for cross-sectional correlation when events share a date, and explain why long-horizon cumulative and buy-and-hold abnormal returns, and the tests built on them, can mislead.',
        "principle": r"""Lesson 3.25 used the event-study regression to check pre-trends in a difference-in-differences design. This lesson takes the event study as a design in its own right, the workhorse for measuring how prices respond to announcements, and asks when its standard errors can be trusted.

**Abnormal returns.** For stock $i$ on day $t$ the abnormal return is the return minus a model of its expected return, most often the market model fitted over an estimation window that ends before the event: $AR_{it}=R_{it}-(\hat\alpha_i+\hat\beta_iR_{mt})$. Abnormal returns are averaged across stocks and cumulated over an event window. Brown and Warner (1985) examined by simulation how such methods and their test statistics behave with daily returns. The tests that break when event dates coincide are those that compute the standard error of the mean abnormal return as if the stocks were independent, whether from each stock's own residual variance or from the event-day cross-section.

**Why a shared date breaks independence.** When events fall on different dates, the abnormal returns of two stocks are measured on different days and are close to uncorrelated. When they fall on the same date, as with a regulation, an index change or a programme that covers many stocks at once, every abnormal return contains whatever hit the group that day beyond the model's market factor. Suppose each of $N$ abnormal returns has variance $\sigma^2$ and every pair has correlation $\rho$. Then
$$\operatorname{Var}\Big(\frac1N\sum_{i=1}^N AR_i\Big)=\frac{1}{N^2}\Big[N\sigma^2+N(N-1)\rho\,\sigma^2\Big]=\frac{\sigma^2}{N}\big[1+(N-1)\rho\big].$$
The naive standard error, $\sigma/\sqrt N$, is too small by the factor $\sqrt{1+(N-1)\rho}$. Because $\rho$ is multiplied by $N-1$, a correlation that looks negligible pair by pair becomes large for the average: with 25 stocks, $\rho=0.05$ more than doubles the variance. More stocks help far less than the naive formula promises, because the inflation grows with $N$ as the naive variance shrinks, and the variance of the mean never falls below $\rho\sigma^2$.

**Two adjustments.** If $\sigma$ comes from each stock's estimation-window residuals, divide the naive t-statistic by $\sqrt{1+(N-1)\bar\rho}$, with $\bar\rho$ the average pairwise correlation of those residuals. If instead the test standardizes each abnormal return and takes its standard deviation from the event-day cross-section, a second bias appears: correlated returns look less dispersed than they are, because the expected cross-sectional variance is $\sigma^2(1-\rho)$. Kolari and Pynnönen (2010) show that this test over-rejects even at small correlations when events cluster, and propose the adjusted statistic
$$t_{KP}=t\,\sqrt{\frac{1-\bar\rho}{1+(N-1)\bar\rho}} .$$
A third route avoids estimating $\bar\rho$: form the equal-weighted portfolio of the event stocks and take its standard error from the portfolio's own estimation-window time series, which builds the correlation in automatically, at the price of treating the whole sample as one observation.

**Long horizons.** Over months or years three further problems appear.
- **Summing against compounding.** The cumulative abnormal return (CAR) adds periodic abnormal returns; the buy-and-hold abnormal return (BHAR) compares compounded returns, $\prod_t(1+R_{it})-\prod_t(1+R_{bt})$, which is what an investor experiences. The two can differ by more than the effect being measured, because compounding penalizes volatility.
- **Skewness.** Long-horizon returns are right-skewed: a few large winners pull the mean above the median, and tests that assume normality misbehave.
- **The bad-model problem.** Over long horizons, small errors in expected returns accumulate. A benchmark that is off by 0.5% a month is off by about 18% over three years, larger than most effects a long-horizon study hopes to detect.

Kothari and Warner (1997) find that long-horizon tests are often misspecified, rejecting a true null far more often than their nominal level. Mitchell and Stafford (2000) argue that event-firm returns overlapping in calendar time are cross-correlated, so tests on average BHARs overstate significance, and favour calendar-time portfolios: each month, hold every stock with an event in the previous few years, regress the portfolio's excess return on factor returns, and read the average monthly abnormal return from the intercept, whose time-series standard error builds in the correlation.""",
        "case": r"""**Evidence.** Synthetic experiment: residual volatilities, correlations and returns are planted; the variance formula is a theoretical result, not an estimate.

The Nusa Exchange announces the liquidity programme on a single day, and Cedar Capital's desk asks whether the 25 stocks it will cover earned abnormal returns on the announcement. Market models fitted over an estimation window give each stock a residual standard deviation of 1.0% a day, and the 25 day-0 abnormal returns average 0.60%.

**Step 1: the naive test.** Treating the abnormal returns as independent, the standard error of their mean is 1.0/√25 = 0.2%, so t = 0.60/0.2 = 3.0, with a two-sided p-value of 0.0027.

**Step 2: correlation on a shared date.** The estimation-window residuals have an average pairwise correlation of 0.05. The variance of the mean is inflated by 1 + 24 × 0.05 = 2.2, the standard error becomes 0.2966%, and t falls to 2.0226, with a p-value of 0.0431. Because $\sigma$ comes from long estimation-window series, the normal critical value of 1.96 is the reference, and 2.0226 still clears it. A correlation of 0.056 would be enough to push t below 1.96.

**Step 3: the stress case.** If the stocks share a sector factor that the market model omits, a correlation of 0.2 is plausible. The inflation is then 5.8, the standard error 0.4817%, and t = 1.2457, with a p-value of 0.2129.

**Step 4: the cross-sectional version.** If the naive t of 3.0 had come instead from the event-day cross-sectional dispersion of standardized abnormal returns, the Kolari–Pynnönen factor applies: 3.0 × √(0.95/2.2) = 1.9714 at a correlation of 0.05, and 3.0 × √(0.8/5.8) = 1.1142 at 0.2. Both are lower than in Steps 2 and 3, because the cross-section also understates the dispersion. A standard deviation estimated from 25 event-day values calls for Student's t with 24 degrees of freedom, whose 5% critical value is 2.0639: the adjusted 1.9714 clears 1.96 but fails 2.0639, and a correlation of 0.043 is enough to push the adjusted statistic below 2.0639.

**Step 5: long horizons.** The desk follows one covered stock for four quarters after the announcement. Its returns are +30%, −20%, +25% and −10% against a benchmark of 3% a quarter. The CAR, the sum of the quarterly differences, is 25% − 12% = 13.0%. The BHAR is 1.3 × 0.8 × 1.25 × 0.9 − 1.03⁴ = 1.17 − 1.1255, or 4.45%: a buy-and-hold investor beat the benchmark by about a third of what the sum suggests. Across five stocks whose three-year BHARs are −40%, −30%, −20%, −10% and +150%, the mean is +10.0% while the median is −20.0%; one winner makes the average look like outperformance that four of the five stocks never delivered. And a benchmark that errs by 0.5% a month errs by 18.0% summed over 36 months, or 19.67% compounded.""",
        "workflow": r"""**Tools.** statsmodels fits the market models and the calendar-time regression; the correlation adjustment is a few lines of numpy and pandas (statsmodels 0.15, pandas 3.0). Here `est` holds estimation-window daily returns with one column per stock in `stocks` plus `mkt`, `event` holds the day-0 returns with the same labels, and `cal` holds a monthly calendar-time portfolio's excess return with factor returns:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

X = sm.add_constant(est["mkt"])
resid, ar, sigma = {}, {}, {}
for s in stocks:
    fit = sm.OLS(est[s], X).fit()
    resid[s] = fit.resid
    sigma[s] = np.sqrt(fit.scale)
    ar[s] = event[s] - (fit.params["const"] + fit.params["mkt"] * event["mkt"])
corr = pd.DataFrame(resid).corr().to_numpy()
n = len(stocks)
rho = (corr.sum() - n) / (n * (n - 1))                  # average off-diagonal correlation
sar = pd.Series(ar) / pd.Series(sigma)                  # standardized abnormal returns
t_cs = sar.mean() / (sar.std(ddof=1) / np.sqrt(n))      # cross-sectional test on the event day
t_kp = t_cs * np.sqrt((1 - rho) / (1 + (n - 1) * rho))  # Kolari-Pynnonen adjustment

ct = sm.OLS(cal["port"], sm.add_constant(cal[["mkt_rf", "smb", "hml"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 3})
print(ct.params["const"], ct.tvalues["const"])          # monthly abnormal return and its t-statistic
```

**Diagnostics.**
- Estimate the residual correlation from the estimation window and report it, even when it looks small; multiply it by $N-1$ before calling it negligible.
- Check that the market index does not itself contain the event. If the event stocks are a large share of the index, the market return absorbs part of the effect and the abnormal returns understate it.
- Pin down the event time. A programme announced after the close belongs to the next trading day.
- Add a rank or sign test, which does not lean on normality, and compare it with the parametric result.
- For long horizons, report BHARs and calendar-time intercepts side by side, state the benchmark, and show the median as well as the mean.

**When the model fails.** The planted announcement shows how a significant result can be an artefact of independence. The naive t of 3.0 has a p-value of 0.0027; at a residual correlation of 0.2, the same data give t = 1.2457 and a p-value of 0.2129, which is weak evidence at best. The critical correlation is small: at 0.056 the t-statistic falls below 1.96. Nothing in the 25 day-0 abnormal returns reveals the correlation, because a single date contains one draw of the common shock; it has to be estimated from the estimation window, and on a day of market stress the true correlation can exceed that estimate. The long-horizon numbers fail in another way: a CAR of 13.0% against a BHAR of 4.45% for the same stock, and a mean BHAR of +10.0% when the median stock trailed its benchmark by 20.0 points, are both correct arithmetic answering different questions. A report that gives only the favourable one is wrong in effect, if not in calculation.

**What to report.** The event date and how it was timed; the expected-return model and the estimation window; the average residual correlation with the adjusted test statistic; nonparametric tests; for long horizons, BHARs with medians and calendar-time intercepts; and the benchmark used.""",
        "formula": '\\operatorname{Var}\\Big(\\overline{AR}\\Big)=\\frac{\\sigma^2}{N}\\big[1+(N-1)\\rho\\big],\\qquad t_{KP}=t\\sqrt{\\frac{1-\\bar\\rho}{1+(N-1)\\bar\\rho}},\\qquad BHAR=\\prod_t(1+R_{it})-\\prod_t(1+R_{bt})',
        "language": 'python',
        "code": r"""from math import sqrt, exp, log

# 25 fictional stocks share one announcement day (synthetic).
n = 25
sigma = 1.0          # residual standard deviation of each daily abnormal return, percent
mean_ar = 0.60       # mean day-0 abnormal return, percent
t_crit_24 = 2.063899 # 97.5% quantile of Student's t with 24 degrees of freedom

def phi(v):
    sign = 1.0
    t0 = v
    if t0 < 0:
        sign = -1.0
        t0 = -t0
    t = 1.0 / (1.0 + 0.2316419 * t0)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * t0 * t0) * poly)

def p_two(t):
    return 2 * (1 - phi(abs(t)))

se0 = sigma / sqrt(n)
t_naive = mean_ar / se0
print("Naive standard error (percent):", round(se0, 4))
print("Naive t-statistic:", round(t_naive, 4))
print("Naive two-sided p-value:", round(p_two(t_naive), 4))
print("Student t critical value, 24 df:", round(t_crit_24, 4))

for rho in [0.05, 0.2]:
    infl = 1 + (n - 1) * rho
    t_adj = t_naive / sqrt(infl)
    print(f"Variance inflation, rho = {rho}:", round(infl, 4))
    print(f"Adjusted standard error, rho = {rho} (percent):", round(se0 * sqrt(infl), 4))
    print(f"Adjusted t, rho = {rho}:", round(t_adj, 4))
    print(f"Adjusted two-sided p, rho = {rho}:", round(p_two(t_adj), 4))
    print(f"Kolari-Pynnonen t, rho = {rho}:", round(t_naive * sqrt((1 - rho) / infl), 4))

# The correlation at which t falls to each critical value.
print("Critical correlation for 1.96:", round(((t_naive / 1.959964) ** 2 - 1) / (n - 1), 3))
tc2 = t_crit_24 * t_crit_24
print("Critical correlation, cross-sectional test at t(24):", round((t_naive * t_naive - tc2) / (t_naive * t_naive + (n - 1) * tc2), 3))

# Long horizon: one stock, four quarters, against a 3% quarterly benchmark.
stock = [0.30, -0.20, 0.25, -0.10]
bench = [0.03, 0.03, 0.03, 0.03]
growth_s = 1.0
growth_b = 1.0
for k in range(4):
    growth_s = growth_s * (1 + stock[k])
    growth_b = growth_b * (1 + bench[k])
print("CAR (percent):", round(100 * (sum(stock) - sum(bench)), 2))
print("Compounded stock growth:", round(growth_s, 4))
print("Compounded benchmark growth:", round(growth_b, 4))
print("BHAR (percent):", round(100 * (growth_s - growth_b), 2))

# Skewness: five three-year BHARs, listed in ascending order.
bhars = [-0.40, -0.30, -0.20, -0.10, 1.50]
print("Mean three-year BHAR (percent):", round(100 * sum(bhars) / 5, 2))
print("Median three-year BHAR (percent):", round(100 * bhars[2], 2))

# A benchmark error of 0.5% a month over 36 months.
print("Benchmark error summed over 36 months (percent):", round(100 * 36 * 0.005, 2))
print("Benchmark error compounded over 36 months (percent):", round(100 * (exp(36 * log(1.005)) - 1), 2))""",
        "expected": None,
        "task": 'A second announcement covers 36 stocks. Each has a residual standard deviation of 1.5% a day, and their mean day-0 abnormal return is 0.80%. Compute the naive standard error, t-statistic and two-sided p-value; then the adjusted t and p-value, and the Kolari–Pynnönen statistic, at average residual correlations of 0.03 and 0.10; and the correlation at which t falls to 1.96. Then a covered stock returns +20%, −15%, +20% and −15% over four quarters against a 1% quarterly benchmark: compute its CAR and BHAR. Interpret: which test statistic would you report for the announcement, and what does the long-horizon pair say about using sums of returns?',
        "solution": 'The naive standard error is 1.5/√36 = 0.25%, so t = 0.80/0.25 = 3.2 with a two-sided p-value of 0.0014. At a correlation of 0.03 the variance inflation is 1 + 35 × 0.03 = 2.05, so t = 3.2/√2.05 = 2.235 (p = 0.0254) and the Kolari–Pynnönen statistic is 3.2 × √(0.97/2.05) = 2.201. At 0.10 the inflation is 4.5, so t = 3.2/√4.5 = 1.508 (p = 0.1314) and the Kolari–Pynnönen statistic is 3.2 × √(0.9/4.5) = 1.431. The correlation at which t reaches 1.96 is ((3.2/1.959964)² − 1)/35 = 0.048. Long horizon: the CAR is (0.20 − 0.15 + 0.20 − 0.15) − 4 × 0.01 = 6.0%, but the BHAR is (1.2 × 0.85)² − 1.01⁴ = 1.0404 − 1.0406 = −0.02%: the stock merely kept pace with the benchmark, and the sum invents a 6-point gain out of volatility. Interpretation: report the adjusted statistic with the estimated correlation, and since the conclusion flips between correlations of 0.03 and 0.10, present it as fragile; if the test uses the event-day cross-section, report the Kolari–Pynnönen version. Sums of returns are unsuitable for long horizons; report BHARs and calendar-time intercepts.',
        "questions": [
            ('Twenty stocks share an event date. Each has a residual standard deviation of 2.0%, their mean abnormal return is 1.0%, and the average pairwise residual correlation is 0.10. What are the naive and the correlation-adjusted t-statistics?', '2.24 naive; 1.31 adjusted', '2.24 naive; 2.24 adjusted', '2.24 naive; 0.77 adjusted', 'The naive standard error is 2.0/√20 = 0.447%, so t = 1.0/0.447 = 2.24. The variance inflation is 1 + 19 × 0.10 = 2.9, so the adjusted t is 2.24/√2.9 = 1.31. Dividing by 2.9 itself gives 0.77, which confuses the variance factor with the standard-error factor, and leaving t unchanged ignores the shared date.'),
            ('Why does a calendar-time portfolio regression handle cross-sectional dependence that a test on the average buy-and-hold abnormal return of event firms does not?', "Its standard error comes from the time series of one portfolio's returns", 'It weights each firm by its market value, which removes all of the correlation', 'It uses raw returns instead of abnormal returns, which are uncorrelated', "The calendar-time approach forms one portfolio per month and estimates the intercept's standard error from that portfolio's time series, so any correlation among the firms in it is already in the portfolio's variance. Value weighting changes the weights, not the dependence, and the regression uses excess returns against factors, which are not uncorrelated across firms."),
            ("After an event, a firm's monthly returns are +10%, −10%, +10% and −10%, and its benchmark returns 0% each month. What are its CAR and BHAR over the four months?", 'CAR 0.00%; BHAR −1.99%', 'CAR 0.00%; BHAR 0.00%', 'CAR −1.99%; BHAR 0.00%', 'The CAR sums the monthly abnormal returns: 0.10 − 0.10 + 0.10 − 0.10 = 0. The BHAR compounds: (1.1 × 0.9)² − 1 = 0.9801 − 1 = −1.99%. Compounding penalizes volatility, so an investor lost money even though the sum is zero; the other options either ignore compounding or swap the two measures.'),
            ('An event-day test that takes its standard deviation from the cross-section of 41 standardized abnormal returns gives t = 4.0. The average residual correlation is 0.10. What is the Kolari–Pynnönen-adjusted statistic?', '1.70', '1.79', '3.79', 'The adjustment multiplies by √((1 − 0.10)/(1 + 40 × 0.10)) = √(0.9/5) = 0.424, giving 4.0 × 0.424 = 1.70. Dividing only by √5 gives 1.79, which omits the (1 − ρ) factor that corrects the understated cross-sectional dispersion, and 4.0 × √0.9 = 3.79 keeps that factor but drops the variance inflation.'),
        ],
        "references": [
            ('Brown and Warner 1985 · Using daily stock returns', 'https://doi.org/10.1016/0304-405X(85)90042-X'),
            ('Kolari and Pynnönen 2010 · Event study testing with cross-sectional correlation of abnormal returns', 'https://doi.org/10.1093/rfs/hhq072'),
            ('Kothari and Warner 1997 · Measuring long-horizon security price performance', 'https://doi.org/10.1016/S0304-405X(96)00899-9'),
            ('Mitchell and Stafford 2000 · Managerial decisions and long-term stock price performance', 'https://doi.org/10.1086/209645'),
        ],
        "terms": [
            ('Event-date clustering', "Several events falling on the same calendar date, so that their abnormal returns share that day's common shocks and are correlated. Tests that assume independence then overstate significance."),
            ('Buy-and-hold abnormal return', 'The compounded return of a stock over a horizon minus the compounded return of its benchmark. It measures what an investor experienced, unlike a sum of periodic abnormal returns.'),
            ('Calendar-time portfolio', 'A portfolio rebuilt each period from all firms with a recent event, whose excess return is regressed on factor returns. The intercept estimates the average abnormal return with a standard error that reflects cross-firm correlation.'),
        ],
    },
    {
        "id": '38.7',
        "part": 2,
        "title": 'Heterogeneous effects with double/debiased machine learning and causal forests',
        "objective": 'Estimate a treatment effect with a Neyman-orthogonal, cross-fitted score, say which weighted average of heterogeneous effects it targets, and recognize when estimated propensities of 0 or 1 make the estimate unreliable.',
        "principle": r"""Lesson 38.1 adjusted for one discrete confounder by stratifying. Real adjustment sets are larger: size, volatility, price level, sector, ownership and their interactions. Machine learning can fit $E[Y\mid X]$ and $P(D=1\mid X)$ flexibly, but plugging a regularized learner straight into a treatment-effect formula biases the estimate, because regularization and overfitting errors pass through to first order. Double/debiased machine learning (DML) of Chernozhukov et al. (2018) removes that first-order dependence.

**The partially linear model.** Write $Y=\theta D+g(X)+U$ with $E[U\mid X,D]=0$, and $D=m(X)+V$ with $E[V\mid X]=0$, so $m(x)$ is the propensity score when $D$ is binary. Let $\ell(X)=E[Y\mid X]=\theta m(X)+g(X)$. Subtracting gives $Y-\ell(X)=\theta\,(D-m(X))+U$, a regression of an outcome residual on a treatment residual, the Frisch–Waugh–Lovell logic of Lesson 3.1 with unknown functions in place of linear projections. The estimating equation is
$$E\big[\psi\big]=0,\qquad \psi=\big(Y-\ell(X)-\theta\,(D-m(X))\big)\big(D-m(X)\big),\qquad \hat\theta=\frac{\sum_i\tilde v_i\tilde y_i}{\sum_i\tilde v_i^{2}},$$
where $\tilde v=D-\hat m(X)$ and $\tilde y=Y-\hat\ell(X)$.

**Why the score is orthogonal.** Perturb the nuisances to $\ell+\delta_\ell$ and $m+\delta_m$. The expected score becomes
$$E\big[(U-\delta_\ell+\theta\delta_m)(V-\delta_m)\big]=E[\delta_\ell\,\delta_m]-\theta\,E[\delta_m^2],$$
because $U$ is uncorrelated with any function of $(X,D)$ and $V$ with any function of $X$. Every term left is a product of two estimation errors. This is Neyman orthogonality: first-order errors in the nuisances do not move the estimate, so learners that converge more slowly than $n^{-1/2}$, for instance faster than $n^{-1/4}$ each, still leave $\hat\theta$ root-$n$ consistent and asymptotically normal.

**Why cross-fitting.** Orthogonality handles slow convergence, not overfitting. A learner fitted on the same observations it residualizes can memorize them; at the extreme, a learner that reproduces every outcome sets $\tilde y_i=0$ and $\hat\theta=0$. Cross-fitting splits the sample into $K$ folds, fits the nuisances on the other folds, computes residuals on the held-out fold, and pools the scores.

**What $\theta$ targets when effects differ.** If the effect varies, $Y=\tau(X)D+g(X)+U$, the same algebra gives
$$\theta_{PLR}=\frac{E\big[\operatorname{Var}(D\mid X)\,\tau(X)\big]}{E\big[\operatorname{Var}(D\mid X)\big]},\qquad \operatorname{Var}(D\mid X)=m(X)\big(1-m(X)\big),$$
a variance-weighted average of conditional effects that puts most weight where treatment is closest to a coin flip. It equals the ATE when the effect is constant, when the propensity is constant (as under simple randomization), or by coincidence, as in the case below. For the ATE itself, the interactive model of the same paper uses the doubly robust score
$$\psi_{ATE}=g(1,X)-g(0,X)+\frac{D\,(Y-g(1,X))}{m(X)}-\frac{(1-D)\,(Y-g(0,X))}{1-m(X)}-\theta,$$
which is also orthogonal but divides by $m(X)$ and by $\,1-m(X)$. Overlap, which Lesson 38.1 asked you to check, is now a numerical requirement.

**Heterogeneous effects with causal forests.** The conditional effect $\tau(x)$ is the target of causal trees and forests. Athey and Imbens (2016) build trees whose splitting criterion targets the fit of estimated treatment effects and accounts for honest estimation, and they make the trees **honest**: one subsample chooses the splits and another estimates the effect in each leaf, so the leaf estimates are not fitted to the noise that chose them. Wager and Athey (2018) average many honest trees grown on subsamples and show that the resulting causal forest is consistent and asymptotically normal, so pointwise confidence intervals for $\tau(x)$ are available. Athey, Tibshirani and Wager (2019) generalize the idea: a forest supplies adaptive weights for solving local moment equations, of which conditional effects are one case. Forests estimate heterogeneity; any summary of it, such as an average over a group, should be defined before you look at the estimates.""",
        "case": r"""**Evidence.** Synthetic experiment: 24 stocks with planted effects, planted propensities and listed noise; the worksheet uses bin means as its nuisance learner, not a forest.

Cedar Capital's desk sorts 24 stocks into four size bins of six, from the largest (bin 0) to the smallest (bin 3). Untreated spreads rise with smallness, 10 + (0, 2, 7, 15) bps by bin, plus listed noise. Small stocks join the programme more often, 1, 2, 4 and 5 of six by bin, and gain more: the effect is −1 bp in bins 0 and 1 and −4 bps in bins 2 and 3. So the ATE is −2.5 bps, and the ATT, weighted toward the small stocks that joined, is −3.25 bps.

**Step 1: the naive comparison.** Joiners average 15.6833 bps and non-joiners 13.0833 bps, a difference of +2.6 bps. The sign is wrong because joiners are mostly small stocks with wide spreads.

**Step 2: what the partially linear model targets.** The bin propensities are 1/6, 2/6, 4/6 and 5/6, so the treatment variances are 5/36, 8/36, 8/36 and 5/36, and the normalized weights are 0.1923, 0.3077, 0.3077 and 0.1923. The target is 0.1923 × (−1) + 0.3077 × (−1) + 0.3077 × (−4) + 0.1923 × (−4) = −2.5 bps. It equals the ATE here only because the design is symmetric: the liquid half and the illiquid half carry equal treatment variance.

**Step 3: cross-fitting.** Stocks at even positions form one fold and odd positions the other. Each stock's nuisances are the bin means of $D$ and $Y$ in the other fold. For bin 3's even-fold stocks, all three odd-fold bin-3 stocks are treated, so their estimated propensity is exactly 1. The pooled score gives $\hat\theta$ = −2.469 bps. The two folds alone give −2.9 and −2.0375 bps; each has a residual sum of squares of 2.6667, so the pooled estimate is their average.

**Step 4: effects by group.** Restricting the same residuals to bins 0 and 1 gives −1.025 bps and to bins 2 and 3 gives −3.9125 bps, against true effects of −1 and −4. The groups were fixed before estimation, so no group was chosen by looking at the outcomes used to estimate its effect. That serves the purpose honesty serves in causal forests, where one subsample builds the partition and another estimates the leaf effects.

**Step 5: without cross-fitting.** With nuisances fitted on the full sample, the bin means are coarse enough not to overfit, and the estimate is −2.4731 bps, close to the cross-fitted one. A learner that memorized each outcome would leave every outcome residual at zero and return 0.0 bps, which is why cross-fitting is the default.""",
        "workflow": r"""**Tools.** DoubleML implements the partially linear and interactive models with cross-fitting, and econml's `CausalForestDML` combines DML residualization with an honest causal forest for $\tau(x)$ (DoubleML 0.11, econml 0.17, scikit-learn 1.9; `df` holds the spread `y`, the treatment `d` and the covariates):

```python
import doubleml as dml
from econml.dml import CausalForestDML
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

data = dml.DoubleMLData(df, y_col="y", d_cols="d", x_cols=["size", "vol", "price"])
plr = dml.DoubleMLPLR(data, ml_l=RandomForestRegressor(n_estimators=300, min_samples_leaf=5),
                      ml_m=RandomForestClassifier(n_estimators=300, min_samples_leaf=5), n_folds=5)
plr.fit()
print(plr.summary)                                       # theta: the variance-weighted effect
irm = dml.DoubleMLIRM(data, ml_g=RandomForestRegressor(n_estimators=300, min_samples_leaf=5),
                      ml_m=RandomForestClassifier(n_estimators=300, min_samples_leaf=5), n_folds=5, score="ATE")
irm.fit()
print(irm.summary)                                       # the ATE, from the doubly robust score

X = df[["size", "vol", "price"]].to_numpy()
cf = CausalForestDML(model_y=RandomForestRegressor(min_samples_leaf=5),
                     model_t=RandomForestClassifier(min_samples_leaf=5),
                     discrete_treatment=True, n_estimators=500, min_samples_leaf=10,
                     honest=True, cv=5, random_state=0)
cf.fit(df["y"].to_numpy(), df["d"].to_numpy(), X=X)
cate = cf.effect(X)                                      # one effect per stock
lo, hi = cf.effect_interval(X, alpha=0.05)
print(cf.ate(X), cf.ate_interval(X, alpha=0.05))
```

Report both `plr` and `irm`: when they differ, the difference mixes the gap between the variance-weighted target and the ATE with sampling and nuisance-estimation error, so read it with both standard errors in view.

**Diagnostics.**
- Plot the cross-fitted propensities by fold. Values near 0 or 1 mean there is no comparison for those stocks; trim them and say how the estimand changed.
- Repeat cross-fitting with several random fold splits and report the spread of estimates; DoubleML's `n_rep` argument does this.
- Compare learners for the nuisances, from a linear model to a forest. A causal conclusion that depends on the learner is a modelling conclusion.
- Test heterogeneity against groups defined in advance, not against the leaves a forest happens to produce.
- Remember what the method does not fix. DML and causal forests assume unconfoundedness given $X$; they make adjustment flexible, not valid.

**When the model fails.** Two failures are visible in these 24 stocks. The naive comparison reports +2.6 bps for a programme whose ATE is −2.5. And six stocks receive an estimated propensity of exactly 0 or 1 in their fold: the three bin-0 stocks in the odd fold, because none of the even-fold bin-0 stocks joined, and the three bin-3 stocks in the even fold, because all of the odd-fold bin-3 stocks did. In bin 3's even fold, the treatment residuals are −1.0 for stock 18, the one non-joiner, and 0.0 for the two joiners, stocks 20 and 22, so that cell's contribution to $\hat\theta$ rests on a single untreated stock; in bin 0's odd fold, stock 5 alone, with residual 1.0, carries the contrast. The partialling-out estimator still returns a number, −2.469 bps, and nothing in its output flags that four of those six stocks contribute nothing while the other two carry their cells alone. Written out, the doubly robust ATE score would divide by one minus the propensity, which is 0 for bin 3, and by the propensity itself, 0 for bin 0. Software does not stop there: DoubleML's IRM clips estimated propensities to [0.01, 0.99] by default and warns only when a prediction is numerically 0 or 1, so it returns a finite ATE that leans on weights of up to 100. Inspect the propensity distribution and trim or merge cells yourself. The honest responses are to merge bins, trim the stocks without overlap and report the narrower population, or collect data where treatment varies.

**What to report.** The estimand (variance-weighted $\theta$, ATE, or conditional effects for groups defined in advance); the nuisance learners and how they were tuned; the fold scheme and the spread across repeated splits; the distribution of estimated propensities and any trimming; and the covariates assumed to make treatment as good as random.""",
        "formula": '\\hat\\theta=\\frac{\\sum_i\\big(D_i-\\hat m(X_i)\\big)\\big(Y_i-\\hat\\ell(X_i)\\big)}{\\sum_i\\big(D_i-\\hat m(X_i)\\big)^2},\\qquad \\theta_{PLR}=\\frac{E\\big[m(X)(1-m(X))\\,\\tau(X)\\big]}{E\\big[m(X)(1-m(X))\\big]}',
        "language": 'python',
        "code": r"""import numpy as np

# 24 fictional stocks in four size bins (0 = largest ... 3 = smallest), six per bin (synthetic).
idx = np.array(range(24))
xb = np.array([0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3])
d = np.array([0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1]) * 1.0
noise = np.array([0.1, -0.2, 0.2, -0.1, 0.0, 0.1, -0.1, 0.2, 0.0, -0.2, 0.1, 0.0,
                  0.2, -0.1, 0.1, -0.2, 0.0, 0.1, 0.0, 0.1, -0.1, 0.2, -0.2, 0.0])
even = np.array([1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0])
base = np.where(xb == 1, 2.0, 0.0) + np.where(xb == 2, 7.0, 0.0) + np.where(xb == 3, 15.0, 0.0)
tau = np.where(xb >= 2, -4.0, -1.0)
y = 10.0 + base + tau * d + noise

def avg(v, mask):
    return sum(v * mask) / sum(mask)

print("ATE (bps):", round(np.mean(tau), 4))
print("ATT (bps):", round(avg(tau, d), 4))
print("Mean spread of joiners (bps):", round(avg(y, d), 4))
print("Mean spread of non-joiners (bps):", round(avg(y, 1 - d), 4))
print("Naive difference (bps):", round(avg(y, d) - avg(y, 1 - d), 4))

# Population target of the partially linear model: treatment-variance weights by bin.
wsum = 0.0
target = 0.0
for b in range(4):
    inbin = np.where(xb == b, 1.0, 0.0)
    p = avg(d, inbin)
    wsum += p * (1 - p)
    target += p * (1 - p) * avg(tau, inbin)
print("Variance weight, bins 0 and 3:", round((1 / 6) * (5 / 6) / wsum, 4))
print("Variance weight, bins 1 and 2:", round((2 / 6) * (4 / 6) / wsum, 4))
print("Variance-weighted target (bps):", round(target / wsum, 4))

def cross_fit(v):
    # Each stock gets the mean of v among stocks in its bin and in the other fold.
    out = idx * 0.0
    for b in range(4):
        for f in range(2):
            own = np.where(xb == b, 1.0, 0.0) * np.where(even == f, 1.0, 0.0)
            other = np.where(xb == b, 1.0, 0.0) * np.where(even == 1 - f, 1.0, 0.0)
            out = out + own * (sum(v * other) / sum(other))
    return out

m_hat = cross_fit(d)
l_hat = cross_fit(y)
v = d - m_hat
yt = y - l_hat
theta = sum(v * yt) / sum(v * v)
print("Cross-fitted estimate (bps):", round(theta, 3))
print("Even-fold estimate (bps):", round(sum(even * v * yt) / sum(even * v * v), 4))
print("Odd-fold estimate (bps):", round(sum((1 - even) * v * yt) / sum((1 - even) * v * v), 4))
print("Even-fold residual sum of squares:", round(sum(even * v * v), 4))
lo = np.where(xb < 2, 1.0, 0.0)
print("Estimate, bins 0-1 (bps):", round(sum(lo * v * yt) / sum(lo * v * v), 4))
print("Estimate, bins 2-3 (bps):", round(sum((1 - lo) * v * yt) / sum((1 - lo) * v * v), 4))

# Without cross-fitting: full-sample bin means.
m_in = idx * 0.0
l_in = idx * 0.0
for b in range(4):
    inbin = np.where(xb == b, 1.0, 0.0)
    m_in = m_in + inbin * avg(d, inbin)
    l_in = l_in + inbin * avg(y, inbin)
print("Full-sample nuisance estimate (bps):", round(sum((d - m_in) * (y - l_in)) / sum((d - m_in) * (d - m_in)), 4))
print("Estimate with a learner that memorizes outcomes (bps):", round(sum(v * (y - y)) / sum(v * v), 4))

# Overlap inside the folds.
print("Stocks with fold propensity 0 or 1:", sum(np.where(m_hat == 0, 1, 0) + np.where(m_hat == 1, 1, 0)))
print("Fold propensity of stock 18:", round(m_hat[18], 4))
print("Fold propensity of stock 1:", round(m_hat[1], 4))
print("Treatment residual of stock 18:", round(v[18], 4))
print("Treatment residual of stock 20:", round(v[20], 4))
print("Treatment residual of stock 5:", round(v[5], 4))""",
        "expected": None,
        "task": 'Keep the 24 stocks, the treatment pattern, the noise and the folds, but change the effects to −1 bp in bins 0, 1 and 2 and −4 bps in bin 3 only. Compute the ATE, the ATT, the naive difference, the variance-weighted target of the partially linear model, the cross-fitted estimate, the fold estimates, the estimates for bins 0–1 and bins 2–3, and the full-sample nuisance estimate. Explain which of the population quantities the cross-fitted estimate is designed to recover, why in this draw it lands closer to the ATE, and what you would report to someone who asked what would happen if every stock joined rather than none.',
        "solution": "The ATE is (−1 − 1 − 1 − 4)/4 = −1.75 bps; the ATT weights the 1, 2, 4 and 5 joiners by bin, (1 + 2 + 4) × (−1)/12 + 5 × (−4)/12 = −2.25 bps. The naive difference is +3.6 bps, again the wrong sign. The variance weights are unchanged (0.1923, 0.3077, 0.3077, 0.1923), so the target is 0.1923 × (−1) + 0.3077 × (−1) + 0.3077 × (−1) + 0.1923 × (−4) = −1.5769 bps, between the liquid bins' −1 and the ATE, because bin 3, the only bin with a large effect, has a treatment variance of only 5/36. The cross-fitted estimate is −1.719 bps (folds: −2.15 and −1.2875, each with residual sum of squares 2.6667); by group, bins 0–1 give −1.025 and bins 2–3 give −2.4125 bps. The full-sample nuisance estimate is −1.55 bps, close to the target. The cross-fitted estimator is designed to recover the variance-weighted −1.5769, not the ATE. In this draw it lands at −1.719 because with three stocks per bin and fold the estimated propensities (including exact 0s and 1s) differ from the true ones, which changes the effective weights; agreement with the ATE is an accident of the draw. Someone asking what happens if every stock joins rather than none wants the ATE, while the gain from extending the programme to the 12 stocks not yet in it is the ATU, (5 + 4 + 2) × (−1)/12 + 1 × (−4)/12 = −1.25 bps; the honest report gives a doubly robust ATE estimate after merging or trimming the bins without overlap, the group estimates, and the statement that 24 stocks cannot pin down the bin-3 effect precisely.",
        "questions": [
            ('After cross-fitting, four stocks have treatment residuals 0.5, −0.5, 0.5 and −0.5 and outcome residuals −2, 1, −1 and 2 bps. What is the partialling-out estimate of the effect?', '−3.0 bps', '−0.75 bps', '−1.5 bps', 'The estimate is Σ ṽỹ / Σ ṽ². Σ ṽỹ = 0.5 × (−2) − 0.5 × 1 + 0.5 × (−1) − 0.5 × 2 = −3 and Σ ṽ² = 4 × 0.25 = 1, so the estimate is −3.0 bps. −0.75 divides by the number of stocks instead of Σ ṽ², and −1.5 divides by Σ |ṽ| = 2.'),
            ('Why does double/debiased machine learning fit the nuisance functions on one fold and compute the residuals on another?', 'So overfitting of the nuisance learners does not leak into the residuals', 'So the treatment effect is allowed to differ between the two sample folds', 'So every estimated propensity score stays strictly inside the unit interval', "A learner evaluated on the data it was fitted to can memorize them, shrinking the outcome residuals and biasing the estimate toward zero; a propensity learner that memorizes D shrinks the treatment residuals instead and can inflate or destabilize the estimate. Cross-fitting evaluates every residual out of sample. It does not model fold-specific effects, and it does not guarantee interior propensities: this lesson's folds produce estimated propensities of exactly 0 and 1."),
            ('Two equal-sized groups of stocks: in group A the propensity to join is 0.5 and the effect is −2 bps; in group B the propensity is 0.9 and the effect is −6 bps. What does the partially linear θ converge to, and what is the ATE?', 'θ −3.06 bps; ATE −4.00 bps', 'θ −4.00 bps; ATE −4.00 bps', 'θ −4.57 bps; ATE −4.00 bps', 'The weights are the treatment variances, 0.5 × 0.5 = 0.25 and 0.9 × 0.1 = 0.09, so θ = (0.25 × (−2) + 0.09 × (−6))/0.34 = −3.06 bps, while the ATE is (−2 − 6)/2 = −4.00. −4.57 is the ATT, which weights by treated shares 0.25 and 0.45; the partially linear model weights where treatment is closest to a coin flip.'),
            ('In one cross-fitting fold, a group of stocks receives an estimated propensity of exactly 1. What happens to the doubly robust ATE score and to the partialling-out estimator?', 'The unclipped ATE score divides by zero; partialling-out runs but hides the gap', 'Partialling-out divides by zero; the ATE score still runs because it reweights', "Both run as usual, since the other fold's propensities cover that group of stocks", "The doubly robust score contains (1 − D)(Y − g(0, X))/(1 − m(X)), which is undefined when the estimated propensity is 1; software such as DoubleML clips the propensity to 0.99 and returns a finite number that leans on weights near 100. Partialling-out has no such division: the treated stocks in the group get residual 0 and drop out, so it returns a number while silently using only the untreated stocks in that group, which is an overlap failure it does not report. The other fold's propensities belong to different stocks, so they do not restore the missing comparison."),
        ],
        "references": [
            ('Chernozhukov et al. 2018 · Double/debiased machine learning for treatment and structural parameters', 'https://doi.org/10.1111/ectj.12097'),
            ('Athey and Imbens 2016 · Recursive partitioning for heterogeneous causal effects', 'https://doi.org/10.1073/pnas.1510489113'),
            ('Wager and Athey 2018 · Estimation and inference of heterogeneous treatment effects using random forests', 'https://doi.org/10.1080/01621459.2017.1319839'),
            ('Athey, Tibshirani and Wager 2019 · Generalized random forests', 'https://doi.org/10.1214/18-AOS1709'),
        ],
        "terms": [
            ('Neyman orthogonality', 'A property of an estimating equation: small errors in the nuisance functions change its expectation only at second order. It lets flexible learners estimate the nuisances without biasing the target parameter to first order.'),
            ('Cross-fitting', 'Fitting the nuisance models on some folds and computing residuals on the held-out fold, then rotating, so that no observation is residualized by a model trained on it.'),
            ('Honest tree', 'A tree in which one subsample chooses the splits and a different subsample estimates the effect in each leaf, so that leaf estimates are not fitted to the noise that chose the splits.'),
        ],
    },
    {
        "id": '38.8',
        "part": 2,
        "title": 'Sensitivity analysis and falsification: placebos, robustness values and bounds',
        "objective": 'Test the implications of an identifying assumption with placebos, measure how strong an omitted confounder would have to be to overturn an estimate, and bound an effect when attrition is selective.',
        "principle": r"""Every design in this course rests on an assumption the data cannot confirm: unconfoundedness (38.1, 38.7), exclusion and monotonicity (38.2), parallel trends (38.3), a clean donor pool (38.4), continuity (38.5) or independence across events (38.6). There are two honest responses. Falsification tests implications that must hold if the assumption is true. Sensitivity analysis asks how wrong the assumption would have to be to overturn the conclusion. Neither proves identification; together they show how much weight a conclusion can bear.

**Placebos.** A placebo is a test whose true answer is known to be zero if the design is valid:
- a **placebo outcome** the programme cannot affect, such as spreads measured before it existed, or spreads in a market it does not touch;
- a **placebo date**, the same estimator run as if the programme had started a year earlier;
- **pre-trends**, the leads of an event study, which should be zero under parallel trends and no anticipation.

A non-zero placebo is evidence against the design. A placebo that passes is weak evidence for it, and only as strong as the test's power: a test that could not have detected a violation large enough to matter has said almost nothing.

**How strong must a confounder be?** Cinelli and Hazlett (2020) rewrite omitted-variable bias in terms of two partial $R^2$ values: $R^2_{Y\sim Z\mid D,X}$, the share of the outcome's residual variance an omitted confounder $Z$ would explain, and $R^2_{D\sim Z\mid X}$, the share of the treatment's residual variance it would explain. Then
$$|\text{bias}|=\text{se}(\hat\tau)\,\sqrt{\text{df}}\,\sqrt{\frac{R^2_{Y\sim Z\mid D,X}\;R^2_{D\sim Z\mid X}}{1-R^2_{D\sim Z\mid X}}} .$$
Two summaries follow from a regression's t-statistic and residual degrees of freedom alone. The treatment's own partial $R^2$, $t^2/(t^2+\text{df})$, is how much of the treatment's residual variance a confounder that explained all of the outcome's residual variance would have to explain to remove the estimate. The **robustness value** sets both partial $R^2$ values equal and solves for the strength that brings the estimate to zero:
$$RV=\tfrac12\Big(\sqrt{f^4+4f^2}-f^2\Big),\qquad f=\frac{|t|}{\sqrt{\text{df}}} .$$
Replacing $f$ by $f-t^{*}_{\text{df}-1}/\sqrt{\text{df}-1}$, with $t^{*}$ the critical value, gives the strength that makes the estimate statistically insignificant; in the extreme case $f>1/f_*$, with $f_*=t^{*}/\sqrt{\text{df}-1}$, the authors' sensemakr software uses $(f^2-f_*^2)/(1+f^2)$ instead. These numbers become meaningful when compared with observed covariates: if the strongest variable you measured explains 5% of each residual variance, a confounder at an RV of 19% would have to be almost four times as strong.

**Coefficient stability.** Oster (2019) formalizes the intuition that a coefficient which moves little when controls are added is reassuring, but only if the controls also raise the $R^2$. With a short regression ($\mathring\beta$, $\mathring R$), a controlled one ($\tilde\beta$, $\tilde R$), a hypothetical $R_{\max}$ from a regression on all relevant variables, and $\delta$ the strength of selection on unobservables relative to observables, a widely used approximation of the bias-adjusted coefficient is
$$\beta^{*}\approx\tilde\beta-\delta\,(\mathring\beta-\tilde\beta)\,\frac{R_{\max}-\tilde R}{\tilde R-\mathring R}.$$
The answer depends on $R_{\max}$, which is a judgment; 1.3 times $\tilde R$ is a common benchmark in applied work.

**Bounds under selective attrition.** If the programme changes which stocks remain observable, for instance because it keeps marginal stocks quoted that would otherwise be suspended, a comparison of the survivors is biased even with random assignment. Lee (2009) assumes **monotone selection**, that treatment never causes a unit to drop out, so every unit observed under control would also be observed under treatment. With observation rates $q_1\ge q_0$, the treated sample contains a fraction $p=(q_1-q_0)/q_1$ of units observed only because they were treated. Trimming that fraction from the top of the treated outcomes gives the lower bound and from the bottom the upper bound, for the effect on units observed whatever their treatment.

**Relaxing parallel trends.** Rambachan and Roth (2023) replace exact parallel trends with a restriction on how far post-treatment violations may go, for instance no larger than $\bar M$ times the largest pre-treatment violation, or a limit on how much the trend's slope may change. They build confidence sets valid under the restriction and report the breakdown value of $\bar M$ at which the conclusion is lost.""",
        "case": r"""**Evidence.** Synthetic experiment: the regression summaries, the attrition sample and the pre-trend estimate are planted inputs; the sensitivity formulas are theoretical results.

Cedar Capital's desk has concluded that the Nusa programme narrowed spreads by 2 bps, measured four quarters after the start. Before the result goes to the exchange, the desk runs four checks.

**Step 1: how strong a confounder?** The controlled regression gives −2.0 bps with a standard error of 0.6667, so t = −3.0 on 200 residual degrees of freedom. The treatment's partial $R^2$ with the outcome is 9/209 = 0.0431. With f = 3/√200, the robustness value is 0.1908: a confounder explaining 19.08% of the residual variance of both the treatment and the outcome would bring the estimate to zero. Using the 5% critical value of 1.972 for 199 degrees of freedom, the robustness value for significance is 0.0698; f = 0.2121 is far below the extreme-case threshold of 7.1537, so the usual formula applies. A confounder explaining 10% of each residual variance would bias the estimate by 0.6667 × √200 × √(0.01/0.9) = 0.9938 bps, leaving −1.0062 bps; one at the robustness value would bias it by exactly 2.0 bps.

**Step 2: coefficient stability.** Without controls the coefficient was −3.0 bps with an $R^2$ of 0.10; with controls it is −2.0 bps with an $R^2$ of 0.30. With $R_{\max}$ = 1.3 × 0.30 = 0.39 and $\delta$ = 1, the bias-adjusted coefficient is −2.0 − (−1.0) × 0.09/0.20 = −1.55 bps. Under the same approximation, selection on unobservables would have to be 4.4444 times as strong as selection on observables to bring it to zero.

**Step 3: selective attrition.** In a randomized pilot, 9 of 10 treated stocks and 8 of 10 control stocks still had quotes after six months. The observed changes in spread are −8, −6, −5, −4, −3, −2, −1, 0 and 2 bps for treated stocks, averaging −3.0, and −4, −3, −2, −2, −1, 0, 1 and 3 bps for controls, averaging −1.0. The survivor comparison is −2.0 bps. Assuming the programme never causes a stock to lose its quotes, the share of treated survivors who survived only because of treatment is (0.9 − 0.8)/0.9 = 0.1111, one stock of nine. Dropping the largest treated value (+2) gives a mean of −3.625 and a lower bound of −2.625 bps; dropping the smallest (−8) gives −2.375 and an upper bound of −1.375 bps. The effect on stocks that would be quoted either way lies between −2.625 and −1.375 bps.

**Step 4: pre-trends.** The event study's pre-period coefficients have an estimated slope of −0.5 bps a quarter with a standard error of 0.4. The t-statistic is −1.25 and the two-sided p-value 0.2113, so the test passes. The next section shows why that is not reassuring.""",
        "workflow": r"""**Tools.** Both sensitivity summaries need only a regression's t-statistic and residual degrees of freedom, and Lee bounds need only sorting (statsmodels 0.15, scipy 1.18). The authors' R package `sensemakr` adds benchmarking against observed covariates and contour plots:

```python
import numpy as np
from scipy import stats
import statsmodels.formula.api as smf

fit = smf.ols("y ~ d + size + vol + C(sector)", data=df).fit()
t, dof = fit.tvalues["d"], fit.df_resid
f = abs(t) / np.sqrt(dof)
partial_r2 = t ** 2 / (t ** 2 + dof)
rv = 0.5 * (np.sqrt(f ** 4 + 4 * f ** 2) - f ** 2)               # confounding that drives the estimate to zero
f_crit = stats.t.ppf(0.975, dof - 1) / np.sqrt(dof - 1)
f_a = f - f_crit
if f_a <= 0:
    rv_a = 0.0                                                   # already insignificant
elif f > 1 / f_crit:
    rv_a = (f ** 2 - f_crit ** 2) / (1 + f ** 2)                 # sensemakr's extreme case
else:
    rv_a = 0.5 * (np.sqrt(f_a ** 4 + 4 * f_a ** 2) - f_a ** 2)   # ... to insignificance at 5%

def lee_bounds(y_treated, y_control, n_treated, n_control):
    y_treated = np.asarray(y_treated, dtype=float)
    y_control = np.asarray(y_control, dtype=float)
    q1, q0 = len(y_treated) / n_treated, len(y_control) / n_control
    p = (q1 - q0) / q1                       # assumes q1 >= q0: treatment never causes a stock to drop out
    k = int(round(p * len(y_treated)))       # trim k observations (use quantiles if p * n is not whole)
    ys = np.sort(y_treated)
    return ys[:len(ys) - k].mean() - y_control.mean(), ys[k:].mean() - y_control.mean()
```

On the case's attrition sample, `lee_bounds` returns −2.625 and −1.375. The R package `HonestDiD` from Rambachan and Roth implements their robust confidence sets for event studies.

**Diagnostics.**
- Run at least one placebo outcome and one placebo date, and report their power: the smallest violation each could detect.
- Report the robustness values beside the partial $R^2$ of your strongest observed covariates.
- Show how Oster's adjusted coefficient changes with $R_{\max}$ rather than a single value.
- Report observation rates by treatment arm before any outcome; when they differ, report bounds as well as the point estimate.

**When the model fails.** The pre-trend test in Step 4 passed with p = 0.2113, yet it had little chance of failing. Against a true slope of −0.5 bps a quarter, the slope that would produce the whole 2-bp effect by the fourth quarter, a two-sided 5% test with a standard error of 0.4 rejects with probability 0.2395, about one time in four. A slope that continued after the start would reach −2.0 bps by the fourth post-programme quarter, the horizon at which the 2-bp effect is measured, so the whole effect could be a trend that the test was too weak to see; averaged over the four quarters the drift would still be −1.25 bps. The test would need a slope of 1.1206 bps a quarter to have 80% power, more than twice the slope that would explain everything. Placebo dates fail the same way when they are tested with low power, and a placebo outcome passes trivially when the programme could not have affected it and the confounder would not have either. A passed placebo is a necessary condition, not proof. The remedies are to report the power of every falsification test, to state the largest trend consistent with the pre-period, and to present a Rambachan–Roth sensitivity analysis whose breakdown value tells the reader how much departure from parallel trends the conclusion survives.

**What to report.** Every placebo with its estimate, standard error and power; the partial $R^2$ and robustness values with benchmarks from observed covariates; Oster's adjusted coefficient over a range of $R_{\max}$; observation rates and Lee bounds where attrition differs; and the breakdown value of the parallel-trends sensitivity analysis.""",
        "formula": 'RV=\\tfrac12\\Big(\\sqrt{f^4+4f^2}-f^2\\Big),\\ f=\\frac{|t|}{\\sqrt{\\text{df}}},\\qquad |\\text{bias}|=\\text{se}\\,\\sqrt{\\text{df}}\\,\\sqrt{\\frac{R^2_{Y\\sim Z\\mid D,X}R^2_{D\\sim Z\\mid X}}{1-R^2_{D\\sim Z\\mid X}}},\\qquad p_{\\text{trim}}=\\frac{q_1-q_0}{q_1}',
        "language": 'python',
        "code": r"""from math import sqrt, exp

# Step 1: the controlled regression (synthetic summaries).
est = -2.0
se = 2.0 / 3.0
dof = 200
t_crit_199 = 1.971957      # 97.5% quantile of Student's t with 199 degrees of freedom
t = est / se
f = abs(t) / sqrt(dof)
print("Standard error (bps):", round(se, 4))
print("t-statistic:", round(t, 4))
print("Critical value, 199 df:", round(t_crit_199, 3))
print("Partial R2 of the treatment:", round(t * t / (t * t + dof), 4))

def rv_of(ff):
    if ff <= 0:
        return 0.0
    return 0.5 * (sqrt(ff ** 4 + 4 * ff * ff) - ff * ff)

def rv_signif(ff, fcrit):
    if ff - fcrit <= 0:
        return 0.0
    if ff > 1 / fcrit:
        return (ff * ff - fcrit * fcrit) / (1 + ff * ff)   # sensemakr's extreme case
    return rv_of(ff - fcrit)

rv = rv_of(f)
f_crit = t_crit_199 / sqrt(dof - 1)
print("Partial Cohen's f:", round(f, 4))
print("Extreme-case threshold for f:", round(1 / f_crit, 4))
print("Robustness value:", round(rv, 4))
print("Robustness value for significance:", round(rv_signif(f, f_crit), 4))

def bias(r2y, r2d):
    return se * sqrt(dof) * sqrt(r2y * r2d / (1 - r2d))

print("Bias from a confounder with partial R2 of 0.10 (bps):", round(bias(0.10, 0.10), 4))
print("Estimate after that bias (bps):", round(est + bias(0.10, 0.10), 4))
print("Bias from a confounder at the robustness value (bps):", round(bias(rv, rv), 4))

# Step 2: Oster's coefficient stability (approximation), R_max = 1.3 x controlled R2, delta = 1.
b_short = -3.0
r_short = 0.10
b_ctrl = -2.0
r_ctrl = 0.30
r_max = 1.3 * r_ctrl
print("Oster bias-adjusted coefficient (bps):", round(b_ctrl - 1.0 * (b_short - b_ctrl) * (r_max - r_ctrl) / (r_ctrl - r_short), 4))
print("Oster delta that brings the coefficient to zero:", round(b_ctrl * (r_ctrl - r_short) / ((b_short - b_ctrl) * (r_max - r_ctrl)), 4))

# Step 3: Lee bounds. Observed spread changes, sorted ascending.
treated = [-8.0, -6.0, -5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 2.0]   # 9 of 10 treated stocks observed
control = [-4.0, -3.0, -2.0, -2.0, -1.0, 0.0, 1.0, 3.0]          # 8 of 10 control stocks observed
q1 = 9 / 10
q0 = 8 / 10
p_trim = (q1 - q0) / q1
k = round(p_trim * 9)
mean_c = sum(control) / 8
print("Survivor comparison (bps):", round(sum(treated) / 9 - mean_c, 3))
print("Trimming share:", round(p_trim, 4))
print("Observations trimmed:", k)
print("Treated mean without the largest value (bps):", round(sum(treated[0:8]) / 8, 3))
print("Treated mean without the smallest value (bps):", round(sum(treated[1:9]) / 8, 3))
print("Lee lower bound (bps):", round(sum(treated[0:8]) / 8 - mean_c, 3))
print("Lee upper bound (bps):", round(sum(treated[1:9]) / 8 - mean_c, 3))

# Step 4 and the failure: a pre-trend test with low power.
def phi(v):
    sign = 1.0
    z0 = v
    if z0 < 0:
        sign = -1.0
        z0 = -z0
    tt = 1.0 / (1.0 + 0.2316419 * z0)
    poly = tt * (0.319381530 + tt * (-0.356563782 + tt * (1.781477937 + tt * (-1.821255978 + tt * 1.330274429))))
    return 0.5 + sign * (0.5 - 0.3989422804014327 * exp(-0.5 * z0 * z0) * poly)

slope = -0.5
slope_se = 0.4
z_pre = slope / slope_se
print("Pre-trend t-statistic:", round(z_pre, 4))
print("Pre-trend p-value:", round(2 * (1 - phi(abs(z_pre))), 4))
print("Power against the slope that explains the full effect:", round(phi(-1.959964 + abs(z_pre)) + phi(-1.959964 - abs(z_pre)), 4))
print("Trend accumulated over four quarters (bps):", round(4 * slope, 2))
print("Average trend over the four quarters (bps):", round((slope + 2 * slope + 3 * slope + 4 * slope) / 4, 2))
print("Slope detectable with 80% power (bps per quarter):", round((1.959964 + 0.841621) * slope_se, 4))""",
        "expected": None,
        "task": "A second study of the programme reports −1.5 bps with a standard error of 0.6 on 120 residual degrees of freedom; without controls the coefficient was −2.4 bps with an R² of 0.08, and with controls the R² is 0.28. In its randomized pilot, 8 of 10 treated and 6 of 10 control stocks kept their quotes, with observed spread changes of −7, −5, −4, −3, −2, −1, 0 and 1 bps (treated) and −3, −2, −1, −1, 0 and 1 bps (control). Its event study shows a pre-period slope of −0.3 bps a quarter with a standard error of 0.3, and the effect is measured five quarters after the start. Compute the partial R², the two robustness values (the 5% critical value with 119 degrees of freedom is 1.9801), Oster's adjusted coefficient with R_max = 1.3 × 0.28 and δ = 1, the Lee bounds, and the pre-trend test's p-value and power. Interpret: which part of the evidence is weakest?",
        "solution": 't = −1.5/0.6 = −2.5, so the partial R² is 6.25/126.25 = 0.0495. With f = 2.5/√120 = 0.2282, the robustness value is 0.2037; with f − 1.9801/√119 = 0.0467, the robustness value for significance is 0.0456: a confounder explaining under 5% of each residual variance would make the estimate insignificant. Oster: R_max = 0.364, so β* = −1.5 − (−2.4 + 1.5) × (0.364 − 0.28)/(0.28 − 0.08) = −1.5 + 0.9 × 0.42 = −1.122 bps, and δ = 3.968 would bring it to zero. Lee bounds: the survivor comparison is −2.625 − (−1.0) = −1.625 bps; the trimming share is (0.8 − 0.6)/0.8 = 0.25, two of eight treated stocks; dropping the two largest (0 and 1) gives a mean of −3.667 and a lower bound of −2.667 bps; dropping the two smallest (−7 and −5) gives −1.5 and an upper bound of −0.5 bps. Pre-trends: t = −1.0, p = 0.3173, and the power against a slope of −0.3 is only 0.1701; continued, the trend reaches −1.5 bps by the fifth quarter, the horizon of the estimate, which is the whole effect, and 80% power would need a slope of 0.8405 bps a quarter. Interpretation: the weakest evidence is the pre-trend test, which could not have detected a trend that explains the entire effect, followed by the small robustness value for significance. The Lee bounds stay negative, so attrition alone does not overturn the sign, but their width (2.2 bps) is larger than the point estimate.',
        "questions": [
            ("A regression reports t = 4.0 for the treatment with 100 residual degrees of freedom. What are the treatment's partial R² with the outcome and the robustness value for bringing the estimate to zero?", 'Partial R² 0.138; robustness value 0.33', 'Partial R² 0.138; robustness value 0.40', 'Partial R² 0.160; robustness value 0.33', 'The partial R² is t²/(t² + df) = 16/116 = 0.138. With f = 4/√100 = 0.4, RV = ½(√(0.4⁴ + 4 × 0.4²) − 0.4²) = ½(√0.6656 − 0.16) = 0.33. The value 0.40 is f itself, not the robustness value, and 0.160 is f², which is not the partial R².'),
            ("An event study's pre-period coefficients are jointly insignificant (p = 0.21). What does this establish about parallel trends?", 'Little by itself: a low-power test can miss a trend as large as the effect', 'That parallel trends holds, so the post-period estimate is causal as reported', 'That any remaining trend is smaller than the standard error of the effect', "A non-rejection is informative only in proportion to the test's power. In this lesson a slope of −0.5 bps a quarter with a standard error of 0.4 is detected only 24% of the time, yet over four quarters it would equal the entire effect. Failing to reject proves neither parallel trends nor a bound tied to the effect's standard error."),
            ('In a randomized trial, 80% of treated and 60% of control units are observed at follow-up. The eight observed treated outcomes are 1, 2, 3, 4, 5, 6, 7 and 8, and the observed controls average 3. Under monotone selection, what are the Lee bounds on the effect?', '[0.5, 2.5]', '[0.0, 3.0]', '[1.0, 2.0]', 'The trimming share is (0.8 − 0.6)/0.8 = 0.25, two of the eight treated outcomes. Dropping the two largest leaves a mean of 3.5 and a lower bound of 0.5; dropping the two smallest leaves 5.5 and an upper bound of 2.5. [0.0, 3.0] trims three, as if the share were divided by the control rate, and [1.0, 2.0] trims only one.'),
            ("Without controls a coefficient is −4.0 with an R² of 0.05; with controls it is −3.0 with an R² of 0.25. Taking R_max = 0.325 and δ = 1, what is Oster's bias-adjusted coefficient from the standard approximation?", '−2.63', '−3.38', '−3.00', 'β* = −3.0 − 1 × (−4.0 − (−3.0)) × (0.325 − 0.25)/(0.25 − 0.05) = −3.0 + 0.375 = −2.63 (−2.625). Adding controls moved the coefficient toward zero, so equally strong unobservables move it further toward zero; −3.38 applies the adjustment with the wrong sign, and −3.00 ignores unobservables altogether.'),
        ],
        "references": [
            ('Cinelli and Hazlett 2020 · Making sense of sensitivity: extending omitted variable bias', 'https://doi.org/10.1111/rssb.12348'),
            ('Oster 2019 · Unobservable selection and coefficient stability: theory and evidence', 'https://doi.org/10.1080/07350015.2016.1227711'),
            ('Lee 2009 · Training, wages, and sample selection: estimating sharp bounds on treatment effects', 'https://doi.org/10.1111/j.1467-937X.2009.00536.x'),
            ('Rambachan and Roth 2023 · A more credible approach to parallel trends', 'https://doi.org/10.1093/restud/rdad018'),
        ],
        "terms": [
            ('Robustness value', "The share of the residual variance of both treatment and outcome that an omitted confounder would have to explain to bring an estimate to zero, computed from the estimate's t-statistic and degrees of freedom."),
            ('Lee bounds', "Bounds on a treatment effect under selective attrition, found by trimming the treated group's outcomes by the share of units observed only because they were treated. They assume treatment never causes a unit to drop out."),
            ('Placebo test', 'A test whose answer must be zero if the design is valid, such as an effect on an outcome the treatment cannot touch or at a date before it began. Passing it is necessary but not sufficient.'),
        ],
    },
    {
        "id": '38.9',
        "part": 3,
        "title": 'Capstone: a causal study of a fictional policy shock',
        "objective": 'Carry a causal question from estimand and design through estimation, falsification, sensitivity and an alternative estimator to a report whose conclusions stay inside what the design identifies.',
        "principle": r"""The course built its tools one at a time: estimands, graphs and identification (38.1), instruments and the LATE (38.2), staggered difference-in-differences (38.3), synthetic control (38.4), regression discontinuity (38.5), event studies (38.6), double machine learning and causal forests (38.7), and falsification and sensitivity (38.8). A causal study uses them in a fixed order, and each step guards against a failure that the others cannot catch.

**The estimand comes first.** Write down the population, the treatment, the outcome and the contrast, ATE, ATT, LATE or a local effect at a cutoff, before looking at outcomes. Draw the graph and choose the adjustment set from it. A study that picks its estimand after seeing the results has turned a test into a search.

**Assignment determines the design.** How treatment was assigned decides which assumption you must defend. Voluntary sign-up calls for adjustment on observed confounders (38.1, 38.7); randomized encouragement for an instrument (38.2); phased adoption for group-time effects (38.3); a single treated unit for synthetic control (38.4); a score threshold for regression discontinuity (38.5); a common announcement for an event study with correlation-robust inference (38.6). When two designs are available, run both, because their assumptions fail in different ways. Abadie (2021) is explicit that synthetic control has data requirements, a long pre-period and a treated unit inside the donors' range, that decide feasibility before any estimate.

**Inference lives at the level of assignment.** If whole stocks are treated, the effective sample is the number of stocks, not stock-months, and standard errors must be clustered by stock. With few clusters, cluster-robust formulas are unreliable, and randomization inference is the honest alternative. If the treated units were drawn completely at random, randomization inference is exact. Under the sharp null hypothesis that the treatment changed no unit's outcome, every possible assignment would have produced the same outcomes, so the statistic can be recomputed for each assignment; the p-value is the share of assignments with a statistic at least as extreme as the one observed. With $N$ units of which $N_1$ are treated there are $\binom{N}{N_1}$ assignments, and the smallest attainable one-sided p-value is $\binom{N}{N_1}^{-1}$, a floor set by the design, not the data. If the treated units were chosen rather than drawn, the same calculation is only a permutation benchmark, valid to the extent that the units are exchangeable.

**Falsify, then measure fragility.** Placebo dates, placebo outcomes and pre-trends (38.8) should all be near zero, and each needs its power reported. A robustness value or a bound then says how much violation the conclusion survives. Cinelli and Hazlett (2020) supply the sensitivity summaries that make a conclusion's fragility readable.

**Compare, reproduce, and limit the claim.** An alternative estimator, another baseline or another design, either agrees or reveals which assumption carries the result. Baker, Larcker and Wang (2022) show how two-way fixed effects can mislead in staggered designs with heterogeneous effects, one reason to put a second estimator beside the first. Every number should regenerate from code and a stated seed or cited data. The conclusion should describe the identified population and period, and no more.""",
        "case": r"""**Evidence.** Synthetic experiment: a four-stock, six-month spread panel with a planted effect and little noise; no historical data are used.

The Nusa Exchange starts the programme in month 5 for stocks A and B. Stocks C and D never join. Cedar Capital's desk has six months of average quoted spreads: A = (10.2, 10.4, 11.0, 11.6, 9.6, 8.3), B = (11.8, 12.6, 13.2, 13.4, 10.6, 10.8), C = (20.1, 20.5, 20.8, 21.7, 22.3, 22.0) and D = (21.9, 22.7, 22.9, 23.5, 23.7, 24.9) bps.

**Step 1: estimand and design.** The estimand is the ATT for A and B over months 5 and 6. Synthetic control is not feasible: the treated stocks' average pre-period spread never exceeds 12.5 bps, while no donor is ever below 20.1 bps, so no convex combination of donors can track them. Difference-in-differences remains, because it differences out levels; its assumption is parallel trends in spreads, which the large level gap makes harder, not easier, to believe.

**Step 2: the estimate.** Each stock's change, post-period mean minus pre-period mean, is −1.85 bps for A, −2.05 for B, 1.375 for C and 1.55 for D. The difference in differences is (−1.85 − 2.05)/2 − (1.375 + 1.55)/2 = −3.4125 bps.

**Step 3: the event path.** Relative to month 4, the treated-minus-control gap is 0.1, 0.0, 0.35 and 0.0 bps in months 1 to 4, then −2.8 and −3.8 bps in months 5 and 6. The pre-period wobbles by at most 0.35 bps, an order of magnitude less than the post-period gaps.

**Step 4: a placebo date.** Using months 1 to 4 only, with a fake start in month 3, the placebo DiD is 0.125 bps. Its standard error from the four unit-level placebo changes is 0.0559 bps, so t = 2.2361 on 2 degrees of freedom (two-sided p = 0.1548), and it is the largest of the six permutations, a one-sided randomization p-value of 0.1667. The placebo passes, but with little power to fail: by randomization no placebo can reject at 5% in this design, and the t-test would flag only placebo effects above 0.2405 bps, a sensitivity that rests on normality of four numbers.

**Step 5: inference.** Clustering by stock means using the four unit-level changes. The two-sample standard error is 0.1329 bps, so t = −25.6817 on 2 degrees of freedom, a two-sided p-value of 0.0015 from Student's t. The robustness value is 0.997.

**Step 6: randomization inference.** There are $\binom{4}{2}=6$ ways to choose two treated stocks. Their DiDs are −3.4125, 0.0125, 0.1875, −0.1875, −0.0125 and 3.4125 bps. The observed −3.4125 is the most negative, so the one-sided randomization p-value is 1/6 = 0.1667. Each assignment's complement gives the same DiD with the opposite sign, so the two-sided p-value is 2/6 = 0.3333. These are randomization p-values only if A and B were drawn at random. They were not: they are the two tightest-spread stocks, about 9.99 bps below the controls before the programme, which points to selection, so 1/6 is a permutation benchmark under exchangeability that the level gap makes doubtful.

**Step 7: an alternative estimator.** Using month 4 alone as the baseline, the average post-period gap is (−2.8 − 3.8)/2 = −3.3 bps, against −3.4125 with the four-month baseline. The difference, 0.11 bps, is the average of the four pre-period gaps relative to month 4, (0.1 + 0.0 + 0.35 + 0.0)/4: the wobbles in months 1 and 3 enter the longer baseline, and the size of the difference is a direct read of how much the baseline choice matters.""",
        "workflow": r"""**Tools.** For a real panel, estimate the DiD with linearmodels' `PanelOLS` and standard errors clustered by stock, compute group-time effects if adoption is staggered (38.3), and run randomization inference by enumerating assignments (numpy 2.5):

```python
import itertools
import numpy as np

spreads = np.array([[10.2, 10.4, 11.0, 11.6, 9.6, 8.3],
                    [11.8, 12.6, 13.2, 13.4, 10.6, 10.8],
                    [20.1, 20.5, 20.8, 21.7, 22.3, 22.0],
                    [21.9, 22.7, 22.9, 23.5, 23.7, 24.9]])
change = spreads[:, 4:].mean(axis=1) - spreads[:, :4].mean(axis=1)

def did(treated):
    mask = np.zeros(len(change), dtype=bool)
    mask[list(treated)] = True
    return change[mask].mean() - change[~mask].mean()

observed = did((0, 1))
null = np.array([did(t) for t in itertools.combinations(range(4), 2)])
print(round(observed, 4), round((null <= observed).mean(), 4), round((np.abs(null) >= abs(observed)).mean(), 4))
```

It prints −3.4125, 0.1667 and 0.3333. With more units, sample a few thousand random assignments instead of enumerating them, and fix the seed.

**Diagnostics.**
- Before estimating, write the estimand, the graph, the design and the falsification tests in a dated plan.
- Count clusters, not observations, and report both.
- Report the smallest attainable randomization p-value beside the one observed.
- For every falsification test, state the smallest violation it could detect.
- Report the alternative estimator even when it is less flattering.

**When the model fails.** The planted panel produces a t-statistic of −25.6817 and a robustness value of 0.997, and both overstate what four stocks can show. With 2 degrees of freedom, the t-test's p-value of 0.0015 rests entirely on assuming that four unit-level changes are normally distributed with a common variance. The randomization test assumes nothing about distributions, only that A and B could equally have been any two of the four stocks, which their low spreads make doubtful; and with only six possible assignments its one-sided p-value cannot fall below 1/6 = 0.1667, whatever the t-statistic says; the two-sided value cannot fall below 0.3333. No design with two treated and two control stocks can reject at 5% by randomization. The robustness value of 0.997 says that a confounder would have to explain 99.7% of the residual variance of both treatment and outcome, but with 2 residual degrees of freedom that residual variance is estimated from almost nothing, and the planted noise is likely far smaller than real spread data would show. A large robustness value from a tiny, clean sample is a property of the planted data, not protection against every confounder. The honest summary is a large, consistent pattern in a design too small to rule out chance assignment.

**What to report.** The estimand and population; the design and the assumption it rests on; the estimate with both its t-based and randomization p-values and the floor of the latter; the event path and placebo; the robustness value with its caveat; the alternative estimator; and the scope of the conclusion: two fictional stocks over two months, with no claim about other stocks, other periods or any trading strategy.""",
        "formula": '\\hat\\tau_{DiD}=\\big(\\bar Y_{T,\\text{post}}-\\bar Y_{T,\\text{pre}}\\big)-\\big(\\bar Y_{C,\\text{post}}-\\bar Y_{C,\\text{pre}}\\big),\\qquad p_{\\text{RI}}=\\frac{\\#\\{\\text{assignments with }\\hat\\tau_a\\le\\hat\\tau_{\\text{obs}}\\}}{\\binom{N}{N_1}}\\ge\\binom{N}{N_1}^{-1}',
        "language": 'python',
        "code": r"""from math import sqrt

# Quoted spreads (bps) of four fictional Nusa stocks over six months (synthetic).
# Stocks A and B enter the programme in month 5; C and D never do.
a = [10.2, 10.4, 11.0, 11.6, 9.6, 8.3]
b = [11.8, 12.6, 13.2, 13.4, 10.6, 10.8]
c = [20.1, 20.5, 20.8, 21.7, 22.3, 22.0]
d = [21.9, 22.7, 22.9, 23.5, 23.7, 24.9]

def mean_of(xs):
    return sum(xs) / len(xs)

# Step 1: can a synthetic control reach the treated stocks?
top = 0.0
for m in range(4):
    top = max(top, (a[m] + b[m]) / 2)
print("Highest treated-average pre-period spread (bps):", round(top, 2))
print("Lowest donor pre-period spread (bps):", round(min(min(c[0:4]), min(d[0:4])), 2))

# Step 2: unit-level changes and the DiD.
def change(u):
    return mean_of(u[4:6]) - mean_of(u[0:4])

ch = [change(a), change(b), change(c), change(d)]
print("Change, stock A (bps):", round(ch[0], 4))
print("Change, stock B (bps):", round(ch[1], 4))
print("Change, stock C (bps):", round(ch[2], 4))
print("Change, stock D (bps):", round(ch[3], 4))
did = (ch[0] + ch[1]) / 2 - (ch[2] + ch[3]) / 2
print("Difference in differences (bps):", round(did, 4))

# Step 3: event path relative to month 4.
base = (a[3] + b[3]) / 2 - (c[3] + d[3]) / 2
for m in range(6):
    gap = (a[m] + b[m]) / 2 - (c[m] + d[m]) / 2
    print(f"Event path, month {m + 1} (bps):", round(gap - base, 2) + 0.0)

# Step 4: placebo start in month 3, months 1-4 only.
def placebo_change(u):
    return mean_of(u[2:4]) - mean_of(u[0:2])

pch = [placebo_change(a), placebo_change(b), placebo_change(c), placebo_change(d)]
pl_did = (pch[0] + pch[1]) / 2 - (pch[2] + pch[3]) / 2
print("Placebo DiD at month 3 (bps):", round(pl_did, 3))
pmt = (pch[0] + pch[1]) / 2
pmc = (pch[2] + pch[3]) / 2
se_pl = sqrt(((pch[0] - pmt) ** 2 + (pch[1] - pmt) ** 2) / 2 + ((pch[2] - pmc) ** 2 + (pch[3] - pmc) ** 2) / 2)
t_pl = pl_did / se_pl
print("Placebo standard error (bps):", round(se_pl, 4))
print("Placebo t-statistic:", round(t_pl, 4))
print("Placebo two-sided p-value, t with 2 df:", round(1 - abs(t_pl) / sqrt(2 + t_pl * t_pl), 4))
print("Smallest placebo effect detectable at 5%, t with 2 df (bps):", round(4.302653 * se_pl, 4))
tot_pl = sum(pch)
pl_rank = 0
for k in range(6):
    stat_pl = (pch[[0, 0, 0, 1, 1, 2][k]] + pch[[1, 2, 3, 2, 3, 3][k]]) / 2 - (tot_pl - pch[[0, 0, 0, 1, 1, 2][k]] - pch[[1, 2, 3, 2, 3, 3][k]]) / 2
    if stat_pl >= pl_did - 1.0e-9:
        pl_rank += 1
print("Placebo one-sided randomization p-value:", round(pl_rank / 6, 4))
print("Pre-period level gap, control minus treated (bps):", round((mean_of(c[0:4]) + mean_of(d[0:4])) / 2 - (mean_of(a[0:4]) + mean_of(b[0:4])) / 2, 2))

# Step 5: inference from the four unit-level changes.
mt = (ch[0] + ch[1]) / 2
mc = (ch[2] + ch[3]) / 2
var_t = (ch[0] - mt) ** 2 + (ch[1] - mt) ** 2
var_c = (ch[2] - mc) ** 2 + (ch[3] - mc) ** 2
se = sqrt(var_t / 2 + var_c / 2)
t = did / se
print("Standard error (bps):", round(se, 4))
print("t-statistic:", round(t, 4))
print("Two-sided p-value, t with 2 df:", round(1 - abs(t) / sqrt(2 + t * t), 4))
f = abs(t) / sqrt(2)
print("Robustness value:", round(0.5 * (sqrt(f ** 4 + 4 * f * f) - f * f), 3))

# Step 6: randomization inference over the six assignments of two treated stocks.
first = [0, 0, 0, 1, 1, 2]
second = [1, 2, 3, 2, 3, 3]
total = sum(ch)
as_extreme = 0
two_sided = 0
for k in range(6):
    i = first[k]
    j = second[k]
    stat = (ch[i] + ch[j]) / 2 - (total - ch[i] - ch[j]) / 2
    print(f"Assignment {k + 1} DiD (bps):", round(stat, 4))
    if stat <= did + 1.0e-9:
        as_extreme += 1
    if abs(stat) >= abs(did) - 1.0e-9:
        two_sided += 1
print("One-sided randomization p-value:", round(as_extreme / 6, 4))
print("Two-sided randomization p-value:", round(two_sided / 6, 4))

# Step 7: an alternative baseline, month 4 only.
gap5 = (a[4] + b[4]) / 2 - (c[4] + d[4]) / 2 - base
gap6 = (a[5] + b[5]) / 2 - (c[5] + d[5]) / 2 - base
print("Month-4 baseline estimate (bps):", round((gap5 + gap6) / 2, 4))
print("Gap between the two baselines (bps):", round((gap5 + gap6) / 2 - did, 2))""",
        "expected": None,
        "task": r"""Start with a data correction: stock A's month-6 spread was mis-keyed and is 10.3 bps, not 8.3. Recompute the unit-level changes, the DiD, the event path, the placebo, the standard error, the t-statistic and its p-value with 2 degrees of freedom, the robustness value, the six randomization DiDs and both randomization p-values, and say what one cell did to the conclusion. Then, on your own computer, write a causal study of a fictional policy shock, with data you generate (state the seed) or data you cite with source and date, and score it against this rubric. Each criterion earns full marks only when its evidence is in your report or your code.

1. **Estimand and graph before estimation.** The estimand (ATE, ATT, LATE or a local effect) and its population are stated, and the DAG and adjustment set are shown, in a plan dated before any outcome was examined.
2. **Design and assumptions.** The design follows from how treatment was assigned, and every identifying assumption is listed with a concrete way it could fail in your setting and the evidence for or against it.
3. **Main estimate with honest uncertainty.** The estimate has standard errors clustered at the level of assignment, the number of clusters is reported, and a randomization p-value with its floor is given when clusters are few.
4. **Falsification.** At least two placebo tests (outcome, date or pre-trend) are reported with estimates, uncertainty and power, including any that failed.
5. **Sensitivity or bounds.** A robustness value benchmarked against observed covariates, Lee bounds for differential attrition, or a parallel-trends breakdown value is reported, and the conclusion is stated as the violation it survives.
6. **Alternative estimator.** At least one alternative baseline, estimator or design is reported beside the main one, and any gap is explained rather than averaged away.
7. **Reproducibility.** One command regenerates every number from the raw data or the stated seed; data provenance is recorded; package versions are pinned.
8. **Scope of conclusions.** Conclusions are limited to the identified population and period, say what the design cannot rule out, and contain no investment advice.""",
        "solution": "With stock A's month-6 spread at 10.3 bps, A's post-period mean is 9.95 and its change is −0.85 bps; B, C and D are unchanged at −2.05, 1.375 and 1.55. The DiD becomes (−0.85 − 2.05)/2 − (1.375 + 1.55)/2 = −2.9125 bps. The event path is 0.1, 0.0, 0.35, 0.0 and −2.8 bps through month 5 and now −2.8 bps in month 6. The placebo is still 0.125 bps, because the pre-period did not change. The treated changes now differ by 1.2 bps, so their sample variance is 0.72 and the standard error is √(0.72/2 + 0.0153/2) = 0.6064 bps; t = −4.803, with a two-sided p-value of 0.0407 from Student's t with 2 degrees of freedom, and the robustness value is 0.926. The six randomization DiDs are −2.9125, 0.5125, 0.6875, −0.6875, −0.5125 and 2.9125 bps; the observed value is still the most negative, so the one-sided p-value stays 1/6 = 0.1667 and the two-sided 1/3 = 0.3333. One cell moved the estimate by 0.5 bps and the t-statistic from −25.7 to −4.8, and pushed the t-based p-value from 0.0015 to 0.0407, while the randomization p-value did not move at all: it sat at the design's floor both times. A full-marks study contains a dated plan with the estimand and DAG, a design section that names each assumption and its threat, the main estimate with clustered standard errors and the cluster count, randomization inference with its floor, two or more placebos with power, a sensitivity analysis, an alternative estimator with the gap explained, a repository that regenerates every number from a seed, and a conclusion limited to the identified population. Worked check of criterion 3 for the variant: with four clusters, a t-based p-value of 0.0407 would pass at 5% while the exact randomization p-value of 0.1667 cannot, so the report must present both and explain that the second is the one the design can support, and only as a benchmark unless the treated stocks were drawn at random.",
        "questions": [
            ('A study treats 3 of 6 stocks at random. How many treatment assignments are possible, and what is the smallest one-sided randomization p-value?', '20 assignments; 0.05', '6 assignments; 0.17', '120 assignments; 0.008', 'The number of ways to choose 3 treated stocks from 6 is 6!/(3! × 3!) = 20, so the smallest one-sided p-value is 1/20 = 0.05. Six would be the number of stocks, not assignments, and 120 = 6 × 5 × 4 counts ordered selections, which treats the same treated set as different assignments.'),
            ("In a four-stock panel, the two treated stocks' average pre-period spread is at most 12.5 bps, while every donor's spread is at least 20.1 bps. Why is a synthetic control not available for the treated stocks?", "Their spreads lie below every donor's, outside the donors' range", 'Synthetic control needs at least two treated units before it runs', 'The pre-period has fewer months than the study has donor stocks', "Convex donor weights can only produce values between the donors' own, and the treated average (at most 12.5 bps before treatment) sits below every donor value (at least 20.1 bps). Synthetic control is designed for a single treated unit, and four pre-periods against two donors is not the obstacle here."),
            ('A treated group averages 8.0, 8.4 and 8.8 bps in three pre-treatment quarters and 6.2 bps after treatment; the control group averages 12.0, 12.4, 12.8 and 13.2 bps. Using the pre-period average as the baseline, what is the DiD?', '−3.0 bps', '−2.2 bps', '−7.0 bps', "The treated change is 6.2 − 8.4 = −2.2 bps and the control change 13.2 − 12.4 = +0.8 bps, so the DiD is −2.2 − 0.8 = −3.0 bps. −2.2 ignores the control group's trend, and −7.0 compares post-treatment levels, 6.2 − 13.2, which mixes the effect with the level gap between groups."),
            ('A report shows t = −25 with 2 degrees of freedom and a one-sided randomization p-value of 1/6 from four stocks. Which statement is correct?', 'Randomization cannot reject at 5% here, whatever the t-statistic says', "The t-test's p-value is valid here, so the randomization p adds nothing", 'The randomization p-value falls as t grows, so here it is below 0.05', "With two treated and two control stocks there are only six assignments, so no randomization p-value can fall below 1/6, however large the effect; the t-test's tiny p-value rests on normality of four numbers, so it does not make the randomization result redundant. The randomization p-value depends on the rank of the observed statistic, not its size, so a larger t cannot push it below the floor."),
        ],
        "references": [
            ('Abadie 2021 · Using synthetic controls: feasibility, data requirements, and methodological aspects', 'https://doi.org/10.1257/jel.20191450'),
            ('Baker, Larcker and Wang 2022 · How much should we trust staggered difference-in-differences estimates?', 'https://doi.org/10.1016/j.jfineco.2022.01.004'),
            ('Cinelli and Hazlett 2020 · Making sense of sensitivity: extending omitted variable bias', 'https://doi.org/10.1111/rssb.12348'),
        ],
        "terms": [
            ('Estimand', 'The causal quantity a study sets out to measure, stated as a contrast of potential outcomes for a named population, before any data are analysed.'),
            ('Randomization inference', 'Testing the sharp null of no effect by recomputing the statistic under every possible assignment of treatment; the p-value is the share of assignments at least as extreme as the one observed.'),
            ('Clustered standard error', 'A standard error that allows outcomes to be correlated within groups, computed at the level at which treatment was assigned; with few clusters it is unreliable.'),
        ],
    },
]

APPLICATIONS = [
    ('38.1', 'causal', 'The bookkeeping-training case has the same structure as the liquidity programme: shop owners were selected for, or chose, training, and shops that trained may already have been larger or better run, so their higher later sales mix the effect of training with selection.', "In a fictional district, 40 trained shops report average monthly sales of Rp 52 million and 60 untrained shops Rp 40 million. A baseline survey shows the trained shops averaged Rp 47 million before the programme. Assume that without training the trained shops' sales would have grown by Rp 1 million, as the untrained shops' did. Compute the naive gap, the ATT and the selection bias.", 'The naive gap is 52 − 40 = Rp 12 million. Under the stated assumption the trained shops would have reached 47 + 1 = Rp 48 million without training, so the ATT is 52 − 48 = Rp 4 million and the selection bias is 48 − 40 = Rp 8 million, two-thirds of the raw gap; 4 + 8 = 12. The limitation: the equal-growth assumption is itself untestable with one baseline survey, and the ATT says nothing about what training would do for the shops that declined it.'),
    ('38.2', 'causal', 'An evaluator of the bookkeeping-training case cannot force shop owners to train, but can randomize who is invited. The invitation is then an instrument, and the Wald ratio estimates the effect for owners who train only when invited.', "In a fictional district, 300 of 600 shop owners are invited at random; 180 invited and 30 uninvited owners attend. Invited shops' average monthly sales end up Rp 1.5 million higher than uninvited shops'. Compute the compliance shares and the LATE, and say how much a direct effect of the invitation letter of Rp 0.2 million would distort it.", 'Take-up is 0.6 among invited and 0.1 among uninvited owners, so always-takers are 0.1, never-takers 0.4 and compliers 0.5, the first stage. The LATE is 1.5/0.5 = Rp 3.0 million a month for owners who attend only when invited. A direct effect of the letter (say its bookkeeping tips raise sales by Rp 0.2 million) enters the reduced form and is divided by the first stage, overstating the LATE by 0.2/0.5 = Rp 0.4 million. The limitation: the estimate describes compliers only, and says nothing about owners who would train anyway or never would.'),
    ('38.3', 'sofr_transition', 'Contracts referencing USD LIBOR moved to SOFR, or to other rates, at different times before all USD LIBOR panel settings ceased after 30 June 2023. A study of the switch therefore has staggered adoption; in the fictional example below both books switch and none stays on LIBOR, which is exactly the setting in which TWFE misleads.', "Two fictional loan books move from LIBOR to SOFR, book A in quarter 3 and book B in quarter 5, observed for six quarters. Their fictional secondary-market bid–ask spreads would stay at 40 and 50 bps without the switch, and the switch widens a book's spread by 1 bp in its first quarter, 2 bps in its second, and so on. Compute the true average effect, the TWFE estimate and the identified group-time effects.", "Book A's spreads are 40, 40, 41, 42, 43, 44 bps and book B's 50, 50, 50, 50, 51, 52 bps. The six treated cells have effects +1, +2, +3, +4 and +1, +2, averaging 13/6 = 2.17 bps, but TWFE returns +0.5 bps because book A's quarters 5 and 6, its largest effects, get weight −0.25 each. Against book B while it is not yet switched, ATT(3,3) = +1 and ATT(3,4) = +2 bps, both exact, and nothing is identified from quarter 5 on. The limitation: the ARRC case anchors only the staggered timing of the transition; the spreads and effects here are invented, and with both books eventually moved, later effects need a comparison group from outside the example."),
    ('38.4', 'bi_rate', "Bank Indonesia raised the BI-Rate by 25 basis points to 6.25% at its April 2024 meeting. A study of one economy's policy decision has one treated unit and a few possible comparison economies, the setting synthetic control was built for; any effect estimate is a modelling exercise, not a fact about the decision.", 'A fictional analyst builds a synthetic comparison for a fictional Indonesian corporate-bond spread index (bps) from two fictional donor indices, A and B, over four quarters before and two after the decision. The treated index is (51, 52, 52, 54, 57, 58), A is (40, 42, 41, 43, 44, 45) and B is (60, 62, 61, 63, 64, 65). On a weight grid of step 0.1, find the weight on A, the pre-period MSPE, the post-period gaps and the post/pre ratio.', 'Weight 0.5 on A gives pre-period gaps of 1, 0, 1 and 1 bps and a pre-period MSPE of 0.75, the smallest on the grid (0.4 gives 1.75). The synthetic index is 54 and 55 bps after the decision, so the gaps are +3 and +3 bps, the post-period MSPE is 9 and the ratio is 12. The limitation: with two donors the smallest attainable placebo p-value is 1/3; the grid adds misfit, since the continuous optimum, a weight of 0.4625 on A, gives post-period gaps of +2.25 bps, so 0.75 bps of the +3 comes from the grid; donor central banks may have changed their own policy rates in the same quarters, so the donors may not be untreated; and these invented numbers say nothing about the actual effect of the April 2024 decision.'),
    ('38.5', 'idx_matching', 'IDX sets the price fraction (tick) by price band, from IDR 1 below IDR 200 up to IDR 25 at IDR 5,000 and above. A band boundary is a natural RD cutoff for studying how tick size affects spreads, but price is a running variable that moves every day and clusters at round numbers.', 'On fictional data for stocks near the IDR 5,000 boundary, local linear fits of quoted spread (bps) on price give 58.0 bps just above the boundary and 38.5 bps just below it. In IDR 100 price bins, the fictional counts are 41, 40 and 26 stocks below the boundary and 52, 39 and 40 above it. Compute the RD estimate and test the two bins next to the boundary for bunching.', 'The RD estimate is 58.0 − 38.5 = +19.5 bps, a wider spread where the tick is coarser. Much of it is mechanical: at IDR 5,000 one IDR 25 tick is 25/5,000 = 50 bps of the price, so no quoted spread just above the boundary can be narrower than 50 bps, and that jump in the minimum spread is part of what crossing the boundary does. The bins next to the boundary hold 26 + 52 = 78 stocks, and 52 above against an expected 39 gives z = (52 − 39)/√(78/4) = 2.94, a clear density jump. The limitation: a jump at IDR 5,000 may come from round-number clustering or from prices drifting across the band, not from deliberate sorting, but either way stocks just above and below are not comparable, so a donut design or a price measured before any tick change is needed; check the current IDX rules before relying on a band.'),
    ('38.6', 'ge_disclosure', 'GE disclosed a USD 200 million SEC settlement concerning disclosures about its Power business and run-off insurance operations in a Form 8-K dated 9 December 2020. A settlement disclosure is a dated event, and studies that pool such disclosures across firms must check whether several fall on the same day.', "A fictional study pools 16 settlement disclosures by different firms, 8 of which fall on the same date. For those 8 firms the mean day-0 abnormal return is −1.2%, each firm's estimation-window residual standard deviation is 1.5%, and the average residual correlation is 0.15. Compute the naive and the correlation-adjusted t-statistics for this group.", "The naive standard error is 1.5/√8 = 0.530%, so t = −1.2/0.530 = −2.26, apparently significant. The variance inflation is 1 + 7 × 0.15 = 2.05, so the adjusted t is −2.26/√2.05 = −1.58, which is not. The limitation: these numbers are invented and say nothing about the market's reaction to GE's own filing; a single firm's event is one observation whose abnormal return mixes the settlement with everything else in the filing, which is why the filing and its notes must be read, and a correlation estimated in calm months may understate the correlation on the event day."),
    ('38.7', 'ml_pipeline', 'The scikit-learn pitfalls guide warns that preprocessing and feature selection learned on all the data leak information into evaluation. Cross-fitting applies the same rule to the nuisance models of double machine learning: no stock may be residualized by a model that was trained on it.', 'A fictional team estimates the effect of broker research coverage on spreads for 1,000 stocks with a partialling-out estimator. With nuisance forests fitted on the full sample, the residual sums are Σ ṽỹ = −8 and Σ ṽ² = 20. With 5-fold cross-fitting they are Σ ṽỹ = −63 and Σ ṽ² = 30. Compute both estimates and explain the difference.', 'The full-sample estimate is −8/20 = −0.4 bps and the cross-fitted estimate is −63/30 = −2.1 bps. The forests fitted on all stocks partly memorized their outcomes, so the outcome residuals lost most of their covariance with the treatment residuals and the estimate collapsed toward zero, the leakage the guide warns about. The limitation: cross-fitting removes overfitting bias, but it cannot repair an unobserved confounder, such as unrecorded broker-issuer relationships, or a lack of overlap among the stocks that were never covered.'),
    ('38.8', 'causal', 'In the bookkeeping-training case, sales come from a follow-up survey that shop owners may not answer. If training makes owners more likely to respond, the respondents are a selected group, and a comparison of their sales is biased even when training itself was assigned at random, which Lee bounds require.', 'In a fictional district, training is assigned by lottery among 200 applicants, 100 trained and 100 not, and all are surveyed; 90 trained and 75 untrained respond. Trained respondents average Rp 47 million in monthly sales, Rp 44 million after dropping their top sixth and Rp 50 million after dropping their bottom sixth; untrained respondents average Rp 42 million. Compute the trimming share, the naive gap and the Lee bounds.', 'The trimming share is (0.90 − 0.75)/0.90 = 1/6, which is why a sixth of the trained respondents is dropped. The naive gap is 47 − 42 = Rp 5 million, and the Lee bounds are 44 − 42 = Rp 2 million and 50 − 42 = Rp 8 million, so training raised sales for owners who would respond either way, by an amount between Rp 2 and 8 million. The limitation: the bounds rely on training never making an owner less likely to respond, which fails if trained owners who did badly avoid the survey, and they describe always-responders only, not every owner.'),
    ('38.9', 'reporting', 'The GIPS standards emphasize fair representation and full disclosure. A causal study handed to someone who did not build it can borrow that discipline by naming its sample, design, inference and limitations, without claiming GIPS compliance or verification.', "A colleague's summary of a fictional fee cut at another fictional exchange reads: 'Spreads fell 2.1 bps (t = −9.8).' The study had 3 treated and 2 control stocks observed for eight months. Compute the number of possible treatment assignments and the smallest one-sided randomization p-value, and list what the summary must add before it is handed on.", 'There are 5!/(3! × 2!) = 10 possible assignments, so the smallest one-sided randomization p-value is 1/10 = 0.10, and no result from this design can reach 5% by randomization, whatever its t-statistic; even 0.10 is a randomization p-value only if the three treated stocks were drawn at random. The summary must add the estimand (the ATT for three stocks), the design and its parallel-trends assumption, the number of clusters, the randomization p-value with its floor, the placebo and pre-trend results, the data source and code, and the scope of the claim. The limitation: borrowing disclosure principles from GIPS does not make the report GIPS compliant, and no amount of disclosure makes five stocks a powerful test.'),
]
