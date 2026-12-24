"""Generated from validated drafts by .research-work/new-courses/splice_course.py; edit the drafts, not this file.

Lessons 34.1-34.9 as spec dictionaries for advanced_quant_common.build_course, and
their real-world applications. Every worksheet is recomputed in backend/tests/test_course_alt_data_nlp.py."""

LESSONS = [
    {
        "id": '34.1',
        "part": 1,
        "title": 'Financial sentiment: dictionaries, weighting, negation and labeled evaluation',
        "objective": 'Score financial text with a finance-specific word list under proportional and tf-idf weighting, apply a negation rule, and evaluate a sentiment classifier against labeled sentences with precision, recall, F1 and their standard errors.',
        "principle": r"""Lesson 2.22 defined polarity, $(P-N)/(P+N)$, and tf-idf weights, and Lesson 8.22 checked a classifier with precision and recall and quoted Loughran and McDonald's finding about general-purpose word lists. This lesson turns those pieces into a measurement you can defend: which word list, which weighting, which denominator, how negation is handled, and how the score is tested against labels.

**Why a finance-specific list.** Loughran and McDonald (2011) report that in a large sample of 10-Ks from 1994 to 2008, almost three-fourths of the words that the Harvard Dictionary identifies as negative are words typically not considered negative in financial contexts. Words such as *liability*, *cost* and *tax* name ordinary accounting items (Lesson 2.22). The authors developed an alternative negative list and five other lists, and linked them to 10-K filing returns, trading volume, return volatility, fraud, material weakness and unexpected earnings.

**The dictionary is a versioned dataset.** The Loughran–McDonald master dictionary page (updated March 2026, file covering 1993–2025) lists seven sentiment categories: negative, positive, uncertainty, litigious, strong modal, weak modal and constraining. Each sentiment flag is the year the word was added, and a year preceded by a minus sign marks the version in which the word was removed from that category. The base word list was extended with tokens from 10-K filings and earnings calls. Two consequences follow. First, scoring a 2012 document with the 2026 list uses words that a 2012 researcher did not have: a mild form of look-ahead, which you can reduce by rebuilding the list as of each date from the year flags. The rebuild is approximate, because a removed word carries only its removal year, so when it was added is not recorded. Second, the page states that the lists are free for use in academic research and, for commercial licenses, asks users to contact the authors, so the terms of use belong in the dataset's provenance record.

**Three denominators, three different numbers.** Let $P$ and $N$ be the counts of positive and negative words and $W$ the total word count. This course uses
$$\text{net tone}=\frac{P-N}{W},\qquad \text{polarity}=\frac{P-N}{P+N}.$$
Net tone scales with document length, so a long filing with a few negative words scores near zero; polarity ignores length, so a two-word hit gives $\pm1$. Neither is wrong, but they rank documents differently, and a study must name one.

**tf-idf weighted tone.** Rare words can carry more information than common ones. With a reference corpus of $D$ documents in which word $w$ appears in $\text{df}_w$ of them, Lesson 2.22 writes the weight as $\log(D/\text{df})$; this course takes the natural logarithm, $\text{idf}_w=\ln(D/\text{df}_w)$, and the weighted net tone is
$$T_{\text{idf}}=\frac{\sum_{w\in\mathcal P}\text{tf}_w\,\text{idf}_w-\sum_{w\in\mathcal N}\text{tf}_w\,\text{idf}_w}{W}.$$
Idf is not the only weighting: weights can also be estimated from the market's reaction to past filings, as Lesson 34.8 discusses, and they too must be fitted only on filings dated before the score. The reference corpus is itself a point-in-time object: document frequencies counted over the whole sample, including filings written after the scoring date, leak later vocabulary into early scores.

**Negation.** A word list counts *strong* in "margins were not strong" as positive. A simple rule treats a positive word as negative when a negator (*no*, *not*, *never*, *none*) appears within the $k$ tokens before it. This course applies the rule to positive words only, with $k=3$. Negated negative words ("no delay") are rarer and more ambiguous, so the rule leaves them alone; that is a design choice to test on labeled data, not a fact about language.

**Media tone and prices.** Tetlock (2007) measured the content of a popular *Wall Street Journal* column daily. He finds that high media pessimism predicts downward pressure on market prices followed by a reversion to fundamentals, and that unusually high or low pessimism predicts high trading volume. He reads the results as consistent with models of noise and liquidity traders, and as inconsistent with pessimism being new information about fundamentals. A tone signal can therefore be a temporary price-pressure effect rather than news.

**Transformer classifiers.** Dictionaries ignore word order, and a sentence's overall orientation can differ from that of its individual words ("losses narrowed"). Araci (2019) introduced FinBERT, a BERT-based model further trained for the financial domain, and reports improvements on two financial sentiment datasets, even with a smaller training set and with only part of the model fine-tuned. Other models share the name: Lesson 34.4 describes Huang, Wang and Yang's FinBERT. Always cite a checkpoint by author, repository and revision.

**Evaluation against labels.** With true positives $TP$, false positives $FP$ and false negatives $FN$ (here "positive" means "labeled negative-tone"), precision and recall are as in Lesson 2.20, and
$$F_1=\frac{2\,\text{Prec}\cdot\text{Rec}}{\text{Prec}+\text{Rec}},$$
their harmonic mean. A proportion estimated on $n$ items has standard error $\sqrt{p(1-p)/n}$, so ten labeled sentences cannot separate two classifiers whose precision differs by 0.1. Report the base rate and a trivial baseline beside every score.

**Evidence.** Synthetic: every sentence, count, document frequency and label in the worked example is invented, and the six-word lists are illustrative, not the master dictionary's flags. The findings about general-purpose word lists and about media pessimism are historical observations reported by Loughran and McDonald (2011) and Tetlock (2007), and FinBERT's gains are the results its author reports on two financial sentiment datasets.""",
        "case": r"""Cedar Capital's text desk scores synthetic sentences about a fictional issuer, Cedar Semiconductor Inc. None of the text below is quoted from a real filing, and the six-word lists are illustrative assignments for the exercise, not the master dictionary's flags.

**Step 1: one paragraph, two dictionaries.** The synthetic paragraph has $W=40$ words: "Cedar Semiconductor reported improved revenue and strong demand for its sensors. A distributor filed a claim that may delay two shipments. Tax and liability costs of the new plant remain uncertain, and inventory losses could rise if prices decline further." The exercise list finds $P=2$ (improved, strong), $N=3$ (delay, losses, decline), 3 uncertainty words (may, uncertain, could) and 1 litigious word (claim). A general-purpose list also counts tax, liability and costs as negative, so $N=6$.
- Net tone: $(2-3)/40=-2.50\%$ with the finance list and $(2-6)/40=-10.00\%$ with the general list.
- Polarity: $-1/5=-0.200$ against $-4/8=-0.500$.
- Uncertainty share: $3/40=7.50\%$; litigious share 2.50%.

The general list quadruples the negative net tone by counting ordinary accounting nouns.

**Step 2: proportional against tf-idf tone.** The positive words are improved, strong and record; the negative words are loss, decline and impairment. A reference corpus of $D=200$ synthetic filings, all dated before the scoring date, gives document frequencies 120, 90, 30, 150, 100 and 12. The idf weights are $\ln(200/120)=0.5108$, 0.7985, 1.8971, 0.2877, 0.6931 and $\ln(200/12)=2.8134$.
- **Doc A** (500 words; counts 4, 3, 0 | 3, 2, 0): net tone $(7-5)/500=+0.40\%$. Weighted: positives $4(0.5108)+3(0.7985)=4.4388$, negatives $3(0.2877)+2(0.6931)=2.2493$, so $T_{\text{idf}}=+0.4379\%$.
- **Doc B** (400 words; 3, 2, 0 | 0, 1, 2): net tone $+0.50\%$. Two uses of the rare word impairment weigh 5.6268, so $T_{\text{idf}}=(3.1295-6.3200)/400=-0.7976\%$.
- **Doc C** (300 words; 0, 1, 2 | 3, 1, 0): net tone $-0.3333\%$. Two uses of record weigh 3.7942, so $T_{\text{idf}}=(4.5927-1.5562)/300=+1.0122\%$.

The proportional ranking is B, A, C; the tf-idf ranking is C, A, B, a complete reversal. Nothing in the text changed, only the weighting.

**Step 3: negation.** A synthetic 60-word note has $P=5$ and $N=2$, a net tone of $+5.00\%$. For each positive word, the distance back to the nearest negator is none, 2, none, 1 and 5 tokens. "Did not see improved demand" (distance 2) and "margins were not strong" (distance 1) fall inside the 3-token window, so 2 positives flip: $P=3$, $N=4$ and the net tone becomes $-1.67\%$. The phrase "there was no delay and demand stayed strong" puts *no* 5 tokens before *strong*, outside the window, and *delay* still counts as negative because the rule leaves negated negatives alone. Both choices are visible and testable.

**Step 4: evaluation on 10 labeled sentences.** A reviewer labels 10 synthetic sentences; 6 are negative in tone. The classifier flags a sentence when its net tone is below $-5\%$. The scores are $-12, -8, -2, +5, -10, 0, -6, +3, -15$ and $-4$ percent, and the labels are 1, 1, 1, 0, 0, 0, 1, 0, 1, 1.
- It flags 5 sentences: 4 true positives and 1 false positive. It misses 2 negative sentences.
- Precision $=4/5=0.800$, recall $=4/6=0.667$ and $F_1=2(0.8)(0.667)/1.467=0.727$.
- The standard error of precision is $\sqrt{0.8\times0.2/5}=0.179$, and that of recall is 0.192.
- A baseline that flags every sentence has precision 0.6, recall 1 and $F_1=0.750$, higher than the classifier's.

With standard errors near 0.18, ten sentences cannot show that the classifier beats the baseline, and an $F_1$ above the baseline's would not prove it either. A real evaluation needs hundreds of labeled sentences, drawn from dates after the dictionary and threshold were fixed.""",
        "workflow": r"""**Tools.** Tokenize with a regular expression, keep the word lists as dated sets, and use scikit-learn for idf and metrics. The recipe below was checked with scikit-learn 1.9:

```python
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import precision_recall_fscore_support

POSITIVE = ["improved", "strong", "record"]        # illustrative lists for the exercise
NEGATIVE = ["loss", "decline", "impairment"]
NEGATORS = {"no", "not", "never", "none"}

def net_tone(text, window=3):
    toks = re.findall(r"[a-z]+", text.lower())
    p = n = 0
    for i, t in enumerate(toks):
        if t in POSITIVE:
            if NEGATORS & set(toks[max(0, i - window):i]):
                n += 1                                  # a negated positive counts as negative
            else:
                p += 1
        elif t in NEGATIVE:
            n += 1
    return (p - n) / max(len(toks), 1)

print(net_tone("Margins were not strong and the impairment loss was large."))   # -0.3

# Fit idf only on documents dated before the scoring date.
reference = ["record loss in the year", "strong demand improved", "decline and impairment"]
vec = TfidfVectorizer(vocabulary=POSITIVE + NEGATIVE, smooth_idf=False, norm=None)
vec.fit(reference)
print(dict(zip(vec.get_feature_names_out(), np.round(vec.idf_ - 1.0, 4))))   # ln(D/df)

y_true = [1, 1, 1, 0, 0, 0, 1, 0, 1, 1]
y_pred = [1, 1, 0, 0, 1, 0, 1, 0, 1, 0]
print(precision_recall_fscore_support(y_true, y_pred, average="binary"))   # 0.8, 0.667, 0.727
```

scikit-learn's `TfidfVectorizer` adds 1 to the idf, smooths it by default and scales each row to unit length; with `smooth_idf=False` and `norm=None`, subtracting 1 recovers $\ln(D/\text{df})$. A vocabulary word that never appears in the reference corpus gets an infinite idf when smoothing is off, so check document frequencies first. For a transformer, `transformers.pipeline("text-classification", model=..., revision=..., top_k=None)` returns a score for every label. Read the label names from the checkpoint's own configuration (`model.config.id2label`) and never assume an order: the ProsusAI/finbert checkpoint lists positive, negative and neutral, while yiyanghkust/finbert-tone lists Neutral, Positive and Negative. Read the model card's licence before use; ProsusAI/finbert's card gives cc-by-nc-sa-4.0, a non-commercial licence.

**Diagnostics.**
- Report the hit rate: the share of documents with $P+N=0$. A score built on one or two hits per document is mostly noise.
- Score a few hundred documents with two lists and two weightings, and check the rank correlation between the scores. A low correlation means the conclusion depends on the measurement choice.
- Re-score with the dictionary rebuilt as of each document's date, using the year-added and year-removed flags, and report how much the scores move.
- Evaluate on labels drawn from a period after the word list, threshold and model were fixed, with near-duplicate sentences grouped (Lesson 8.22), and report standard errors and a trivial baseline.

**Failure modes.**
- Using a list built from 10-K language on news, social media or Indonesian-language disclosures, where its coverage is untested.
- Choosing the threshold on the evaluation set, then reporting the same set's $F_1$.
- Reading Tetlock's price-pressure result as evidence that tone is information: a reversal is the opposite of slow incorporation of news.
- Reporting a transformer's accuracy from its paper as if it held on your text, your labels and your period.

**When the model fails.** A word list assumes that every hit carries the tone of its category, and tf-idf weighting magnifies the error when the misread word is rare, because rare words weigh most. Suppose both of Doc B's impairment hits in Step 2 come from one accounting-policy sentence: "goodwill is tested for impairment each year, and no impairment was recorded." The first use describes a routine test and the second reports good news, yet both count as negative, and the negation rule leaves negated negatives alone by design. Those two tokens out of 400 supply 89.03% of Doc B's weighted negative mass, and they alone make its tone negative. Without them, Doc B scores +0.6091% under tf-idf and +1.00% as net tone, and the tf-idf ranking becomes C, B, A instead of C, A, B: Doc B's fall to last place came from one boilerplate sentence. A contribution table would have caught it: list each document's largest weighted terms with the sentences they came from, and read every case in which one term supplies most of a score. Boilerplate such as accounting-policy notes can also be removed before scoring, by a rule fixed in advance.

**What to report.** The word-list file and version, the weighting and its reference corpus with dates, the negation rule, the denominator, the hit rate, the label source and period, and precision, recall and $F_1$ with standard errors beside a baseline.""",
        "formula": '\\text{net tone}=\\frac{P-N}{W},\\qquad T_{\\text{idf}}=\\frac{\\sum_{w\\in\\mathcal P}\\text{tf}_w\\ln(D/\\text{df}_w)-\\sum_{w\\in\\mathcal N}\\text{tf}_w\\ln(D/\\text{df}_w)}{W},\\qquad F_1=\\frac{2\\,\\text{Prec}\\cdot\\text{Rec}}{\\text{Prec}+\\text{Rec}}',
        "language": 'python',
        "code": r"""from math import log, sqrt

# Step 1: a synthetic 40-word paragraph counted with an illustrative LM-style list.
words = 40
pos = 2
neg = 3
unc = 3
lit = 1
general_extra = 3   # tax, liability, costs: negative only under a general-purpose list
print("LM net tone percent:", f"{(pos - neg) / words * 100:.2f}")
print("General-list net tone percent:", f"{(pos - neg - general_extra) / words * 100:.2f}")
print("LM polarity:", f"{(pos - neg) / (pos + neg):.3f}")
print("General-list polarity:", f"{(pos - neg - general_extra) / (pos + neg + general_extra):.3f}")
print("Uncertainty share percent:", f"{unc / words * 100:.2f}")
print("Litigious share percent:", f"{lit / words * 100:.2f}")

# Step 2: words improved, strong, record (positive) and loss, decline, impairment (negative).
n_ref = 200
df = [120, 90, 30, 150, 100, 12]
sign = [1, 1, 1, -1, -1, -1]
idf = [log(n_ref / df[0]), log(n_ref / df[1]), log(n_ref / df[2]),
       log(n_ref / df[3]), log(n_ref / df[4]), log(n_ref / df[5])]
print("IDF of record:", f"{idf[2]:.4f}")
print("IDF of impairment:", f"{idf[5]:.4f}")

def tones(name, counts, total):
    raw = 0
    weighted = 0.0
    for k in range(6):
        raw += sign[k] * counts[k]
        weighted += sign[k] * counts[k] * idf[k]
    print(name, "net tone percent:", f"{raw / total * 100:.4f}")
    print(name, "tf-idf tone percent:", f"{weighted / total * 100:.4f}")

tones("Doc A", [4, 3, 0, 3, 2, 0], 500)
tones("Doc B", [3, 2, 0, 0, 1, 2], 400)
tones("Doc C", [0, 1, 2, 3, 1, 0], 300)

# Step 3: a 3-token negation window on positive words only.
gaps = [0, 2, 0, 1, 5]   # tokens back to the nearest negator; 0 means none
flipped = 0
for g in gaps:
    if g >= 1 and g <= 3:
        flipped += 1
print("Net tone before negation percent:", f"{(5 - 2) / 60 * 100:.2f}")
print("Positives flipped:", flipped)
print("Net tone after negation percent:", f"{((5 - flipped) - (2 + flipped)) / 60 * 100:.2f}")

# Step 4: a threshold classifier on 10 labeled synthetic sentences (1 = negative tone).
score = [-0.12, -0.08, -0.02, 0.05, -0.10, 0.00, -0.06, 0.03, -0.15, -0.04]
label = [1, 1, 1, 0, 0, 0, 1, 0, 1, 1]

def evaluate(name, cut):
    tp = 0
    fp = 0
    fn = 0
    for i in range(10):
        flag = score[i] < cut
        if flag and label[i] == 1:
            tp += 1
        if flag and label[i] == 0:
            fp += 1
        if (not flag) and label[i] == 1:
            fn += 1
    prec = tp / (tp + fp)
    rec = tp / (tp + fn)
    print(name, "true positives:", tp)
    print(name, "false positives:", fp)
    print(name, "false negatives:", fn)
    print(name, "precision:", f"{prec:.3f}")
    print(name, "recall:", f"{rec:.3f}")
    print(name, "F1:", f"{2 * prec * rec / (prec + rec):.3f}")
    print(name, "SE of precision:", f"{sqrt(prec * (1 - prec) / (tp + fp)):.3f}")
    print(name, "SE of recall:", f"{sqrt(rec * (1 - rec) / (tp + fn)):.3f}")

evaluate("Threshold -5%", -0.05)
evaluate("Flag-everything baseline", 1.0)

# When the model fails: both impairment hits in Doc B come from an accounting-policy sentence.
neg_b = 1 * idf[4] + 2 * idf[5]
pos_b = 3 * idf[0] + 2 * idf[1]
print("Impairment share of Doc B negative weight percent:", f"{2 * idf[5] / neg_b * 100:.2f}")
print("Boilerplate removed, Doc B tf-idf tone percent:", f"{(pos_b - idf[4]) / 400 * 100:.4f}")
print("Boilerplate removed, Doc B net tone percent:", f"{(5 - 1) / 400 * 100:.2f}")""",
        "expected": None,
        "task": "Cedar's desk later rebuilds the reference corpus, replacing part of its 200 filings with filings written after the scoring date, during a wave of write-downs; impairment now appears in 60 of the 200, and the other document frequencies are unchanged. Recompute the tf-idf tone of Docs A, B and C and their ranking. Then evaluate the classifier of Step 4 with a threshold of −3% instead of −5%: report true positives, false positives, false negatives, precision, recall, F1 and the standard error of precision. Explain why the −3% threshold's higher F1 on these ten sentences is not evidence that it is the better threshold, and what the change in impairment's document frequency says about fitting idf point in time.",
        "solution": "The idf of impairment falls from ln(200/12) = 2.8134 to ln(200/60) = 1.2040. Doc A has no impairment and stays at +0.4379%; Doc C stays at +1.0122%. Doc B's negatives now weigh 0.6931 + 2(1.2040) = 3.1011 against positives of 3.1295, so its tf-idf tone rises from −0.7976% to (3.1295 − 3.1011)/400 = +0.0071%. The ranking is still C, A, B, but B moves from clearly negative to essentially neutral. With the −3% threshold the classifier flags 6 sentences (scores −12, −8, −10, −6, −15 and −4 percent): 5 true positives, 1 false positive (the −10% sentence labeled 0) and 1 false negative (the −2% sentence). Precision = 5/6 = 0.833, recall = 5/6 = 0.833 and F1 = 0.833, with a standard error of precision of √(0.833 × 0.167/6) = 0.152. The higher F1 is not evidence because the threshold was chosen by looking at the same ten labels it is scored on; one sentence moved from false negative to true positive, a change well inside one standard error. The threshold must be fixed on one labeled sample and scored on another, later one. The idf change shows that document frequencies depend on when the reference corpus was built: a corpus that includes filings written after the scoring date can give impairment a lower weight than a researcher at the scoring date could have computed. Idf must be refitted at each scoring date on documents available then.",
        "questions": [
            ('A 250-word paragraph contains 4 words from a positive list and 9 from a negative list. What is its net tone, defined as (P − N)/W?', '−2.0%', '−38.5%', '−3.6%', 'Net tone = (4 − 9)/250 = −0.020, or −2.0%. The figure −38.5% is the polarity (4 − 9)/(4 + 9) = −5/13, which divides by the sentiment words only. The figure −3.6% is the negative-word share 9/250, which ignores the positive words.'),
            ('Under tf-idf weighting with raw term counts and idf = ln(D/df), how can a document with more positive than negative words end up with a negative weighted tone?', 'Its negative words are rare in the reference corpus, so each one weighs more', 'Its positive words repeat inside the document, so each repeat weighs less', 'Its sentiment words are divided by their own count instead of the word total', 'The idf term multiplies each count by ln(D/df), so a negative word found in few reference documents can outweigh several common positive words: in the lesson, two uses of impairment (idf 2.81) outweigh five positive hits in Doc B. The weighting here has no within-document damping, so repeats are not down-weighted, and the denominator is still the total word count W.'),
            ('A sentiment classifier flags 12 sentences as negative, and 9 of them are labeled negative. The labeled sample contains 15 negative sentences in all. What is its F1 score?', '0.667', '0.675', '0.450', 'Precision = 9/12 = 0.75 and recall = 9/15 = 0.60, so F1 = 2(0.75)(0.60)/(0.75 + 0.60) = 0.90/1.35 = 0.667. The figure 0.675 is the arithmetic mean of precision and recall, which F1 is not; the harmonic mean is pulled toward the smaller of the two. The figure 0.450 is the product of precision and recall without the factor 2/(P + R).'),
            ('Tetlock (2007) finds that high media pessimism in a daily newspaper column predicts downward pressure on market prices followed by a reversion to fundamentals. What does the reversion suggest about the pessimism measure?', 'It behaved like noise-trader sentiment, not like news about fundamentals', 'It probably carried news about fundamentals that the market absorbed over several days', 'It may have forecast higher volatility, which lowered prices through a risk premium', 'A price move that reverses is a temporary pressure, which is how Tetlock reads his result: consistent with noise and liquidity traders, and inconsistent with pessimism as new fundamental information. Slow absorption of real news would show a continuation in the same direction, not a reversal. He also reports that his results are inconsistent with pessimism as a proxy for market volatility.'),
        ],
        "references": [
            ('Loughran & McDonald 2011 · When Is a Liability Not a Liability? Textual Analysis, Dictionaries, and 10-Ks', 'https://doi.org/10.1111/j.1540-6261.2010.01625.x'),
            ('Loughran & McDonald · Master Dictionary with Sentiment Word Lists (Software Repository for Accounting and Finance)', 'https://sraf.nd.edu/loughranmcdonald-master-dictionary/'),
            ('Tetlock 2007 · Giving Content to Investor Sentiment: The Role of Media in the Stock Market', 'https://doi.org/10.1111/j.1540-6261.2007.01232.x'),
            ('Araci 2019 · FinBERT: Financial Sentiment Analysis with Pre-trained Language Models', 'https://arxiv.org/abs/1908.10063'),
        ],
        "terms": [
            ('Net tone', "The count of positive words minus the count of negative words, divided by the document's total word count. Unlike polarity, it shrinks toward zero in long documents."),
            ('Inverse document frequency', 'The logarithm of the number of reference documents divided by the number that contain a word. Rare words get large weights; the reference corpus must be dated before the text being scored.'),
            ('F1 score', 'The harmonic mean of precision and recall. It is pulled toward the smaller of the two and should always be compared with a trivial baseline on the same labels.'),
        ],
    },
    {
        "id": '34.2',
        "part": 1,
        "title": 'Earnings-call transcripts: sections, speakers, evasiveness and event time',
        "objective": 'Measure tone by call section and speaker, build an evasiveness proxy and a peer-relative z-score with its uncertainty, and align a transcript-based signal with the time the transcript was actually available.',
        "principle": r"""Lesson 8.7 read a call for guidance and soft talk, quoted Matsumoto, Pronk and Roelofsen on the Q&A, and logged unanswered questions as open items. This lesson turns a transcript into dated, attributable measurements: tone by section and by speaker, a change against last quarter, an evasiveness proxy, a comparison with peers, and a timestamp that says when the text could have been used.

**The structure of a call.** A call has a **presentation**, in which executives read prepared remarks, and a **question-and-answer session (Q&A)**, in which analysts ask and executives answer. A transcript is a sequence of utterances, each with a speaker name, a role (executive, analyst or operator) and a section. Every measure in this lesson is computed on a slice of that sequence, so the slicing must be right:
- **Section boundary.** The operator's first call for questions usually marks the start of the Q&A. A boundary placed a few utterances late moves prepared text into the Q&A.
- **Speaker attribution.** A vendor transcript labels speakers; a transcript you build from audio needs speaker diarisation, the step that segments audio by speaker. Diarisation and attribution errors move words between executives and analysts, which contaminates exactly the gap measures below. Audit a sample by hand and report the error rate.

**What the research says about the two sections.** Matsumoto, Pronk and Roelofsen (2011) studied more than 10,000 call transcripts. Both segments carried information beyond the accompanying press release, but discussion periods were relatively more informative than presentations, and the difference was positively associated with analyst following. When performance was poor, managers disclosed more in the presentation, yet relatively more information came out in the discussion. Prepared remarks are written in advance; answers are not.

**Deception cues are weak evidence.** Larcker and Zakolyukina (2012) labeled calls as truthful or deceptive using later financial restatements, then built classifiers from word categories that psychological and linguistic research links to deception. Their out-of-sample performance was better than a random guess by 6–16%, and at least equivalent to models built on financial and accounting variables. Deceptive executives made more references to general knowledge, fewer non-extreme positive emotion words and fewer references to shareholder value; deceptive CEOs used more extreme positive emotion and fewer anxiety words. Two lessons follow. A 6–16% improvement over chance means many false alarms, so a cue is a reason to read, not a finding. And the label, a restatement, is known only years after the call, so a model trained on it must be trained on restatements already announced by the training date.

**Measures used in this course.** Net tone is $(P-N)/W$ as in Lesson 34.1. For a call in quarter $q$:
- section tone $T^{\text{pres}}_q$ and $T^{\text{QA}}_q$, and the change $\Delta T^{\text{QA}}_q=T^{\text{QA}}_q-T^{\text{QA}}_{q-1}$, in percentage points;
- the **tone gap** inside the Q&A, management tone minus analyst tone, which separates how executives answer from how the questions were framed;
- an **evasiveness proxy**: the share of management answers that contain no number. It is crude, since "margins should recover next year" contains no number and may still be a real answer, but it is transparent and cheap;
- a **peer z-score**, $z=(x-\bar x_{\text{peer}})/s_{\text{peer}}$, with $s_{\text{peer}}$ the sample standard deviation ($n-1$ in the denominator).

A z-score built on few peers is itself uncertain. For roughly normal data, the sample standard deviation has a relative standard error of about $1/\sqrt{2(n-1)}$, which is 21% with 12 peers and 29% with 7. The peer set is itself point in time: only peers whose calls had happened, and whose transcripts had arrived, by the decision time belong in it.

**Event time and publication time.** Three timestamps matter, and they differ:
- the **call time**, when listeners heard it;
- the **transcript availability time**, when the text reached you, which for a vendor transcript can be hours later;
- the **decision time**, when a trade could be placed.

A signal computed from a transcript is available only after the transcript is. Stamping it with the call time borrows the reaction of the people who listened live, which is look-ahead even though every word is genuine. When the call falls after the close, the first session that can reflect it is the next one, and the overnight gap belongs to the listeners, not to the transcript reader. Record every timestamp with its time zone, in one zone per market.

**Evidence.** Synthetic: every count, peer value, time and price in the worked example is invented. The findings about the two sections of a call and about deception cues are historical observations reported by Matsumoto, Pronk and Roelofsen (2011) and Larcker and Zakolyukina (2012), and the relative standard error of a sample standard deviation is a theoretical approximation for roughly normal data.""",
        "case": r"""Cedar Capital follows a fictional issuer, Cedar Semiconductor Inc. Every count below is synthetic; no real transcript is quoted.

**Step 1: tone by section.**

$$T^{\text{pres}}_{Q1}=\frac{60-24}{2400}=1.50\%,\qquad T^{\text{QA}}_{Q1}=\frac{45-36}{3000}=0.30\%,$$
$$T^{\text{pres}}_{Q2}=\frac{65-25}{2500}=1.60\%,\qquad T^{\text{QA}}_{Q2}=\frac{32-64}{3200}=-1.00\%.$$

The presentation barely moved (+0.10 points), while the Q&A tone fell by 1.30 points. The prepared remarks stayed upbeat; the unscripted part did not.

**Step 2: who drove the Q&A change.** Splitting the Q&A by role:
- Q1: analysts $(12-16)/1100=-0.3636\%$, management $(33-20)/1900=+0.6842\%$, a gap of 1.0478 points.
- Q2: analysts $(8-30)/1200=-1.8333\%$, management $(24-34)/2000=-0.5000\%$, a gap of 1.3333 points.

Both groups turned more negative. Management's own tone fell from +0.68% to −0.50%, so the fall is not only a change in how the analysts framed their questions.

**Step 3: evasiveness.** In Q1, 4 of 20 management answers contained no number (20.0%); in Q2, 9 of 18 did (50.0%). The change is +30.0 points. Treating answers as independent, its standard error is $\sqrt{0.2(0.8)/20+0.5(0.5)/18}=0.148$, so the change is about 2.0 standard errors. Answers within one call are not independent (one topic can draw several vague answers), so the true uncertainty is larger.

**Step 4: relative to peers.** Twelve fictional peers report this quarter, in this order, Q&A tone changes of −0.85, 0.40, −0.30, 0.25, −0.95, 0.10, −0.45, 0.55, −0.20, −0.70, 0.35 and −0.60 points. The desk's decision time is the transcript's arrival (Step 5), and by then only the first 7 peers had held their calls and had transcripts available; the other 5 reported later. The comparison may use only those 7. Their mean is −0.26 and their sample standard deviation is 0.5303, so
$$z=\frac{-1.30-(-0.26)}{0.5303}=-1.97.$$
With 7 peers the standard deviation has a relative standard error of about 29%, so a standard deviation one standard error higher or lower gives a z between −1.53 and −2.76. A backtest that used all 12 peers would report $z=-2.11$, using five calls that had not yet happened. The call is unusual among the peers known at the time, but "−1.97" carries more precision than the data support.

**Step 5: when could the transcript be used?** The call began at 17:00 local time, after the exchange's 16:00 close on day $t$; Cedar Semiconductor closed at 50.00. The next session opened at 47.50 and closed at 46.80. The vendor transcript reached the desk at 11:45 on day $t+1$, when the price was 47.00.
- A backtest that stamps the transcript signal at the call time books the close-to-close return, $46.80/50.00-1=-6.40\%$.
- The overnight gap, $-5.00\%$, happened before the transcript existed for the desk.
- A signal used at 11:45 could earn only $46.80/47.00-1=-0.43\%$ that day.

The same words, stamped at the wrong time, turn a 0.43% move into a 6.40% one.""",
        "workflow": r"""**Tools.** Store a transcript as one row per utterance with call id, utterance order, speaker, role, section, text and the transcript's availability timestamp. Then every measure is a group-by. The recipe below was checked with pandas 3.0 on a synthetic two-row transcript:

```python
import re
import pandas as pd

POSITIVE = {"improved", "strong", "record"}          # illustrative lists
NEGATIVE = {"loss", "decline", "weaker", "delay"}

utt = pd.DataFrame({
    "call_id": ["CEDR-Q2", "CEDR-Q2"],
    "section": ["qa", "qa"],
    "role": ["analyst", "executive"],
    "text": ["Why was demand weaker in May?", "Demand was weaker, but orders improved by 4% in June."],
    "available_at": pd.to_datetime(["2025-07-30 11:45", "2025-07-30 11:45"]).tz_localize("America/New_York"),
})

def counts(text):
    toks = re.findall(r"[a-z]+", text.lower())
    p = sum(t in POSITIVE for t in toks)
    n = sum(t in NEGATIVE for t in toks)
    return pd.Series({"P": p, "N": n, "W": len(toks), "has_number": bool(re.search(r"\d", text))})

df = pd.concat([utt, utt["text"].apply(counts)], axis=1)
g = df.groupby(["call_id", "section", "role"])[["P", "N", "W"]].sum()
g["net_tone"] = (g["P"] - g["N"]) / g["W"]
print(g)
answers = df[(df["section"] == "qa") & (df["role"] == "executive")]
print("share of answers with no number:", 1 - answers["has_number"].mean())
```

For calls you transcribe yourself, open-source speech-to-text and diarisation models produce the utterance table; their error rates on accented speech, cross-talk and telephone audio vary, so measure them on your own sample before relying on role labels.

**Diagnostics.**
- Hand-check the section boundary and speaker roles on a random sample of calls, and report the share of misattributed words.
- Compare each measure across vendors or transcription runs for the same call. A measure that moves when only the transcript source changes is measuring the transcript.
- Report peer z-scores with the number of peers available at the decision time, and recompute them with a robust scale (the median absolute deviation) to see how much one outlying peer drives them.
- Plot every signal against both the call time and the availability time. A signal whose apparent return depends on which timestamp you choose is a timing artefact until shown otherwise.

**Failure modes.**
- Treating the operator's or an investor-relations officer's script as management tone, or counting an analyst's quotation of the press release as analyst sentiment.
- Using a transcript-based signal from the call time, as in Step 5.
- Training a deception model on restatement labels that were announced after the training date.
- Comparing tone across firms whose calls differ in length and format without normalizing; a short Q&A gives few hits and a noisy tone.

**When the model fails.** The role split of Step 2 is only as good as the speaker labels. Suppose the desk had diarised the Q2 audio itself and attributed two analyst questions, 300 words with 1 positive and 12 negative words, to the chief financial officer. Measured management tone would fall to −0.9130% and analyst tone would rise to −1.2222%, so the Q2 gap would read 0.3092 points instead of 1.3333. Against Q1's 1.0478, the desk would report that the gap between management and analysts narrowed, when it widened, and that management's own tone fell by 1.5973 points rather than 1.1842: negative questions would be booked as negative answers. Nothing at the section level would warn, because the Q&A tone is still −1.00% and the peer z-score still −1.97; neither depends on roles. Only the attribution audit catches it: a hand check of the speaker labels on this call would find 9.4% of the Q&A words on the wrong side. Report that share with every role-based measure, and treat a gap measured on audio you diarised yourself as no better than the audit behind it.

**What to report.** For each call: the call time, the transcript source and its availability time, the section and role counts, each measure with the hit counts behind it, the peer set and its size, and the standard errors, plus the misattribution rate from your audit.""",
        "formula": 'T^{s}_q=\\frac{P^{s}_q-N^{s}_q}{W^{s}_q},\\qquad \\Delta T^{\\text{QA}}_q=T^{\\text{QA}}_q-T^{\\text{QA}}_{q-1},\\qquad z=\\frac{x-\\bar x_{\\text{peer}}}{s_{\\text{peer}}},\\qquad \\frac{\\text{SE}(s)}{s}\\approx\\frac{1}{\\sqrt{2(n-1)}}',
        "language": 'python',
        "code": r"""from math import sqrt

def tone(p, n, w):
    return (p - n) / w * 100

# Step 1: synthetic counts (positive, negative, words) by section and quarter.
pres1 = tone(60, 24, 2400)
qa1 = tone(45, 36, 3000)
pres2 = tone(65, 25, 2500)
qa2 = tone(32, 64, 3200)
print("Q1 presentation tone percent:", f"{pres1:.2f}")
print("Q1 Q&A tone percent:", f"{qa1:.2f}")
print("Q2 presentation tone percent:", f"{pres2:.2f}")
print("Q2 Q&A tone percent:", f"{qa2:.2f}")
print("Change in presentation tone, points:", f"{pres2 - pres1:.2f}")
d_qa = qa2 - qa1
print("Change in Q&A tone, points:", f"{d_qa:.2f}")

# Step 2: the Q&A split by role.
an1 = tone(12, 16, 1100)
mg1 = tone(33, 20, 1900)
an2 = tone(8, 30, 1200)
mg2 = tone(24, 34, 2000)
print("Q1 analyst tone percent:", f"{an1:.4f}")
print("Q1 management tone percent:", f"{mg1:.4f}")
print("Q1 tone gap, points:", f"{mg1 - an1:.4f}")
print("Q2 analyst tone percent:", f"{an2:.4f}")
print("Q2 management tone percent:", f"{mg2:.4f}")
print("Q2 tone gap, points:", f"{mg2 - an2:.4f}")

# Step 3: share of management answers with no number.
e1 = 4 / 20
e2 = 9 / 18
se_e = sqrt(e1 * (1 - e1) / 20 + e2 * (1 - e2) / 18)
print("Q1 answers without numbers percent:", f"{e1 * 100:.1f}")
print("Q2 answers without numbers percent:", f"{e2 * 100:.1f}")
print("Change in evasiveness, points:", f"{(e2 - e1) * 100:.1f}")
print("SE of the change, points:", f"{se_e * 100:.1f}")
print("Change over its SE:", f"{(e2 - e1) / se_e:.2f}")

# Step 4: peer z-score using only peers whose transcripts existed at the decision time.
peers = [-0.85, 0.40, -0.30, 0.25, -0.95, 0.10, -0.45, 0.55, -0.20, -0.70, 0.35, -0.60]
known = [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0]

def peer_stats(flags):
    n = 0
    tot = 0.0
    for k in range(len(peers)):
        n += flags[k]
        tot += flags[k] * peers[k]
    mean = tot / n
    ss = 0.0
    for k in range(len(peers)):
        ss += flags[k] * (peers[k] - mean) ** 2
    return [n, mean, sqrt(ss / (n - 1))]

ps = peer_stats(known)
n_known = ps[0]
m = ps[1]
sd = ps[2]
z = (d_qa - m) / sd
rel = 1 / sqrt(2 * (n_known - 1))
everyone = peer_stats([1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1])
print("Peers available at the decision time:", n_known)
print("Peer mean change, points:", f"{m:.2f}")
print("Peer sample SD, points:", f"{sd:.4f}")
print("Peer z-score:", f"{z:.2f}")
print("Relative SE of the peer SD percent:", f"{rel * 100:.1f}")
print("z if the SD is one SE higher:", f"{(d_qa - m) / (sd * (1 + rel)):.2f}")
print("z if the SD is one SE lower:", f"{(d_qa - m) / (sd * (1 - rel)):.2f}")
print("Look-ahead z with all 12 peers:", f"{(d_qa - everyone[1]) / everyone[2]:.2f}")

# Step 5: call after the close, transcript available at 11:45 the next day.
close_t = 50.00
open_t1 = 47.50
at_avail = 47.00
close_t1 = 46.80
print("Close-to-close return percent:", f"{(close_t1 / close_t - 1) * 100:.2f}")
print("Overnight gap percent:", f"{(open_t1 / close_t - 1) * 100:.2f}")
print("Return from transcript availability percent:", f"{(close_t1 / at_avail - 1) * 100:.2f}")

# When the model fails: 300 analyst words (1 positive, 12 negative) labelled as management in Q2.
mg2_bad = tone(24 + 1, 34 + 12, 2000 + 300)
an2_bad = tone(8 - 1, 30 - 12, 1200 - 300)
print("Diarisation error, Q2 management tone percent:", f"{mg2_bad:.4f}")
print("Diarisation error, Q2 analyst tone percent:", f"{an2_bad:.4f}")
print("Diarisation error, Q2 tone gap, points:", f"{mg2_bad - an2_bad:.4f}")
print("Diarisation error, change in management tone, points:", f"{mg2_bad - mg1:.4f}")
print("True change in management tone, points:", f"{mg2 - mg1:.4f}")
print("Diarisation error, misattributed Q&A words percent:", f"{300 / 3200 * 100:.1f}")""",
        "expected": None,
        "task": "In Q3, Cedar Semiconductor's Q&A has 3,400 words with 51 positive and 34 negative words, and 6 of 24 management answers contain no number. The twelve peers' Q&A tone changes this quarter, in reporting order, are −0.40, 0.20, 0.10, −0.15, 0.30, −0.05, 0.45, −0.25, 0.15, 0.05, −0.30 and 0.10 points; only the first eight had transcripts available when Cedar's transcript arrived. The Q3 call starts at 08:00, before the 09:30 open; the open is 51.00, the vendor transcript arrives at 13:20 when the price is 52.10, and the close is 52.40, against 50.00 at the previous close. Compute the Q3 Q&A tone and its change from Q2, the change in evasiveness and its standard error, the mean, sample standard deviation and z-score against the peers available at the decision time, and the z-score a backtest using all twelve would report, and the three returns of Step 5 (previous close to close, previous close to open, transcript arrival to close). Interpret: which part of the day's move could a transcript-based signal have earned, and how much weight does the z-score deserve?",
        "solution": "Q3 Q&A tone = (51 − 34)/3,400 = +0.50%, a change of +1.50 points from Q2's −1.00%. Evasiveness falls from 9/18 = 50.0% to 6/24 = 25.0%, a change of −25.0 points with standard error √(0.5 × 0.5/18 + 0.25 × 0.75/24) = 0.147, so about −1.7 standard errors, before allowing for dependence between answers. The eight peers available at 13:20 have a mean change of 0.025 points and a sample standard deviation of 0.2891, so z = (1.50 − 0.025)/0.2891 = 5.10; using all twelve, which a decision at 13:20 could not have done, gives mean 0.0167, standard deviation 0.2544 and z = 5.83. With 8 peers the standard deviation has a relative standard error of about 27%, which still leaves z above 4.0, so the rebound is large relative to the peers known at the time; but it follows the Q2 fall of 1.30 points, and part of it may be a return to normal rather than news. The day's close-to-close return is 52.40/50.00 − 1 = +4.80%, of which the move to the open was 51.00/50.00 − 1 = +2.00%, already earned by listeners before the transcript existed. From the transcript's arrival at 13:20 to the close, the return was 52.40/52.10 − 1 = +0.58%. A transcript-based signal could have earned at most that +0.58%, before costs; stamping it at 08:00 would credit it with the full +4.80%.",
        "questions": [
            ("A call's Q&A section has 2,800 words, 42 of them positive and 56 negative. Last quarter's Q&A net tone was +0.25%. By how much did the Q&A net tone change?", '−0.75 points', '−0.50 points', '−0.25 points', "This quarter's Q&A net tone is (42 − 56)/2,800 = −0.50%, so the change is −0.50 − 0.25 = −0.75 points. The figure −0.50 points reports this quarter's level, not the change. The figure −0.25 points adds last quarter's tone instead of subtracting it."),
            ('Which finding about the two parts of an earnings call do Matsumoto, Pronk and Roelofsen (2011) report?', 'The discussion was relatively more informative, especially when performance was poor', 'The presentation was relatively more informative, as managers disclosed more when it was poor', 'The presentation added information beyond the press release, while the discussion added little', 'In more than 10,000 transcripts, both segments added information beyond the press release, and discussion periods were relatively more informative than presentations. Managers did increase presentation disclosures when performance was poor, which makes the answer crediting the presentation tempting, but relatively more information still came out in the discussion in those quarters. The answer saying the discussion added little reverses the finding: both segments added information, the discussion relatively more.'),
            ("A call ends at 17:30, after the exchange's 16:00 close. A vendor transcript reaches the desk at 10:15 the next day, after the 09:30 open. From when can a signal computed from that transcript earn a return?", 'From the first trade the desk can make after 10:15 the next day', 'From the 09:30 open the next day, the first session after the call', 'From the 16:00 close on the call day, the last price before the call', "The signal exists only once the transcript has arrived, so the first usable price is after 10:15 the next day. The 09:30 open is the first price that can reflect the call, but it reflects the listeners' reaction, which the transcript reader could not use. The 16:00 close on the call day is before the call happened."),
            ("A firm's change in Q&A tone is −0.9 points. Sixteen peers' changes have a mean of −0.1 points and a sample standard deviation of 0.4 points. What is the firm's peer z-score?", '−2.0', '−2.25', '−8.0', 'z = (−0.9 − (−0.1))/0.4 = −0.8/0.4 = −2.0. The figure −2.25 divides −0.9 by 0.4 without subtracting the peer mean. The figure −8.0 divides by the standard error of the peer mean, 0.4/√16 = 0.1, which measures how precisely the mean is known, not how spread out the peers are.'),
        ],
        "references": [
            ("Matsumoto, Pronk & Roelofsen 2011 · What Makes Conference Calls Useful? The Information Content of Managers' Presentations and Analysts' Discussion Sessions", 'https://doi.org/10.2308/accr-10034'),
            ('Larcker & Zakolyukina 2012 · Detecting Deceptive Discussions in Conference Calls', 'https://doi.org/10.1111/j.1475-679X.2012.00450.x'),
        ],
        "terms": [
            ('Speaker diarisation', 'The step that splits recorded audio into segments by speaker, so each utterance can be attributed to an executive, an analyst or the operator.'),
            ('Evasiveness proxy', 'Here, the share of management answers that contain no number. It is transparent and crude: some real answers contain no number, and some vague ones do.'),
            ('Transcript availability time', 'When the text of a call reached the researcher. A signal computed from the transcript cannot be used before it, whatever time the call itself took place.'),
        ],
    },
    {
        "id": '34.3',
        "part": 1,
        "title": 'SEC filings: EDGAR keys, year-over-year text change and point-in-time XBRL facts',
        "objective": "Use EDGAR's submissions and XBRL endpoints with accession numbers and acceptance times as point-in-time keys, measure year-over-year change in a filing section with cosine, Jaccard and sentence-level similarity, and select the XBRL value that was knowable at a decision time.",
        "principle": r"""Lesson 5.22 built an evidence record for a filing and noted two traps in EDGAR's interfaces: the frames endpoint serves the last-filed fact, and the submissions object holds only recent filings. Lesson 2.21 separated period end, filing date and ingestion time. This lesson adds the keys that make a filing pipeline point in time, a measure of how much a filing's text changed, and the rule for choosing an XBRL value as of a date.

**What the EDGAR APIs provide.** The SEC's page describes RESTful JSON APIs on `data.sec.gov` that need no authentication or API keys. It also states: "Automated access must comply with SEC.gov's Privacy and Security Policy, as described in the Developer FAQs." Read those FAQs, current on your access date, for request headers and rates; this lesson does not restate them.
- **Submissions.** `/submissions/CIK##########.json`, with the 10-digit central index key (CIK) including leading zeros. It holds metadata such as current and former names, exchanges and tickers, and at least one year of filings or the 1,000 most recent, whichever is more. Older filings sit in additional files listed in the object.
- **XBRL.** `companyconcept` returns one company's disclosures of one tag, with a separate array of facts for each unit of measure; `companyfacts` returns all of a company's concepts; `frames` returns one fact per reporting entity, the one last filed that most closely fits a calendar period (`CY2019`, `CY2019Q1`, or `CY2019Q1I` for an instant). These APIs aggregate only facts in non-custom taxonomies (such as us-gaap, ifrs-full, dei and srt) that apply to the entire filing entity.
- **Timing.** The JSON is updated in real time as filings are disseminated, with a typical delay under a second for submissions and under a minute for XBRL, longer at peak times. Bulk ZIP files are recompiled nightly.

**The point-in-time key.** Every filing has an accession number. In the submissions object, parallel arrays give each filing's `accessionNumber`, `form`, `filingDate`, `reportDate` and `acceptanceDateTime`. Each XBRL fact carries `end` (and `start` for a duration), `val`, `accn`, `fy`, `fp`, `form` and `filed`, and some carry a `frame`. Three consequences follow:
- **The same period appears more than once.** A fiscal year's revenue is reported in its 10-K, again in any 10-K/A, and again as a comparative figure in later 10-Ks (an income statement that covers three fiscal years repeats it in the next two), each with its own `accn` and `filed`. Only one of those rows carries the `frame` label.
- **`filed` is a date, not a time.** A filing accepted after the close on day $t$ can have `filed` equal to $t$, yet it could not inform a decision at 15:30 that day; the date alone does not place a filing before or after the close. Join `accn` to the submissions object's `acceptanceDateTime` to place it in the session. The timestamp string ends with a time-zone suffix; confirm which zone it represents against the filing's index page before converting it to market time.
- **The frames endpoint answers "what is the value now?"** It is the right tool for today's cross-section and the wrong one for a backtest, because a later amendment or comparative silently replaces what was known then.

The as-of rule is: among facts for the period with availability time $a_i\le t$, take the one with the largest $a_i$.

**Sections and forms.** Text studies usually read the risk-factor section and management's discussion and analysis (MD&A). The SEC's Form 10-K places them in Item 1A, Risk Factors, and Item 7, Management's Discussion and Analysis of Financial Condition and Results of Operations. Compare like with like: a 10-K with the prior year's 10-K, and a 10-Q with the same quarter's 10-Q a year earlier. A 10-K/A is an amendment, not a new year, so its similarity to the original 10-K is not a year-over-year change.

**Lazy Prices.** Cohen, Malloy and Nguyen (2020), using the complete history of regular quarterly and annual filings by U.S. corporations, report that changes to the language and construction of financial reports have strong implications for firms' future returns and operations. In their sample, a portfolio that shorts "changers" and buys "non-changers" earns up to 188 basis points per month in alpha, and changes to 10-Ks predict future earnings, profitability, news announcements and even bankruptcies. They find no announcement effect, which they read as investor inattention. This course measures change with three standard tools, applied to term-count vectors $a,b$, term sets $A,B$ and sentence counts:
$$\cos(a,b)=\frac{a^\top b}{\|a\|\,\|b\|},\qquad J(A,B)=\frac{|A\cap B|}{|A\cup B|},\qquad S=\frac{2U}{n_{\text{old}}+n_{\text{new}}},$$
where $U$ is the number of sentences that appear unchanged in both years. The changed-sentence share is $1-S$. The thresholds below are this lesson's own, not the paper's.

**Text against XBRL.** XBRL tags give a value with its unit, period and filing; the SEC page says XBRL was first required in 2009 and is now often embedded in the HTML report as inline XBRL. Text extraction is still needed for everything not tagged in a standard taxonomy, for history before XBRL, and for the narrative itself. Its usual tripwires are section boundaries found by regular expressions, tables parsed as text, exhibits and boilerplate.

**Indonesia.** The Indonesia Stock Exchange's XBRL page says that submitting financial reports in XBRL has been mandatory since 2 November 2015, under the IDX Taxonomy 2014, and that the submission level for third-quarter 2019 reports reached 95% against 78% when it was first mandated. A panel built from IDX XBRL data therefore changes coverage over time; a backtest must know which issuers had XBRL data at each date.

**Evidence.** Synthetic: the risk-factor sections, term counts, sentence diffs, accession numbers and fact rows of the worked example are invented, so its numbers illustrate the method and measure nothing about real filers. The Lazy Prices findings on returns and future operations are historical observations reported by Cohen, Malloy and Nguyen (2020), and the descriptions of the EDGAR APIs, Form 10-K and IDX XBRL reporting come from the primary documents cited.""",
        "case": r"""Cedar Capital tracks a fictional U.S. filer, Cedar Semiconductor Inc. Its sections and facts below are synthetic, and the accession numbers are labelled fictional.

**Step 1: two risk-factor sections as term counts.** Over eight terms (supply, customer, tariff, litigation, cyber, liquidity, competition, regulation), last year's section has counts $a=(12, 8, 0, 3, 2, 4, 6, 5)$ and this year's $b=(10, 8, 6, 3, 5, 9, 6, 5)$.
- $a^\top b=300$, $\|a\|=17.2627$ and $\|b\|=19.3907$, so $\cos(a,b)=300/(17.2627\times19.3907)=0.8962$.
- Last year used 7 of the terms and this year all 8, so $J=7/8=0.875$.

The new tariff risk and the larger liquidity and cyber counts pull the cosine down; Jaccard sees only that one term appeared.

**Step 2: sentences.** Last year's section has 40 sentences and this year's 46. A sentence diff finds 31 unchanged; 3 were edited and are counted as changed, so 6 sentences were deleted and 12 added. Then $S=2(31)/(40+46)=0.7209$ and the changed-sentence share is 0.2791.

**Step 3: the changer flag.** With the desk's rule "cosine below 0.95", Cedar Semiconductor is a changer this year. The flag is only as good as the section extraction: if the parser had missed the new tariff paragraph, the cosine would be computed on the wrong text.

**Step 4: which revenue was knowable when.** The fictional fact rows for fiscal-year revenue, in USD million, are:
- FY2022, 10-K accepted at 08:15 on 21 February 2023: 760.0.
- FY2023, 10-K accepted at 16:42 on 20 February 2024, after the 16:00 close: 812.0.
- FY2023, 10-K/A accepted at 12:05 on 10 May 2024: 798.5.
- FY2023 again, as a comparative in the FY2024 10-K accepted on 18 February 2025: 798.5.

For decision A at 15:30 on 20 February 2024, the latest available annual revenue is FY2022's 760.0: the FY2023 10-K was accepted 72 minutes later. A rule based on the `filed` date alone would have admitted 812.0, because its filing date is that same day. For decision B on 1 March 2024 the value is 812.0, and for decision C on 1 June 2024 it is 798.5. The frames endpoint queried today returns 798.5 for FY2023.

**Step 5: the error in a derived feature.** Revenue growth as known on 1 March 2024 was $812.0/760.0-1=6.84\%$. A backtest that used today's FY2023 value would record $798.5/760.0-1=5.07\%$ for the same date, 1.78 points lower, because it borrowed an amendment filed ten weeks later. The amendment also moves the level by $798.5/812.0-1=-1.66\%$.""",
        "workflow": r"""**Tools.** `requests` for the JSON, `pandas` for the fact table, and a pure as-of function that you can test offline. The recipe was checked with pandas 3.0; its fact rows are fictional but shaped like the `companyconcept` unit arrays:

```python
import time
import requests
import pandas as pd

HEADERS = {"User-Agent": "Cedar Research research@example.org"}   # placeholder contact

def get_json(url, pause=0.5):
    # One request, then a pause. Follow the SEC Developer FAQs current on your access date.
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    time.sleep(pause)
    return r.json()

def submissions(cik):
    return get_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")

def concept(cik, tag):
    return get_json(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{int(cik):010d}/us-gaap/{tag}.json")

ZONE = "America/New_York"   # market time; confirm the acceptance timestamps' zone before localizing

def as_of(facts, end, decision, available_col="accepted"):
    # Latest value for one period end among rows accepted at or before the decision time.
    ok = facts[(facts["end"] == end) & (facts[available_col] <= decision)]
    return None if ok.empty else ok.sort_values(available_col).iloc[-1]

facts = pd.DataFrame([   # fictional rows; real ones come from concept(cik, tag)["units"]["USD"]
    {"end": "2023-12-31", "val": 812.0, "accn": "FICTIONAL-24-000011", "form": "10-K", "filed": "2024-02-20"},
    {"end": "2023-12-31", "val": 798.5, "accn": "FICTIONAL-24-000052", "form": "10-K/A", "filed": "2024-05-10"},
])
filings = pd.DataFrame({   # fictional; real arrays come from submissions(cik)["filings"]["recent"]
    "accessionNumber": ["FICTIONAL-24-000011", "FICTIONAL-24-000052"],
    "acceptanceDateTime": ["2024-02-20T16:42:10.000Z", "2024-05-10T12:05:31.000Z"],
})
facts = facts.merge(filings, left_on="accn", right_on="accessionNumber", how="left")
facts["accepted"] = pd.to_datetime(facts["acceptanceDateTime"].str.rstrip("Z")).dt.tz_localize(ZONE)
for d in ["2024-02-20 15:30", "2024-02-20 16:00", "2024-03-01 16:00", "2024-06-01 16:00"]:
    row = as_of(facts, "2023-12-31", pd.Timestamp(d, tz=ZONE))
    print(d, None if row is None else (row["val"], row["form"]))
```

The recipe keys on acceptance time by default, so the 10-K accepted at 16:42 is excluded from decisions at or before that day's close. A test of `filed <= d` on the date-only field would admit it into the 15:30 decision; if only `filed` is available, use `filed < d`, which drops every same-day filing and so also ignores a pre-open filing for a decision later that day. For text, download the primary document named in the submissions arrays, strip markup, locate the item headings, and keep the raw file with a hash beside the extracted section. Similarity on term counts is `sklearn.metrics.pairwise.cosine_similarity` on a `CountVectorizer` matrix; a sentence diff is `difflib.SequenceMatcher` on lists of normalized sentences.

**Diagnostics.**
- Count facts per (CIK, tag, period end). More than one row is normal; choose among them only by availability time, never by "latest".
- Re-run the pipeline as of three past dates and compare with a run as of today. Every difference should trace to a later filing with its accession number.
- Check section extraction on a hand-labelled sample: the share of filings where the risk-factor section is empty, truncated or swallowed the next item.
- Plot the cross-section of similarity scores by year. A jump in the whole distribution usually means a parser change, a form change or a new disclosure rule, not a change in firms.

**Failure modes.**
- Using `frames` or the latest `companyfacts` value in a backtest.
- Comparing a 10-K/A with its 10-K, or a 10-Q with the previous quarter's 10-Q, as if either were a year-over-year change.
- Reading only the first submissions object and concluding that an older filing does not exist.
- Treating a date-only `filed` field as if it said the filing came before the open.

**When the model fails.** The changer flag of Step 3 is only as good as the section the parser hands it. Suppose this year's new risk language sits in one final paragraph under its own sub-heading, which the extractor mistakes for the start of the next item, so it stops there. If that paragraph held only the tariff terms, the extracted counts would be (10, 8, 0, 3, 5, 9, 6, 5), the cosine 0.9425, and the flag would survive. If it also held the added cyber and liquidity language, the counts would be (10, 8, 0, 3, 2, 4, 6, 5): the cosine rises from 0.8962 to 0.9959, Jaccard rises to 1.000, and Cedar Semiconductor becomes a non-changer in the year its risk factors changed. A length check would not catch this: the truncated section has 38 term hits against last year's 40, while the full section has 52. What catches it is the hand-labelled sample of extracted sections in the diagnostics above, together with a rule that every extracted section must end at the next item heading of the form; a section that ends at any other heading was cut short.

**What to report.** For every extracted value: CIK, form, accession number, acceptance time with its zone, period start and end, unit, and the rule that selected it. For every similarity score: the two accession numbers, the section extractor's version and the measure.""",
        "formula": '\\cos(a,b)=\\frac{a^\\top b}{\\|a\\|\\,\\|b\\|},\\qquad J(A,B)=\\frac{|A\\cap B|}{|A\\cup B|},\\qquad 1-S=1-\\frac{2U}{n_{\\text{old}}+n_{\\text{new}}},\\qquad v(t)=v_{i^*},\\ \\ i^*=\\arg\\max_{i:\\,a_i\\le t}a_i',
        "language": 'python',
        "code": r"""from math import sqrt

# Step 1: term counts for supply, customer, tariff, litigation, cyber, liquidity, competition, regulation.
a = [12, 8, 0, 3, 2, 4, 6, 5]
b = [10, 8, 6, 3, 5, 9, 6, 5]

def similarity(x, y):
    dot = 0.0
    nx = 0.0
    ny = 0.0
    both = 0
    either = 0
    for k in range(len(x)):
        dot += x[k] * y[k]
        nx += x[k] * x[k]
        ny += y[k] * y[k]
        if x[k] > 0 and y[k] > 0:
            both += 1
        if x[k] > 0 or y[k] > 0:
            either += 1
    return [dot, sqrt(nx), sqrt(ny), dot / (sqrt(nx) * sqrt(ny)), both / either]

s = similarity(a, b)
print("Dot product:", f"{s[0]:.0f}")
print("Norm of last year:", f"{s[1]:.4f}")
print("Norm of this year:", f"{s[2]:.4f}")
print("Cosine similarity:", f"{s[3]:.4f}")
print("Jaccard similarity:", f"{s[4]:.3f}")

# Step 2: sentence-level similarity.
n_old = 40
n_new = 46
unchanged = 31
edited = 3
print("Sentences deleted:", n_old - unchanged - edited)
print("Sentences added:", n_new - unchanged - edited)
sent_sim = 2 * unchanged / (n_old + n_new)
print("Sentence similarity S:", f"{sent_sim:.4f}")
print("Changed-sentence share:", f"{1 - sent_sim:.4f}")

# Step 3: the desk's changer rule.
print("Changer flag (cosine below 0.95):", s[3] < 0.95)

# Step 4: fact rows [period end, availability as yyyymmddhhmm, value in USD million].
facts = [[20221231, 202302210815, 760.0],
         [20231231, 202402201642, 812.0],
         [20231231, 202405101205, 798.5],
         [20231231, 202502181705, 798.5]]

def latest_annual(t):
    best_time = 0
    best_val = -1.0
    for f in facts:
        if f[1] <= t and f[1] > best_time:
            best_time = f[1]
            best_val = f[2]
    return best_val

def as_of(end, t):
    best_time = 0
    best_val = -1.0
    for f in facts:
        if f[0] == end and f[1] <= t and f[1] > best_time:
            best_time = f[1]
            best_val = f[2]
    return best_val

print("Decision A, latest annual revenue:", latest_annual(202402201530))
print("Decision A, FY2023 revenue by filing date alone:", as_of(20231231, 202402202359))
print("Decision B, FY2023 revenue:", as_of(20231231, 202403011000))
print("Decision C, FY2023 revenue:", as_of(20231231, 202406011000))
print("Today, FY2023 revenue:", as_of(20231231, 209912312359))

# Step 5: growth as known then against growth from today's data.
pit = as_of(20231231, 202403011000) / as_of(20221231, 202403011000) - 1
late = as_of(20231231, 209912312359) / as_of(20221231, 209912312359) - 1
print("Growth known on decision B percent:", f"{pit * 100:.2f}")
print("Growth from today's data percent:", f"{late * 100:.2f}")
print("Look-ahead error, points:", f"{(late - pit) * 100:.2f}")
print("Amendment change in level percent:", f"{(798.5 / 812.0 - 1) * 100:.2f}")

# When the model fails: the extractor stops at a sub-heading inside the section.
b_tariff = [10, 8, 0, 3, 5, 9, 6, 5]
b_cut = [10, 8, 0, 3, 2, 4, 6, 5]
st = similarity(a, b_tariff)
sc = similarity(a, b_cut)
print("Truncated, tariff terms lost, cosine:", f"{st[3]:.4f}")
print("Truncated, whole new paragraph lost, cosine:", f"{sc[3]:.4f}")
print("Truncated, whole new paragraph lost, Jaccard:", f"{sc[4]:.3f}")
print("Truncated, changer flag:", sc[3] < 0.95)
print("Term hits, last year:", sum(a))
print("Term hits, truncated this year:", sum(b_cut))
print("Term hits, full this year:", sum(b))""",
        "expected": None,
        "task": "Next year, Cedar Semiconductor's risk-factor section has counts (9, 8, 6, 2, 5, 9, 7, 5) against this year's (10, 8, 6, 3, 5, 9, 6, 5); this year's section has 46 sentences, next year's 47, and 44 are unchanged. Compute the cosine and Jaccard similarities, the changed-sentence share and the flag under the 0.95 rule. Then extend the fact table: the FY2024 10-K is accepted at 17:05 on 18 February 2025 with revenue of 845.0, and the FY2025 10-K, accepted on 17 February 2026, restates FY2024 revenue to 851.0 as a comparative. Find the FY2024 value known at 15:00 on 18 February 2025, at 10:00 on 19 February 2025 and on 1 March 2026, and the FY2024 growth over FY2023 as known on 19 February 2025 and as computed from data on 1 March 2026. Explain why the frames endpoint is the wrong source for the 2025 decision and why the flag for next year differs from this year's.",
        "solution": "Cosine: a = (10, 8, 6, 3, 5, 9, 6, 5) and b = (9, 8, 6, 2, 5, 9, 7, 5) give a·b = 90 + 64 + 36 + 6 + 25 + 81 + 42 + 25 = 369, ‖a‖ = √376 = 19.3907 and ‖b‖ = √365 = 19.1050, so the cosine is 369/(19.3907 × 19.1050) = 0.9961. All eight terms appear in both years, so Jaccard = 8/8 = 1.000. S = 2 × 44/(46 + 47) = 0.9462 and the changed-sentence share is 0.0538. The cosine is above 0.95, so Cedar Semiconductor is a non-changer next year: the section kept this year's new tariff, cyber and liquidity language almost unchanged, whereas this year's flag came from adding it. At 15:00 on 18 February 2025 no FY2024 value exists, because the 10-K was accepted at 17:05, after the close; the latest annual figure is FY2023's 798.5 from the 10-K/A. At 10:00 on 19 February 2025 the value is 845.0, and on 1 March 2026 it is 851.0 from the FY2025 10-K comparative. Growth known on 19 February 2025 is 845.0/798.5 − 1 = 5.82%; growth computed from 1 March 2026 data is 851.0/798.5 − 1 = 6.57%, 0.75 points higher. The frames endpoint returns the last-filed fact, which for FY2024 is the 851.0 comparative filed a year later, so using it for a February 2025 decision is look-ahead; the decision must select by acceptance time from the companyconcept rows.",
        "questions": [
            ('Two sections have term-count vectors a = (3, 0, 4) and b = (3, 4, 0). What is their cosine similarity?', '0.36', '0.33', '0.18', "a·b = 9 and both norms are 5, so the cosine is 9/(5 × 5) = 0.36. The figure 0.33 is the Jaccard similarity of the term sets, 1 shared term out of 3 used. The figure 0.18 divides the dot product by the sum of the squared norms, 9/(25 + 25), instead of their product's square root."),
            ("A backtest calls EDGAR's frames endpoint in 2026 to get each company's FY2023 revenue for a rebalancing in March 2024. Why does this introduce look-ahead?", 'It returns the last-filed fact, which may come from a filing made after March 2024', 'It returns the period that best fits a calendar year, which may differ from a fiscal year', 'It includes custom tags, which a company can redefine in any of its later filings', 'The frames API aggregates one fact per entity, the one last filed that most closely fits the requested period, so an amendment or a later comparative replaces what was known in March 2024. Calendar alignment is a real caveat, but it misaligns periods rather than leaking later information. The XBRL APIs aggregate only non-custom taxonomies, so custom tags are not included.'),
            ("Last year's MD&A had 50 sentences and this year's has 60; a sentence diff finds 40 unchanged. Using S = 2U/(n_old + n_new), what is the changed-sentence share?", '0.273', '0.200', '0.333', 'S = 2 × 40/(50 + 60) = 80/110 = 0.727, so the changed share is 1 − 0.727 = 0.273. The figure 0.200 is 1 − 40/50, which ignores the 20 new sentences. The figure 0.333 is 1 − 40/60, which ignores the 10 deleted ones.'),
            ("A company's FY2023 revenue was 812.0 in its 10-K filed on 20 February 2024 and 798.5 in a 10-K/A filed on 10 May 2024. Which value is point-in-time correct for a decision on 1 April 2024?", '812.0, from the 10-K filed on 20 February 2024', '798.5, the restated value from the later 10-K/A', 'Neither, until the 10-K/A has settled the figure', 'On 1 April 2024 only the 10-K had been filed, so 812.0 is what the market knew, and it is the value a backtest must use. The 798.5 restatement became available on 10 May, after the decision. Waiting for a later filing is not an option for a decision taken on 1 April, and nothing on that date signalled that an amendment would come.'),
        ],
        "references": [
            ('U.S. SEC · EDGAR Application Programming Interfaces (APIs)', 'https://www.sec.gov/search-filings/edgar-application-programming-interfaces'),
            ('Cohen, Malloy & Nguyen 2020 · Lazy Prices', 'https://doi.org/10.1111/jofi.12885'),
            ('U.S. SEC · Form 10-K and its General Instructions', 'https://www.sec.gov/files/form10-k.pdf'),
            ('Indonesia Stock Exchange · XBRL for listed companies', 'https://www.idx.id/en/listed-companies/xbrl/'),
        ],
        "terms": [
            ('Accession number', "The identifier EDGAR gives each filing. Each XBRL fact carries the accession number of the filing that reported it, which links the value to that filing's acceptance time."),
            ('Acceptance time', 'When EDGAR accepted a filing. Unlike the filing date, it says whether the filing arrived before or after the close, so it is the availability key for intraday decisions.'),
            ('Changer', 'A firm whose filing section changed more than a chosen threshold from the comparable filing a year earlier, measured here by cosine similarity of term counts.'),
        ],
    },
    {
        "id": '34.4',
        "part": 1,
        "title": 'Document embeddings: pooling, cosine search, chunking and cutoff leakage',
        "objective": "Build sentence vectors by mean pooling, rank documents by cosine similarity and explain when normalization changes the ranking, chunk long filings for a fixed-length model, and measure how much of a backtest falls inside a pre-trained model's training window.",
        "principle": r"""Lessons 34.1 and 34.3 represented text as counts over a vocabulary. Counts are transparent, but every word is its own axis: "supplier delays" and "vendor bottlenecks" share no word, so their cosine similarity is zero. An embedding maps text to a dense vector in which related words and sentences lie close together. This lesson covers how such vectors are made, compared and stored, and the leakage that comes with pre-trained models.

**Word vectors.** Mikolov et al. (2013) proposed two model architectures for learning continuous vector representations of words from very large data sets, reporting large accuracy gains on a word-similarity task at much lower computational cost; they learned high-quality vectors from a 1.6-billion-word data set in less than a day. The skip-gram idea is the one to keep: train each word's vector to predict the words around it. Words that appear in similar contexts end up with similar vectors, so *supplier* and *vendor* move together even though they never co-occur. Each word gets one vector, whatever the sentence.

**Contextual vectors.** BERT (Devlin et al. 2019) pre-trains deep bidirectional representations from unlabeled text by conditioning on both left and right context in every layer, and can then be fine-tuned with one additional output layer. The vector of *liability* in "deferred tax liability" differs from its vector in "product liability claims". The BERT-style checkpoints used in this course accept at most 512 token positions, as their configuration files state, so long documents must be split.

**Sentence vectors.** To compare two sentences, BERT reads both together, so search over many sentences means running the network on every pair. Reimers and Gurevych (2019) report that finding the most similar pair among 10,000 sentences takes about 50 million inference computations, roughly 65 hours, with BERT. Their Sentence-BERT (SBERT) modifies the network with siamese and triplet structures so that each sentence gets its own embedding, compared by cosine similarity; the search drops to about 5 seconds while keeping BERT's accuracy. A common way to turn token vectors $h_1,\dots,h_m$ into one sentence vector is **mean pooling**, $e=\tfrac1m\sum_{j}h_j$.

**Cosine, dot product and normalization.** For vectors $u$ and $v$,
$$\cos(u,v)=\frac{u^\top v}{\|u\|\,\|v\|}=\hat u^\top\hat v,\qquad \hat u=\frac{u}{\|u\|}.$$
A raw dot product grows with vector length, so a long vector can outrank a better-aligned short one. After every vector is scaled to unit length, the dot product equals the cosine, and ranking by either gives the same order. Whether a model's vectors are meant to be compared by cosine or by dot product is part of its documentation; mixing the two changes the nearest neighbours.

**Domain adaptation.** Huang, Wang and Yang (2023) develop a FinBERT adapted to the finance domain. On researcher-labeled sentences from analyst reports, they find that it substantially outperforms the Loughran–McDonald dictionary and other machine-learning algorithms, including naïve Bayes, support vector machines, random forests, convolutional networks and LSTMs, in sentiment classification, with the advantage largest when the training sample is small and in texts with financial words that are rare in general text. They also report that other approaches underestimate the textual informativeness of earnings calls by at least 18%. This is a different model from Araci's FinBERT in Lesson 34.1; name the authors and the checkpoint every time.

**Nearest neighbours and peers.** Once every document is a vector, "which firms describe themselves like this one?" is a nearest-neighbour query, and its answers, recomputed each year from that year's filings, give each firm its own point-in-time set of textual peers. Exact search is a matrix product of unit vectors; for millions of chunks, approximate nearest-neighbour indexes trade a little recall for speed, and that recall should be measured.

**Chunking long filings.** A 10-K section runs to thousands of tokens. Split it into windows of $L$ tokens that overlap by $o$, so the stride is $L-o$ and a section of $n$ tokens needs $\lceil (n-L)/(L-o)\rceil+1$ chunks. Keep each chunk's section, accession number and character offsets, so a neighbour can be traced back to its source text (Lesson 5.22).

**Pre-trained models have seen the future.** A model trained on text up to 2024 carries 2020–2024 events in its weights. In a 2019 backtest, the vector for a company name or a phrase such as "supply shortage" can encode what happened next; Lesson 8.22 described how language models recall data from their training period. Two dates bound every model:
- the **training-data cutoff**: the backtest months on or before it may be contaminated, and their share is the overlap;
- the **release date**: before it, nobody could have run the model, so a strategy that uses it earlier is not implementable, even if no future text leaked into it.

A clean test needs a model whose cutoff and release both precede the first decision date, or a backtest that starts after both.

**Evidence.** Synthetic: the token, sentence and query vectors are hand-built three-dimensional stand-ins, so the rankings illustrate the geometry and say nothing about any real model. The speed and accuracy figures quoted for word2vec, Sentence-BERT and FinBERT are the experimental results their authors report, and the checkpoint's token limits come from its configuration and library settings.""",
        "case": r"""Cedar Capital's research team tests a sentence search on synthetic text. The three-dimensional vectors below are hand-built for the exercise; real models use hundreds of dimensions (384 for the small checkpoint in the recipe).

**Step 1: mean pooling.** The sentence "Supplier delays cut chip shipments" is reduced to three content tokens with vectors supplier $(0.9, 0.3, 0.0)$, delays $(0.7, 0.4, 0.2)$ and shipments $(0.2, 0.8, 0.1)$. Their mean is $e_1=(0.6, 0.5, 0.1)$.

**Step 2: four sentences and their similarities.** The other synthetic sentences are $e_2$ "Vendor bottlenecks reduced deliveries across all segments" $(1.5, 0.6, 0.6)$, $e_3$ "The board approved a share buyback" $(0.1, 0.2, 0.9)$ and $e_4$ "Revenue rose on strong demand" $(0.3, 0.8, 0.2)$. The norms are 0.7874, 1.7234, 0.9274 and 0.8775. The cosine similarities are:
- $e_1$ with $e_2$: 0.9285; with $e_3$: 0.3424; with $e_4$: 0.8684.
- $e_2$ with $e_3$: 0.5068; with $e_4$: 0.6943.
- $e_3$ with $e_4$: 0.4547.

The two supply sentences are closest, although they share no word.

**Step 3: a query, and what normalization changes.** The query "Shipments slipped because of supplier problems" has vector $q=(0.7, 0.6, 0.1)$, with norm 0.9274.
- Raw dot products: $q^\top e_1=0.73$, $q^\top e_2=1.47$, $q^\top e_3=0.28$, $q^\top e_4=0.71$. The ranking is $e_2, e_1, e_4, e_3$.
- Cosines: 0.9997, 0.9198, 0.3256 and 0.8725. The ranking is $e_1, e_2, e_4, e_3$.

The long vector $e_2$ wins the dot product only because of its length; after normalization, the almost parallel $e_1$ is the nearest neighbour.

**Step 4: chunking.** A synthetic risk-factor section has 3,000 tokens. The example model in the recipe below, all-MiniLM-L6-v2, truncates input at `max_seq_length` = 256 tokens, two of which are its special tokens, so a chunk can hold at most 254 tokens of text. With 250-token chunks and an overlap of 25, the stride is 225, and the section needs $\lceil 2750/225\rceil+1=14$ chunks. The last starts at token 2,925, so it holds the section's final 75 tokens.

**Step 5: training-cutoff leakage.** The desk plans a monthly backtest from January 2019 to December 2023, 60 months. Three candidate models:
- **Model A:** training data to June 2024, released September 2024. All 60 backtest months are inside its training window, an overlap of 100%, and it did not exist during any of them.
- **Model B:** training data to December 2018. Overlap 0%.
- **Model C:** training data to June 2021. The 30 months from January 2019 to June 2021 are inside its window, an overlap of 50%.

Only Model B, provided it was also released before January 2019, gives a backtest without this leakage. With Model C, report results separately for the 30 possibly contaminated months and the 30 clean ones; with Model A, the backtest measures memory as much as skill.""",
        "workflow": r"""**Tools.** `sentence-transformers` for sentence vectors, numpy for exact search. The recipe was run with sentence-transformers 6.3.0 and torch 2.15.0 on the public checkpoint below, pinned to the commit it was run with; replace it with the model you have validated, and pin its revision so the vectors can be reproduced:

```python
import numpy as np
from sentence_transformers import SentenceTransformer, util

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"   # commit hash; pin the one you validated
model = SentenceTransformer(MODEL_ID, revision=REVISION)
print("truncates after", model.max_seq_length, "tokens")

sentences = [                           # synthetic text
    "Supplier delays cut chip shipments.",
    "Vendor bottlenecks reduced deliveries across all segments.",
    "The board approved a share buyback.",
    "Revenue rose on strong demand.",
]
emb = model.encode(sentences, normalize_embeddings=True)
print(emb.shape)
print(np.round(util.cos_sim(emb, emb).numpy(), 3))

query = model.encode(["Shipments slipped because of supplier problems."], normalize_embeddings=True)
print(util.semantic_search(query, emb, top_k=2))
```

With `normalize_embeddings=True` every vector has unit length, so dot products are cosines. The model silently truncates text longer than `max_seq_length`, which can be shorter than the position limit in its configuration: for this checkpoint it prints 256, against 512 positions. Chunk to that length minus the special tokens, using `model.tokenizer` to count tokens, and store one vector per chunk with its accession number, section and offsets. For a store of millions of chunks, an approximate index such as FAISS replaces the exact matrix product; measure its recall against exact search on a sample.

**Diagnostics.**
- Check that neighbours make sense on a labelled set of pairs (same topic, different topic), and report how often the true pair ranks first.
- Re-encode a sample with the pinned revision and confirm the vectors match to floating-point tolerance; a changed tokenizer or revision changes every vector.
- Compare cosine and dot-product rankings. If they disagree often, vector length carries information (often text length), and you must decide which comparison the model was trained for.
- For every backtest, write the model's training-data cutoff and release date beside the first decision date, and report the overlap share.

**Failure modes.**
- Embedding a whole 10-K with a model that truncates after a few hundred tokens, so the vector describes only the cover page.
- Mixing vectors from two model revisions in one index.
- Using a 2024 model for a 2019 backtest and reading the result as skill.
- Treating a nearest neighbour as evidence without reading the chunk it points to.

**When the model fails.** An index assumes that the stored vectors and the query come from the same vector space. Suppose the desk loaded the model without pinning its revision, and an update between building the index and running the query changed that space. As a stylised stand-in for such drift, let the update rotate the first two coordinates, with cosine 0.8 and sine 0.6. The query is then encoded as (0.20, 0.90, 0.10), and its cosines with the stored vectors are 0.7943, 0.5631, 0.3372 and 0.9831: the top match becomes e4, "Revenue rose on strong demand", while the supply sentence e1 falls from 0.9997 to 0.7943. Neither revision is wrong on its own. A rotation preserves every angle, so with the query and the index both encoded by the new revision, e1 is back at 0.9997, and each revision passes its own neighbour tests. The failure lies only in mixing them, which is why the re-encoding diagnostic above is the one that catches it: encode stored texts again and compare each new vector with the stored one. Here the same query text gives two vectors with a cosine of 0.8023 instead of 1 to floating-point tolerance, which flags the change before any search result is trusted.

**What to report.** The model id, revision, release date and training-data cutoff; the pooling and normalization; the chunk length, overlap and truncation limit; the overlap share of the backtest; and neighbour accuracy on a labelled sample.""",
        "formula": 'e=\\frac{1}{m}\\sum_{j=1}^{m}h_j,\\qquad \\cos(u,v)=\\frac{u^\\top v}{\\|u\\|\\,\\|v\\|},\\qquad n_{\\text{chunks}}=\\left\\lceil\\frac{n-L}{L-o}\\right\\rceil+1,\\qquad \\text{overlap}=\\frac{\\#\\{\\text{months}\\le\\text{cutoff}\\}}{\\#\\{\\text{months}\\}}',
        "language": 'python',
        "code": r"""from math import sqrt, ceil

def dot(u, v):
    return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

def norm(u):
    return sqrt(dot(u, u))

def cosine(u, v):
    return dot(u, v) / (norm(u) * norm(v))

# Step 1: mean pooling of three token vectors.
t1 = [0.9, 0.3, 0.0]
t2 = [0.7, 0.4, 0.2]
t3 = [0.2, 0.8, 0.1]
e1 = [(t1[0] + t2[0] + t3[0]) / 3, (t1[1] + t2[1] + t3[1]) / 3, (t1[2] + t2[2] + t3[2]) / 3]
print("Mean-pooled vector:", f"{e1[0]:.2f}", f"{e1[1]:.2f}", f"{e1[2]:.2f}")

# Step 2: four synthetic sentence vectors.
e2 = [1.5, 0.6, 0.6]
e3 = [0.1, 0.2, 0.9]
e4 = [0.3, 0.8, 0.2]
print("Norms:", f"{norm(e1):.4f}", f"{norm(e2):.4f}", f"{norm(e3):.4f}", f"{norm(e4):.4f}")
print("Cosine e1-e2:", f"{cosine(e1, e2):.4f}")
print("Cosine e1-e3:", f"{cosine(e1, e3):.4f}")
print("Cosine e1-e4:", f"{cosine(e1, e4):.4f}")
print("Cosine e2-e3:", f"{cosine(e2, e3):.4f}")
print("Cosine e2-e4:", f"{cosine(e2, e4):.4f}")
print("Cosine e3-e4:", f"{cosine(e3, e4):.4f}")

# Step 3: a query ranked by dot product and by cosine.
q = [0.7, 0.6, 0.1]
print("Query norm:", f"{norm(q):.4f}")
print("Dot products:", f"{dot(q, e1):.2f}", f"{dot(q, e2):.2f}", f"{dot(q, e3):.2f}", f"{dot(q, e4):.2f}")
print("Cosines:", f"{cosine(q, e1):.4f}", f"{cosine(q, e2):.4f}", f"{cosine(q, e3):.4f}", f"{cosine(q, e4):.4f}")

def best(scores):
    top = 0
    for k in range(len(scores)):
        if scores[k] > scores[top]:
            top = k
    return top + 1

print("Top match by dot product: e", best([dot(q, e1), dot(q, e2), dot(q, e3), dot(q, e4)]))
print("Top match by cosine: e", best([cosine(q, e1), cosine(q, e2), cosine(q, e3), cosine(q, e4)]))
print("Cosine to top dot-product match:", f"{cosine(q, e2):.4f}")
print("Cosine to top cosine match:", f"{cosine(q, e1):.4f}")

# Step 4: chunking a 3,000-token section into 250-token windows with 25 overlap.
n_tok = 3000
length = 250
overlap = 25
stride = length - overlap
chunks = ceil((n_tok - length) / stride) + 1
print("Stride:", stride)
print("Chunks needed:", chunks)
print("Last chunk ends at token:", (chunks - 1) * stride + length)

# Step 5: share of backtest months on or before each model's training cutoff.
start = 2019 * 12 + 1
end = 2023 * 12 + 12

def overlap_share(cutoff):
    inside = 0
    for mth in range(start, end + 1):
        if mth <= cutoff:
            inside += 1
    return inside / (end - start + 1)

print("Backtest months:", end - start + 1)
print("Overlap, model A percent:", f"{overlap_share(2024 * 12 + 6) * 100:.1f}")
print("Overlap, model B percent:", f"{overlap_share(2018 * 12 + 12) * 100:.1f}")
print("Overlap, model C percent:", f"{overlap_share(2021 * 12 + 6) * 100:.1f}")

# When the model fails: an unpinned update rotates the first two coordinates (cos 0.8, sin 0.6).
c = 0.8
s = 0.6

def rotate(u):
    return [c * u[0] - s * u[1], s * u[0] + c * u[1], u[2]]

q2 = rotate(q)
print("Drifted query vector:", f"{q2[0]:.2f}", f"{q2[1]:.2f}", f"{q2[2]:.2f}")
print("Drifted query, cosine to stored e1:", f"{cosine(q2, e1):.4f}")
print("Drifted query, cosine to stored e2:", f"{cosine(q2, e2):.4f}")
print("Drifted query, cosine to stored e3:", f"{cosine(q2, e3):.4f}")
print("Drifted query, cosine to stored e4:", f"{cosine(q2, e4):.4f}")
print("Drifted query, top match: e", best([cosine(q2, e1), cosine(q2, e2), cosine(q2, e3), cosine(q2, e4)]))
print("Both on the new revision, cosine to e1:", f"{cosine(q2, rotate(e1)):.4f}")
print("Same query text, cosine between revisions:", f"{cosine(q, q2):.4f}")""",
        "expected": None,
        "task": 'The desk tries a new synthetic query, "Orders rose sharply this quarter", with vector (0.2, 0.9, 0.3). Rank e1 to e4 by dot product and by cosine, and say whether normalization changes the top match. Then a second backtest runs monthly from July 2021 to June 2025 with a model whose training data end in December 2023 and which was released in March 2024: compute the overlap share and the number of clean months, and say from which month the model could actually have been used. Finally, how many 250-token chunks with a 25-token overlap does a 4,200-token section need? Explain what a reviewer should conclude from a strong result in the contaminated months.',
        "solution": 'The query norm is √0.94 = 0.9695. Dot products: e1 0.60, e2 1.02, e3 0.47, e4 0.84, so the dot-product ranking is e2, e4, e1, e3. Cosines: e1 0.60/(0.9695 × 0.7874) = 0.7859, e2 1.02/(0.9695 × 1.7234) = 0.6105, e3 0.47/(0.9695 × 0.9274) = 0.5227 and e4 0.84/(0.9695 × 0.8775) = 0.9873, so the cosine ranking is e4, e1, e2, e3. Normalization changes the top match from e2, which wins only through its length, to e4, the demand sentence. The backtest has 48 months; July 2021 to December 2023 is 30 months inside the training window, an overlap of 30/48 = 62.5%, leaving 18 clean months from January 2024. The model was released in March 2024, so it could not have been run before then: only the 16 months from March 2024 to June 2025 are both clean and implementable. A 4,200-token section needs ⌈(4,200 − 250)/225⌉ + 1 = 18 + 1 = 19 chunks; the last starts at token 4,050 and ends at 4,300. A strong result in the contaminated months may reflect memory of what happened after each decision, so a reviewer should judge the method only on the clean, implementable months, and with 16 months the standard error of any average will be large.',
        "questions": [
            ('Two sentence vectors are u = (1, 2, 2) and v = (2, 1, 2). What is their cosine similarity?', '0.889', '0.444', '0.320', 'u·v = 2 + 2 + 4 = 8 and both norms are √9 = 3, so the cosine is 8/(3 × 3) = 0.889. The figure 0.444 divides by the sum of the squared norms, 8/(9 + 9). The figure 0.320 uses the sums of the components, 5 and 5, as if they were the norms: 8/25.'),
            ('A search ranks documents by raw dot product with the query, and a colleague ranks the same vectors by cosine. Why can their top matches differ?', 'A dot product grows with vector length, so a long vector can outrank a better-aligned one', "A cosine subtracts each vector's mean first, so it measures correlation rather than overlap", 'A cosine uses only the sign of each component, so two close matches may tie', "u·v = ‖u‖‖v‖cos θ, so for a fixed query the dot product scales with each document vector's length. In the lesson, e2's norm of 1.72 lifts its dot product above e1's although e1 is almost parallel to the query (cosine 0.9997 against 0.9198). The cosine does not center the vectors (that would be Pearson correlation), and it uses the components' values, not only their signs."),
            ("A monthly backtest runs from January 2020 to December 2024. The embedding model's training data end in June 2023. What share of the backtest months lies inside the model's training window?", '70%', '30%', '60%', 'January 2020 to June 2023 is 42 months out of 60, so the overlap is 42/60 = 70%. The figure 30% is the share of clean months after the cutoff, 18/60. The figure 60% stops counting at December 2022, 36/60, and misses the first six months of 2023.'),
            ('Why did Reimers and Gurevych build Sentence-BERT rather than compare sentences with BERT directly?', 'BERT must read both sentences of every pair together, which makes search slow', "BERT's fine-tuned accuracy on sentence-pair similarity tasks lagged older methods", 'BERT reads text left to right, so its vectors underweight the end of each sentence', 'BERT compares two sentences by feeding both into the network, so finding the most similar pair among 10,000 sentences takes about 50 million inferences, roughly 65 hours; SBERT gives each sentence its own embedding and cuts this to about 5 seconds. BERT had set the state of the art on sentence-pair regression tasks, so fine-tuning was not the problem, and it conditions on both left and right context.'),
        ],
        "references": [
            ('Mikolov, Chen, Corrado & Dean 2013 · Efficient Estimation of Word Representations in Vector Space', 'https://arxiv.org/abs/1301.3781'),
            ('Devlin, Chang, Lee & Toutanova 2019 · BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding', 'https://arxiv.org/abs/1810.04805'),
            ('Reimers & Gurevych 2019 · Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks', 'https://arxiv.org/abs/1908.10084'),
            ('Huang, Wang & Yang 2023 · FinBERT: A Large Language Model for Extracting Information from Financial Text', 'https://doi.org/10.1111/1911-3846.12832'),
        ],
        "terms": [
            ('Embedding', 'A dense vector that represents a word, sentence or document so that texts with related meanings lie close together, usually compared by cosine similarity.'),
            ('Mean pooling', "Turning the vectors of a text's tokens into one vector by averaging them component by component."),
            ('Training-data cutoff', 'The latest date of text a pre-trained model learned from. Backtest dates on or before it may be contaminated by what the model already knows.'),
        ],
    },
    {
        "id": '34.5',
        "part": 2,
        "title": 'News event classification: softmax models, macro-F1, thresholds and duplicates',
        "objective": 'Classify synthetic headlines into event types with a multinomial logistic (softmax) model, evaluate it with a confusion matrix and macro-F1, choose a confidence threshold by trading coverage against precision, and handle syndicated duplicates and coarse timestamps.',
        "principle": r"""Lesson 8.22 scored a material-event flag with precision and recall, and Lesson 8.2 counted syndicated reposts as one claim. Lesson 34.1 added $F_1$. This lesson classifies each news item into one of several event types, which raises three new questions: how a model turns scores into class probabilities, how to evaluate it when most news belongs to one dull class, and when the model is confident enough to act on.

**Why event types matter.** Boudoukh, Feldman, Kogan and Richardson (2019) revisit the view that stock prices move mainly through private information revealed by trading rather than through public news. Using textual analysis to identify fundamental information in news, they find that this information accounts for 49.6% of overnight idiosyncratic volatility, against 12.4% during trading hours, with a considerable fraction due to days with multiple news types. The lesson for a pipeline: a story's *type* is a feature in its own right, and "number of stories" is a weak substitute for knowing what the stories were about.

**A taxonomy first.** Write the classes and their rules before labelling: for example earnings and guidance, mergers and acquisitions, management change, litigation and regulation, capital actions, and *other*. Decide whether an item can belong to several classes (multi-label) or exactly one (multi-class, used here), and write a tie rule for headlines that mention two events. Most errors in practice come from vague class boundaries, not from the model.

**The softmax model.** With features $x$ and, for each class $k$, an intercept $b_k$ and weight vector $w_k$, the multinomial logistic model sets
$$z_k=b_k+w_k^\top x,\qquad p_k=\frac{e^{z_k}}{\sum_{j}e^{z_j}}.$$
The probabilities are positive and sum to one, and adding the same constant to every $z_k$ leaves them unchanged, so one class's parameters can be fixed at zero as a reference. With two classes, $p_1=1/(1+e^{-(z_1-z_0)})$, the binary logit of Lesson 2.37. Fitting maximizes the log-likelihood $\sum_i\ln p_{y_i}(x_i)$, usually with a penalty on the weights.

**Features and models.** Gentzkow, Kelly and Taddy (2019) survey text as an input to economic research: what makes text different from other data, the statistical methods that suit it, and applications. A strong, transparent baseline is tf-idf features (Lesson 34.1) with a penalized logistic model. A fine-tuned transformer (Lesson 34.4) uses word order and context and needs more labelled data and compute; it earns its place only if it beats the baseline on the same time-ordered test set. Ke, Kelly and Xiu (2019) take a different route for sentiment: their supervised framework builds a score adapted to return prediction by screening sentiment terms, assigning them weights through topic modelling, and aggregating them by penalized likelihood, and they apply it to Dow Jones Newswires articles. Because such labels are future returns, each training article's return window must close before the training cutoff; otherwise the label leaks into the test period (Lesson 7.7's purging).

**Evaluation with imbalanced classes.** Most news is *other*, so accuracy rewards a model that predicts *other* for everything (Lesson 7.10). For each class $k$, compute precision, recall and $F_1$ from the confusion matrix, then
$$\text{macro-}F_1=\frac{1}{K}\sum_{k=1}^{K}F_{1,k},$$
which weights every class equally, so a model that never finds the rare classes cannot hide behind the common one. For single-label problems, micro-averaged $F_1$ equals accuracy.

**Coverage against precision.** A desk need not act on every headline. Acting only when $\max_kp_k>\tau$ gives a **coverage** (the share of items acted on) and a **precision on the acted items**. Raising $\tau$ usually trades coverage for precision; the right point depends on the cost of a wrong action against a missed one, and it must be chosen on validation data, not on the test set. Probabilities are useful for thresholds only if they are calibrated (Lesson 7.15).

**Duplicates and timestamps.**
- **Syndication.** One press release can appear as dozens of stories across a feed. Cluster near-duplicates, for example by cosine similarity of tf-idf or embedding vectors above a threshold within a short time window, keep the earliest copy's timestamp, and count one event. Duplicates split across training and test inflate every score (Lesson 8.22).
- **Precision of the timestamp.** A feed may stamp an item to the second, the minute or only the day. A day-stamped story cannot be placed before or after the close, so treat it as available at the end of that day, or drop it from intraday tests. Store every timestamp with its time zone and its precision.

**Evidence.** Synthetic: the headlines, features, weights and labels in the worked example are invented, and six items illustrate the arithmetic, not a model's quality. The volatility shares are historical observations reported by Boudoukh, Feldman, Kogan and Richardson (2019).""",
        "case": r"""Cedar Capital's news desk tests a three-class model (earnings, deal, other) on six synthetic headlines. Each headline is reduced to three features: the count of earnings words (quarterly, profit, guidance), the count of deal words (acquire, merger, stake, acquisition), and a flag for a number in the text. The weights were fixed on earlier data:
- earnings: $b=-1.0$, $w=(1.5,-0.5,0.8)$;
- deal: $b=-1.2$, $w=(-0.4,1.8,0.3)$;
- other: $b=0.5$, $w=0$ (reference class).

**Step 1: logits and probabilities.** The headlines, their features and their human labels are:
- H1 "Cedar Logistik quarterly profit beats guidance by 8%": $x=(3,0,1)$, earnings.
- H2 "Cedar Semiconductor to acquire a stake in a sensor maker": $x=(0,2,0)$, deal.
- H3 "Cedar Foods opens a new warehouse in Surabaya": $x=(0,0,0)$, other.
- H4 "Cedar Bank in merger talks; quarterly results due in 2 weeks": $x=(1,1,1)$, deal.
- H5 "Cedar Logistik shares rise 3% in heavy trading": $x=(0,0,1)$, other.
- H6 "Cedar Foods profit outlook steady as acquisition closes": $x=(1,1,0)$, earnings.

For H1 the logits are $z=(-1+4.5+0.8,\ -1.2-1.2+0+0.3,\ 0.5)=(4.3,-2.1,0.5)$, so
$$p_{\text{earn}}=\frac{e^{4.3}}{e^{4.3}+e^{-2.1}+e^{0.5}}=0.9765.$$
The largest probabilities for H1 to H6 are 0.9765 (earnings), 0.8607 (deal), 0.7113 (other), 0.4030 (earnings), 0.5737 (other) and 0.4260 (other).

**Step 2: confusion matrix.** The model gets H1, H2, H3 and H5 right. H4 is a deal called earnings: its earnings word and number outweigh one deal word. H6 is earnings called other: one earnings word and one deal word nearly cancel. Rows are true classes and columns predicted classes (earnings, deal, other): earnings (1, 0, 1), deal (1, 1, 0), other (0, 0, 2).

**Step 3: per-class scores and macro-F1.**
- Earnings: precision 1/2, recall 1/2, $F_1=0.500$.
- Deal: precision 1/1, recall 1/2, $F_1=0.667$.
- Other: precision 2/3, recall 2/2, $F_1=0.800$.

Macro-$F_1=(0.500+0.667+0.800)/3=0.656$, while accuracy is $4/6=0.667$. The 'other' class scores best; the deal class, the one a desk would trade on, is found only half the time. On six items each figure has a standard error of roughly 0.2, so these numbers illustrate the method, not a model's quality.

**Step 4: thresholds.**
- $\tau=0.7$: the desk acts on H1, H2 and H3, a coverage of 50%, and all three are correct.
- $\tau=0.5$: H5 joins, coverage 66.7%, still all correct.
- $\tau=0.4$: every headline qualifies, coverage 100%, precision falls to 66.7%.

The two errors are exactly the two least confident predictions, which is what a useful probability should do. Whether that holds beyond six headlines is a calibration question for a larger, later sample.

**Step 5: what the labels hide.** H6 mentions both an outlook and an acquisition; the reviewer labelled it earnings because the headline's news is the outlook. A second reviewer might choose deal. Measuring agreement between two reviewers on a sample tells you how much of the model's error is really label noise.""",
        "workflow": r"""**Tools.** scikit-learn for the baseline, with the vocabulary, idf and model fitted on past items only and evaluated on later ones. The recipe was checked with scikit-learn 1.9 and pandas 3.0 on synthetic headlines:

```python
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.metrics.pairwise import cosine_similarity

news = pd.DataFrame({                                   # synthetic headlines
    "time": pd.to_datetime(["2024-01-05", "2024-02-01", "2024-03-03", "2024-04-09",
                            "2024-05-02", "2024-06-11", "2024-07-15", "2024-08-20"]),
    "text": ["Cedar Logistik quarterly profit beats guidance",
             "Cedar Semiconductor to acquire stake in sensor maker",
             "Cedar Foods opens new warehouse",
             "Cedar Bank quarterly profit falls",
             "Cedar Foods agrees merger with rival",
             "Cedar Logistik names new chief financial officer",
             "Cedar Semiconductor profit guidance raised",
             "Cedar Bank to acquire regional lender"],
    "label": ["earnings", "deal", "other", "earnings", "deal", "other", "earnings", "deal"],
})
train = news[news["time"] < "2024-06-01"]               # split by time, never at random
test = news[news["time"] >= "2024-06-01"]

vec = TfidfVectorizer(ngram_range=(1, 2))
X_train = vec.fit_transform(train["text"])              # vocabulary and idf from the past only
X_test = vec.transform(test["text"])
clf = LogisticRegression(C=10.0, max_iter=1000).fit(X_train, train["label"])
proba = clf.predict_proba(X_test)                       # softmax probabilities, one column per class
pred = clf.classes_[proba.argmax(axis=1)]
print(classification_report(test["label"], pred, zero_division=0))
print("macro-F1:", f1_score(test["label"], pred, average="macro"))
print("coverage at 0.7:", (proba.max(axis=1) > 0.7).mean())

sim = cosine_similarity(vec.transform(news["text"]))    # near-duplicate screen
print("pairs above 0.9:", int((np.triu(sim, 1) > 0.9).sum()))
```

With more than two classes and the default solver, `LogisticRegression` fits the multinomial (softmax) model. A fine-tuned transformer replaces the vectorizer and model, for example through the `transformers` `Trainer`; keep the same time split, the same test set and the same report, so the comparison is fair.

**Diagnostics.**
- Report the full confusion matrix, per-class precision, recall and support, macro-$F_1$ and accuracy, each with a standard error or a bootstrap interval over dates.
- Plot coverage and acted-on precision against the threshold on validation data, and fix the threshold before opening the test set.
- Check calibration: among items with $\max_kp_k$ near 0.8, about 80% should be right.
- Measure inter-annotator agreement on a sample; a model cannot be scored more precisely than its labels.
- Count duplicates removed and the share of day-precision timestamps by source and year.

**Failure modes.**
- A random train–test split that puts copies of one press release on both sides.
- Reporting accuracy on a sample that is 85% *other*.
- Training a return-labelled model on articles whose return windows end after the training cutoff.
- Placing a day-stamped story before the close of the same day.

**When the model fails.** Step 3 scores six headlines as six independent events. Suppose the test feed also carries four syndicated copies of H1's press release, worded closely enough to share its features, and nobody clusters them. The model has not changed and no new event has been classified, yet the scores rise: on ten test items, macro-F1 is 0.767 instead of 0.656, accuracy 0.800 instead of 0.667, and coverage at the 0.7 threshold 70.0% instead of 50.0%, all from one easy story counted five times. Duplicates can push the other way too: four copies of the misclassified H4 would cut accuracy to 0.400 and macro-F1 to 0.445. Either way the score measures the feed's syndication pattern, not the model. The near-duplicate screen in the recipe catches it: the ten items form six clusters, and scoring one item per cluster, with the earliest copy's timestamp, restores 0.656. Report the number of items, the number of clusters and the duplicate rule beside every score.

**What to report.** The taxonomy and labelling rules, the label source and agreement rate, the time split, the duplicate rule, the model and its version, per-class and macro scores with uncertainty, the threshold with its coverage and precision, and the timestamp precision of each source.""",
        "formula": 'p_k=\\frac{e^{\\,b_k+w_k^\\top x}}{\\sum_{j=1}^{K}e^{\\,b_j+w_j^\\top x}},\\qquad \\text{macro-}F_1=\\frac{1}{K}\\sum_{k=1}^{K}F_{1,k},\\qquad \\text{coverage}(\\tau)=\\frac{\\#\\{i:\\max_kp_k(x_i)>\\tau\\}}{n}',
        "language": 'python',
        "code": r"""from math import exp

# Weights fixed on earlier data: classes 0 = earnings, 1 = deal, 2 = other (reference).
b = [-1.0, -1.2, 0.5]
w0 = [1.5, -0.5, 0.8]
w1 = [-0.4, 1.8, 0.3]

def probs(x):
    z0 = b[0] + w0[0] * x[0] + w0[1] * x[1] + w0[2] * x[2]
    z1 = b[1] + w1[0] * x[0] + w1[1] * x[1] + w1[2] * x[2]
    z2 = b[2]
    s = exp(z0) + exp(z1) + exp(z2)
    return [exp(z0) / s, exp(z1) / s, exp(z2) / s]

def top(p):
    k = 0
    if p[1] > p[k]:
        k = 1
    if p[2] > p[k]:
        k = 2
    return k

# Step 1: six synthetic headlines [earnings words, deal words, number flag] and true labels.
X = [[3, 0, 1], [0, 2, 0], [0, 0, 0], [1, 1, 1], [0, 0, 1], [1, 1, 0]]
truth = [0, 1, 2, 1, 2, 0]
P = [probs(X[0]), probs(X[1]), probs(X[2]), probs(X[3]), probs(X[4]), probs(X[5])]
pred = [top(P[0]), top(P[1]), top(P[2]), top(P[3]), top(P[4]), top(P[5])]
conf = [P[0][pred[0]], P[1][pred[1]], P[2][pred[2]], P[3][pred[3]], P[4][pred[4]], P[5][pred[5]]]
print("H1 probabilities:", f"{P[0][0]:.4f}", f"{P[0][1]:.4f}", f"{P[0][2]:.4f}")
print("H4 probabilities:", f"{P[3][0]:.4f}", f"{P[3][1]:.4f}", f"{P[3][2]:.4f}")
print("H6 probabilities:", f"{P[5][0]:.4f}", f"{P[5][1]:.4f}", f"{P[5][2]:.4f}")
print("Predicted classes:", pred[0], pred[1], pred[2], pred[3], pred[4], pred[5])
print("Top probabilities:", f"{conf[0]:.4f}", f"{conf[1]:.4f}", f"{conf[2]:.4f}", f"{conf[3]:.4f}", f"{conf[4]:.4f}", f"{conf[5]:.4f}")

# Steps 2 and 3: confusion counts and per-class F1.
def cell(t, p):
    n = 0
    for i in range(6):
        if truth[i] == t and pred[i] == p:
            n += 1
    return n

print("Confusion row earnings:", cell(0, 0), cell(0, 1), cell(0, 2))
print("Confusion row deal:", cell(1, 0), cell(1, 1), cell(1, 2))
print("Confusion row other:", cell(2, 0), cell(2, 1), cell(2, 2))

def f1(k):
    tp = cell(k, k)
    pp = cell(0, k) + cell(1, k) + cell(2, k)
    ap = cell(k, 0) + cell(k, 1) + cell(k, 2)
    if tp == 0:
        return 0.0
    prec = tp / pp
    rec = tp / ap
    return 2 * prec * rec / (prec + rec)

print("F1 earnings:", f"{f1(0):.3f}")
print("F1 deal:", f"{f1(1):.3f}")
print("F1 other:", f"{f1(2):.3f}")
print("Macro-F1:", f"{(f1(0) + f1(1) + f1(2)) / 3:.3f}")
print("Accuracy:", f"{(cell(0, 0) + cell(1, 1) + cell(2, 2)) / 6:.3f}")

# Step 4: act only when the top probability exceeds a threshold.
def act(tau):
    n = 0
    right = 0
    for i in range(6):
        if conf[i] > tau:
            n += 1
            if pred[i] == truth[i]:
                right += 1
    return [n / 6, right / n]

for tau in [0.7, 0.5, 0.4]:
    r = act(tau)
    print("Threshold", tau, "coverage percent:", f"{r[0] * 100:.1f}", "precision percent:", f"{r[1] * 100:.1f}")

# When the model fails: four syndicated copies of one headline counted as separate test items.
def f1_dup(k, j, dup):
    tp = cell(k, k)
    pp = cell(0, k) + cell(1, k) + cell(2, k)
    ap = cell(k, 0) + cell(k, 1) + cell(k, 2)
    if truth[j] == k and pred[j] == k:
        tp += dup
    if pred[j] == k:
        pp += dup
    if truth[j] == k:
        ap += dup
    return 2 * tp / (pp + ap)

def dup_report(name, j, dup):
    right = cell(0, 0) + cell(1, 1) + cell(2, 2)
    if pred[j] == truth[j]:
        right += dup
    covered = 0
    for i in range(6):
        if conf[i] > 0.7:
            covered += 1
    if conf[j] > 0.7:
        covered += dup
    print(name, "test items:", 6 + dup)
    print(name, "macro-F1:", f"{(f1_dup(0, j, dup) + f1_dup(1, j, dup) + f1_dup(2, j, dup)) / 3:.3f}")
    print(name, "accuracy:", f"{right / (6 + dup):.3f}")
    print(name, "coverage at 0.7 percent:", f"{covered / (6 + dup) * 100:.1f}")

dup_report("Four copies of H1,", 0, 4)
dup_report("Four copies of H4,", 3, 4)""",
        "expected": None,
        "task": 'The desk retrains the model and the deal weights become b = −1.6 and w = (−0.6, 2.2, 0.2); the earnings and other weights are unchanged. Using the same six headlines and labels, recompute the probabilities for H4 and H6, the predicted classes, the confusion matrix, the per-class F1, macro-F1 and accuracy, and the coverage and precision at thresholds 0.7 and 0.5. Then explain why a better macro-F1 on these six headlines would not justify switching models, and what evidence would.',
        "solution": 'With the new deal weights only the deal logits change. H4: z = (0.8, −1.6 − 0.6 + 2.2 + 0.2, 0.5) = (0.8, 0.2, 0.5), so p = (0.4368, 0.2397, 0.3236) and H4 is still predicted earnings. H6: z = (0.0, −1.6 − 0.6 + 2.2, 0.5) = (0.0, 0.0, 0.5), so p = (0.2741, 0.2741, 0.4519) and H6 is still other. H2: z = (−2.0, 2.8, 0.5), so p_deal = 0.9021, a correct and more confident deal call. H1, H3 and H5 keep their classes, with top probabilities 0.9776, 0.7432 and 0.6075. The predictions are unchanged, so the confusion matrix is still earnings (1, 0, 1), deal (1, 1, 0), other (0, 0, 2); per-class F1 is 0.500, 0.667 and 0.800, macro-F1 0.656 and accuracy 0.667. At τ = 0.7 the desk acts on H1, H2 and H3 (coverage 50%, precision 100%); at τ = 0.5 H5 joins (coverage 66.7%, precision 100%). Only the probabilities moved. Even if macro-F1 had improved, six headlines give standard errors near 0.2 on each score, and the weights were changed after seeing these very items, so the test set has been used for selection. Switching needs a comparison on a larger set of later headlines, fixed before either model was tuned, with per-class scores and their uncertainty, ideally with a paired bootstrap over dates.',
        "questions": [
            ('A three-class softmax model gives logits (2.0, 0.0, 0.0) for a headline. What probability does it assign to the first class?', '0.787', '0.881', '0.980', 'p₁ = e²/(e² + e⁰ + e⁰) = 7.389/9.389 = 0.787. The figure 0.881 is e²/(e² + 1), the binary logistic value, which leaves out one of the two zero-logit classes. The figure 0.980 uses powers of 10 instead of e: 100/(100 + 1 + 1).'),
            ("In a test set, 90% of headlines belong to the class 'other'. Why does a research team report macro-F1 alongside accuracy?", 'It weights every class equally, so weak results on rare classes stay visible', 'It weights every class by its support, so the common class counts the most', "It drops the 'other' class, so the score reflects the tradable classes alone", "Macro-F1 is the unweighted mean of the per-class F1 scores, so a model that never finds the rare deal or earnings items scores poorly even if it gets 'other' right. Weighting by support describes the weighted average, which is dominated by the common class, much like accuracy. Macro-F1 keeps 'other' as one class among K; dropping it would be a separate, stated choice."),
            ('On 200 later test headlines, the top class probability exceeds 0.7 for 80 of them, and 68 of those 80 are classified correctly. Overall, 140 of the 200 are correct. What are the coverage and the precision on the acted items at a threshold of 0.7?', '40% coverage, 85% precision', '40% coverage, 70% precision', '34% coverage, 85% precision', 'Coverage is the share acted on, 80/200 = 40%, and precision on those items is 68/80 = 85%. The figure 70% is the overall accuracy, 140/200, which includes the items the desk would not act on. The figure 34% divides the 68 correct acted items by all 200 headlines, which mixes the two measures.'),
            ('Boudoukh, Feldman, Kogan and Richardson (2019) use textual analysis to identify fundamental information in firm-specific news. What do they report about idiosyncratic volatility?', 'It accounts for 49.6% of overnight volatility, against 12.4% during trading hours', 'It accounts for 12.4% of overnight volatility, against 49.6% during trading hours', 'It accounts for little volatility, so private information revealed by trading dominates', 'The authors find that identified fundamental information accounts for 49.6% of overnight idiosyncratic volatility and 12.4% during trading hours, with a considerable fraction due to days with several news types. The answer with 12.4% overnight and 49.6% during trading hours reverses the two figures. The answer that private information revealed by trading dominates is the earlier view that the paper revisits, not its finding.'),
        ],
        "references": [
            ('Boudoukh, Feldman, Kogan & Richardson 2019 · Information, Trading, and Volatility: Evidence from Firm-Specific News', 'https://doi.org/10.1093/rfs/hhy083'),
            ('Ke, Kelly & Xiu 2019 · Predicting Returns With Text Data (NBER Working Paper 26186)', 'https://doi.org/10.3386/w26186'),
            ('Gentzkow, Kelly & Taddy 2019 · Text as Data', 'https://doi.org/10.1257/jel.20181020'),
        ],
        "terms": [
            ('Softmax', 'The function that turns class scores into probabilities by exponentiating each score and dividing by the sum, so the probabilities are positive and add to one.'),
            ('Macro-F1', 'The unweighted average of the F1 scores of all classes. Rare classes count as much as common ones, so it exposes a model that only predicts the majority class.'),
            ('Coverage', 'The share of items a decision rule acts on, for example those whose top class probability exceeds a threshold. It is reported together with the precision on those items.'),
        ],
    },
    {
        "id": '34.6',
        "part": 2,
        "title": 'Entity resolution and knowledge graphs: identifiers, Fellegi–Sunter and exposure',
        "objective": 'Link records that share no identifier with normalized names and Fellegi–Sunter weights, place each pair in a link, review or non-link band, join tickers through dated mappings, and propagate a supplier shock through a point-in-time supply-chain graph.',
        "principle": r"""Lesson 2.21 warned that tickers are recycled and recommended linking records through identifiers that are not recycled like tickers, such as CUSIP, SEDOL, FIGI and PERMNO. Text and alternative data rarely arrive with those identifiers: a news story names "Cedar Logistik", a vendor file says "PT Cedar Logistik Tbk", and a supplier list says "Cedar Logistics". This lesson links such records, stores the relationships between companies, and keeps both point in time.

**What each identifier names.** Identifiers differ in *what* they identify, and a security master needs all three layers:
- **Legal entities.** GLEIF describes the Legal Entity Identifier (LEI) as a unique 20-character alphanumeric code, based on the ISO 17442 standard and administered by GLEIF, a supranational not-for-profit foundation backed by the G20 and the Financial Stability Board. Each LEI can only ever represent one entity, and it connects to reference data, including ownership structure, so that it answers "who is who" and "who owns whom". LEIs are issued by LEI issuers, also called Local Operating Units.
- **Instruments.** The OpenFIGI overview describes the Financial Instrument Global Identifier (FIGI) as a 12-character, randomly generated alphanumeric code whose characters carry no information about the instrument or its issuer. Once assigned, a FIGI never changes; if the instrument ceases to exist, its FIGI is retired and never reused, but stays accessible. ISIN and CUSIP also identify instruments. The SEC's CIK identifies an EDGAR filer (Lesson 34.3).
- **Listings at a time.** A ticker names a listing on an exchange during an interval. Name changes, mergers and delistings move tickers, and a freed ticker can be given to an unrelated company.

So one entity has many instruments, and one instrument can carry several tickers over its life. Store a ticker mapping as rows (ticker, entity, valid from, valid to) and join on the ticker *and* the date. A corporate action such as a split keeps the identity and changes per-share quantities on its effective date, so per-share fields need their own dated adjustment factors.

**Record linkage.** Fellegi and Sunter (1969) set out a theory for deciding whether two records, one from each file, represent the same entity. Each candidate pair yields a comparison vector $\gamma$ of agreements and disagreements on chosen fields. Let $m(\gamma)$ be the probability of observing $\gamma$ for a true match and $u(\gamma)$ for a non-match. A linkage rule makes one of three decisions: link, non-link, or possible link, which is sent to clerical review. Fellegi and Sunter define the two error types (linking a non-match, and failing to link a match), and show that, at fixed levels of both errors, the optimal rule minimizes the probability of the possible-link decision. Ranking pairs by the likelihood ratio $m(\gamma)/u(\gamma)$ and cutting at two thresholds achieves this.

**Field weights.** If fields are assumed to agree independently given match status, the log-likelihood ratio is a sum over fields. With field-level probabilities $m_k=P(\text{agree on }k\mid\text{match})$ and $u_k=P(\text{agree on }k\mid\text{non-match})$, field $k$ adds
$$\text{agreement: }\log_2\frac{m_k}{u_k},\qquad\text{disagreement: }\log_2\frac{1-m_k}{1-u_k}.$$
This course uses base-2 logarithms, so each unit of weight doubles the odds. A field that agrees by chance often, such as country, has a large $u_k$ and earns little for agreeing; a field that true matches rarely miss has a small $1-m_k$ and costs a lot for disagreeing. With a prior match probability $\pi$ among candidate pairs, the posterior odds are $\tfrac{\pi}{1-\pi}\,2^{W}$ for total weight $W$. The independence assumption is rarely exact (name and industry are correlated across firms), so treat $m_k$ and $u_k$ as quantities to estimate on a labelled sample, or by the EM algorithm, and validate the thresholds on labelled pairs.

**Blocking and string similarity.** Comparing every record with every other is quadratic. **Blocking** compares only pairs that share a key, such as country plus the first token of the normalized name. It saves work and loses every true match that falls in a different block, so run several blocking passes and measure how many labelled matches each pass recovers. Before comparing names, normalize them: lowercase, strip punctuation, and drop legal forms such as PT, Tbk, Inc, Corp and Ltd. Then compare token sets (Jaccard, Lesson 34.3) or characters (an edit-based ratio), and turn the similarity into agree or disagree at a threshold chosen on labelled pairs.

**Knowledge graphs.** A knowledge graph stores facts as (subject, relation, object) triples: (Cedar Semiconductor, buys from, Cedar Wafer), or (Cedar Logistik, subsidiary of, Cedar Holdings). For exposure, collect supply edges in a matrix $A$ with $A_{ij}$ the share of firm $i$'s input purchases bought from firm $j$. A shock $s$ to suppliers' output reaches customers as
$$e^{(1)}=As,\qquad e^{(2)}=A^2s,\qquad e^{(1:K)}=\sum_{k=1}^{K}A^ks,$$
where $A^2s$ is the shock passed through one intermediary. The model is linear and mechanical: it ignores inventories, substitute suppliers and prices, so it ranks exposures rather than forecasting losses.

**Point-in-time graphs.** Every edge has a source and an availability time. A supply relationship first disclosed in a 2025 filing, or added by a vendor in 2025, cannot inform a 2024 decision even if the relationship existed in 2024. Store each edge with the time it became known and rebuild $A$ as of each decision date.

**Evidence.** Synthetic: the names, codes, probabilities and input shares in the worked example are invented. The linkage rule is the theoretical model of Fellegi and Sunter (1969), evaluated at fictional parameters; the identifier facts come from the GLEIF and OpenFIGI pages; and the exposure arithmetic is a linear model that ranks exposures rather than forecasting losses.""",
        "case": r"""Cedar Capital links a vendor's company file to its security master. All names, codes and shares are fictional.

**Step 1: normalized names.** After dropping the legal forms pt, tbk, inc and corp:
- "PT Cedar Logistik Tbk" against "Cedar Logistik": both become {cedar, logistik}, Jaccard 1.000.
- "Cedar Semiconductor Inc" against "Cedar Semiconductor Corp": both become {cedar, semiconductor}, Jaccard 1.000.
- "Cedar Foods Tbk" against "Cedar Agro Foods": {cedar, foods} against {cedar, agro, foods}, Jaccard $2/3=0.667$.
- "Cedar Bank" against "Cedar Bancorp": Jaccard $1/3=0.333$.

With the desk's rule "names agree when Jaccard is at least 0.8", the first two pairs agree on name and the last two disagree.

**Step 2: Fellegi–Sunter weights.** Estimated on a labelled sample, the field probabilities are name $m=0.95$, $u=0.01$; country $m=0.98$, $u=0.20$; two-digit industry code $m=0.85$, $u=0.10$. The weights are:
- name: agree $\log_2(95)=6.5699$, disagree $\log_2(0.05/0.99)=-4.3074$;
- country: agree $\log_2(4.9)=2.2928$, disagree $\log_2(0.02/0.80)=-5.3219$;
- industry: agree $\log_2(8.5)=3.0875$, disagree $\log_2(0.15/0.90)=-2.5850$.

**Step 3: four candidate pairs.** The pairs of Step 1 agree on country except the bank pair, and on industry except the semiconductor pair (the vendor coded it 35 against the master's 36):
- P1 Logistik: $6.5699+2.2928+3.0875=11.950$.
- P2 Semiconductor: $6.5699+2.2928-2.5850=6.278$.
- P3 Foods: $-4.3074+2.2928+3.0875=1.073$.
- P4 Bank: $-4.3074-5.3219+3.0875=-6.542$.

With the thresholds link at $W\ge8$ and non-link at $W\le2$, P1 is linked, P2 goes to review, and P3 and P4 are not linked. With a prior match probability of 2% among candidate pairs, the posterior match probabilities are 0.9878, 0.6129, 0.0412 and 0.0002. P2, a true match spoiled by an inconsistent industry code, is exactly the kind of pair the review band exists for. P3 may be a renamed company; a non-link with probability 4% is a judgment the desk should test on labelled pairs, not a fact.

**Step 4: a supplier shock through the graph.** Five fictional firms: Cedar Wafer (S1), Cedar Chem (S2), Cedar Semiconductor (M), Cedar Devices (D) and Cedar Auto (C). Input shares: M buys 40% from S1 and 20% from S2; D buys 50% from M and 10% from S2; C buys 30% from D and 20% from M. S1's output falls 30%.
- One hop: M is exposed $0.4\times(-30\%)=-12\%$.
- Two hops: D is exposed $0.5\times(-12\%)=-6\%$ and C $0.2\times(-12\%)=-2.4\%$.
- Three hops: C gets another $0.3\times(-6\%)=-1.8\%$, for a total of $-4.2\%$.

C has no direct link to S1, yet carries 4.2% exposure through two routes.

**Step 5: the same graph point in time.** The D-from-S2 edge was first disclosed in a 2025 filing. For a shock of $-20\%$ to S2:
- With every edge, D's exposure is $0.1\times(-20\%)$ directly plus $0.5\times(-4\%)$ through M, $-4.0\%$ in all, and C's is $-2.0\%$.
- With the graph as known in 2024, D's exposure is $-2.0\%$ and C's $-1.4\%$.

A 2024 backtest that used the full graph would have doubled D's measured exposure with a relationship nobody had disclosed yet.""",
        "workflow": r"""**Tools.** Normalization and weights in plain Python and numpy, and dated mappings in pandas. The recipe was checked with pandas 3.0; the ticker and entities are fictional:

```python
import re
from difflib import SequenceMatcher
import numpy as np
import pandas as pd

SUFFIXES = {"pt", "tbk", "inc", "corp", "ltd", "plc", "co"}

def normalize(name):
    toks = re.findall(r"[a-z0-9]+", name.lower())
    return " ".join(t for t in toks if t not in SUFFIXES)

def fs_weight(agree, m, u):
    return np.where(agree, np.log2(m / u), np.log2((1 - m) / (1 - u)))

a, b = normalize("PT Cedar Logistik Tbk"), normalize("Cedar Logistik")
name_sim = SequenceMatcher(None, a, b).ratio()
m = np.array([0.95, 0.98, 0.85])              # name, country, industry
u = np.array([0.01, 0.20, 0.10])
agree = np.array([name_sim >= 0.9, True, True])
print(a, "|", b, round(name_sim, 3), "weight:", fs_weight(agree, m, u).sum().round(3))

ticker_map = pd.DataFrame({                    # one ticker, two entities, a gap between them
    "ticker": ["TKR1", "TKR1"],
    "valid_from": pd.to_datetime(["2015-01-02", "2022-06-01"]),
    "valid_to": pd.to_datetime(["2020-03-31", "2099-12-31"]),
    "entity_id": ["fictional-entity-A", "fictional-entity-B"],
}).sort_values("valid_from")
news = pd.DataFrame({"ticker": ["TKR1"] * 3,
                     "time": pd.to_datetime(["2019-05-10", "2021-01-15", "2023-02-01"])}).sort_values("time")
joined = pd.merge_asof(news, ticker_map, left_on="time", right_on="valid_from", by="ticker")
joined.loc[joined["time"] > joined["valid_to"], "entity_id"] = None   # ticker unassigned then
print(joined[["time", "ticker", "entity_id"]])
```

`merge_asof` needs both frames sorted on their time keys, and it only looks backward to the latest `valid_from`; the `valid_to` check catches dates when the ticker belonged to nobody. Libraries for probabilistic record linkage implement Fellegi–Sunter scoring with blocking rules. Splink (checked with version 5.0), for example, estimates $u$ from randomly sampled record pairs (`estimate_u_using_random_sampling`) and $m$ by expectation–maximization, which by default holds the $u$ values fixed (`fix_u_probabilities=True`); whichever tool you use, keep a labelled set of pairs to measure precision and recall at your thresholds. LEI reference data and FIGI mappings can be retrieved from GLEIF and OpenFIGI under their published terms; record the retrieval date, because mappings change.

**Diagnostics.**
- Precision and recall of links on a labelled sample, by score band, with standard errors; and the share of pairs sent to review, which is the clerical cost.
- For each blocking pass, the share of labelled matches it recovers.
- Duplicate check: no source record linked to two master entities at the same date.
- For the graph, the share of edges with a known disclosure date, and how exposures change between the as-of graph and the full graph.

**Failure modes.**
- Joining on ticker alone, so a recycled ticker attaches a new company's news to an old company's prices.
- Applying a split factor before its effective date, or applying it twice.
- Treating $m$ and $u$ from one market as valid in another, where name conventions differ (PT and Tbk in Indonesia, Inc and Corp in the United States).
- Building the supply graph from today's disclosures and using it in a backtest.

**When the model fails.** The weights of Step 2 assume that fields agree independently given match status. Suppose instead that most non-matching pairs that share a normalized name are a parent and its same-named subsidiary, so that among them country agrees 90% of the time and industry 80%, independently of each other, rather than 20% and 10%. The field-level rates of Step 2 still hold across all non-matches if the pairs with different names agree on country 19.3% of the time and on industry 9.3%. Yet agreement on all three fields now occurs for 0.72% of non-matching pairs, 36 times the 0.02% that independence implies. P1's pattern then has a true weight of 6.780, not 11.950, and a posterior match probability of 0.6916, not 0.9878: it belongs in the review band, and 30.8% of the pairs that look like P1 are a different entity, most of them a related company in the same group. Linking them would attach a subsidiary's records to its parent's listing. Counting agreement patterns among labelled non-matches, not single fields, would have caught it: compare the observed full-agreement rate with the product of the field rates. Adding a field on which a parent and its subsidiary must differ, such as the LEI, which can only ever represent one entity, separates them.

**What to report.** The identifiers used and their sources with retrieval dates, the normalization rules, blocking keys, $m$, $u$ and thresholds with the labelled sample behind them, link precision and recall, the review rate, and the graph's as-of date for every exposure.""",
        "formula": 'W=\\sum_{k}\\Big[\\gamma_k\\log_2\\frac{m_k}{u_k}+(1-\\gamma_k)\\log_2\\frac{1-m_k}{1-u_k}\\Big],\\qquad \\text{posterior odds}=\\frac{\\pi}{1-\\pi}\\,2^{W},\\qquad e^{(1:K)}=\\sum_{k=1}^{K}A^k s',
        "language": 'python',
        "code": r"""from math import log

stop = ["pt", "tbk", "inc", "corp"]

def kept(t):
    keep = True
    for s in stop:
        if t == s:
            keep = False
    return keep

def jaccard(x, y):
    nx = 0
    ny = 0
    both = 0
    for t in x:
        if kept(t):
            nx += 1
            for v in y:
                if v == t:
                    both += 1
    for v in y:
        if kept(v):
            ny += 1
    return both / (nx + ny - both)

# Step 1: normalized-name Jaccard for four synthetic pairs.
j1 = jaccard(["pt", "cedar", "logistik", "tbk"], ["cedar", "logistik"])
j2 = jaccard(["cedar", "semiconductor", "inc"], ["cedar", "semiconductor", "corp"])
j3 = jaccard(["cedar", "foods", "tbk"], ["cedar", "agro", "foods"])
j4 = jaccard(["cedar", "bank"], ["cedar", "bancorp"])
print("Name Jaccard P1:", f"{j1:.3f}")
print("Name Jaccard P2:", f"{j2:.3f}")
print("Name Jaccard P3:", f"{j3:.3f}")
print("Name Jaccard P4:", f"{j4:.3f}")

# Step 2: Fellegi-Sunter weights, base 2, for name, country and industry.
m = [0.95, 0.98, 0.85]
u = [0.01, 0.20, 0.10]
ln2 = log(2)
agree_w = [log(m[0] / u[0]) / ln2, log(m[1] / u[1]) / ln2, log(m[2] / u[2]) / ln2]
dis_w = [log((1 - m[0]) / (1 - u[0])) / ln2, log((1 - m[1]) / (1 - u[1])) / ln2, log((1 - m[2]) / (1 - u[2])) / ln2]
print("Agreement weights:", f"{agree_w[0]:.4f}", f"{agree_w[1]:.4f}", f"{agree_w[2]:.4f}")
print("Disagreement weights:", f"{dis_w[0]:.4f}", f"{dis_w[1]:.4f}", f"{dis_w[2]:.4f}")

# Step 3: score, band and posterior for each pair.
prior_odds = 0.02 / 0.98

def score(name_j, country_ok, industry_ok):
    w = dis_w[0]
    if name_j >= 0.8:
        w = agree_w[0]
    if country_ok:
        w += agree_w[1]
    else:
        w += dis_w[1]
    if industry_ok:
        w += agree_w[2]
    else:
        w += dis_w[2]
    return w

def report(label, w):
    band = "review"
    if w >= 8:
        band = "link"
    if w <= 2:
        band = "non-link"
    odds = prior_odds * 2 ** w
    print(label, "weight:", f"{w:.3f}")
    print(label, "decision:", band)
    print(label, "posterior match probability:", f"{odds / (1 + odds):.4f}")

report("P1", score(j1, True, True))
report("P2", score(j2, True, False))
report("P3", score(j3, True, True))
report("P4", score(j4, False, True))

# Steps 4 and 5: edges [buyer, supplier, input share, year first known]; 0 S1, 1 S2, 2 M, 3 D, 4 C.
edges = [[2, 0, 0.4, 2020], [2, 1, 0.2, 2020], [3, 2, 0.5, 2021], [3, 1, 0.1, 2025], [4, 3, 0.3, 2019], [4, 2, 0.2, 2022]]

def spread(v, year):
    out = [0.0, 0.0, 0.0, 0.0, 0.0]
    r0 = 0.0
    r1 = 0.0
    r2 = 0.0
    r3 = 0.0
    r4 = 0.0
    for e in edges:
        if e[3] <= year:
            x = e[2] * v[e[1]]
            if e[0] == 2:
                r2 += x
            if e[0] == 3:
                r3 += x
            if e[0] == 4:
                r4 += x
    return [r0, r1, r2, r3, r4]

def exposure(shock, year, label):
    h1 = spread(shock, year)
    h2 = spread(h1, year)
    h3 = spread(h2, year)
    print(label, "one hop M, D, C percent:", f"{h1[2] * 100:.1f}", f"{h1[3] * 100:.1f}", f"{h1[4] * 100:.1f}")
    print(label, "two hops M, D, C percent:", f"{h2[2] * 100:.1f}", f"{h2[3] * 100:.1f}", f"{h2[4] * 100:.1f}")
    print(label, "three hops M, D, C percent:", f"{h3[2] * 100:.1f}", f"{h3[3] * 100:.1f}", f"{h3[4] * 100:.1f}")
    print(label, "total D percent:", f"{(h1[3] + h2[3] + h3[3]) * 100:.1f}")
    print(label, "total C percent:", f"{(h1[4] + h2[4] + h3[4]) * 100:.1f}")

exposure([-0.30, 0.0, 0.0, 0.0, 0.0], 2030, "S1 shock, full graph")
exposure([0.0, -0.20, 0.0, 0.0, 0.0], 2030, "S2 shock, full graph")
exposure([0.0, -0.20, 0.0, 0.0, 0.0], 2024, "S2 shock, graph as of 2024")

# When the model fails: non-matches that share a name are mostly a parent and a same-named subsidiary.
c_dep = 0.9
i_dep = 0.8
u_full_ind = u[0] * u[1] * u[2]
u_full_dep = u[0] * c_dep * i_dep
w_dep = log(m[0] * m[1] * m[2] / u_full_dep) / ln2
odds_dep = prior_odds * 2 ** w_dep
print("Dependent fields, country rate if names differ percent:", f"{(u[1] - u[0] * c_dep) / (1 - u[0]) * 100:.1f}")
print("Dependent fields, industry rate if names differ percent:", f"{(u[2] - u[0] * i_dep) / (1 - u[0]) * 100:.1f}")
print("Full agreement among non-matches, independence percent:", f"{u_full_ind * 100:.2f}")
print("Full agreement among non-matches, dependent fields percent:", f"{u_full_dep * 100:.2f}")
print("Dependent fields, ratio of full-agreement rates:", f"{u_full_dep / u_full_ind:.0f}")
print("Dependent fields, P1 weight:", f"{w_dep:.3f}")
print("Dependent fields, P1 posterior match probability:", f"{odds_dep / (1 + odds_dep):.4f}")
print("Dependent fields, P1 non-match share percent:", f"{100 / (1 + odds_dep):.1f}")
band = "review"
if w_dep >= 8:
    band = "link"
if w_dep <= 2:
    band = "non-link"
print("Dependent fields, P1 decision:", band)""",
        "expected": None,
        "task": "The vendor corrects Cedar Semiconductor's industry code to 36, and a second labelled sample changes the country probabilities to m = 0.99 and u = 0.30. Recompute the country weights and the scores, decisions and posterior match probabilities of P1 to P4 with the same thresholds and a 2% prior. Then Cedar Wafer (S1) recovers and Cedar Chem (S2) suffers a −30% output shock: compute D's and C's total exposure with the full graph and with the graph as known in 2024. Explain which pair's decision changed and why, and what a 2024 backtest would have overstated.",
        "solution": "Country weights: agree log₂(0.99/0.30) = 1.7225 and disagree log₂(0.01/0.70) = −6.1293. P1: 6.5699 + 1.7225 + 3.0875 = 11.380, a link, posterior 0.9819. P2 now agrees on industry too: 6.5699 + 1.7225 + 3.0875 = 11.380, so it moves from review to link, posterior 0.9819. P3: −4.3074 + 1.7225 + 3.0875 = 0.503, non-link, posterior 0.0281. P4: −4.3074 − 6.1293 + 3.0875 = −7.349, non-link, posterior 0.0001. P2 changed because its only disagreement was a coding error; correcting the data did what the review band was there for. Country agreement is now worth less (1.72 instead of 2.29) because 30% of non-matches share a country, and country disagreement costs more. For the −30% S2 shock with the full graph: M is exposed 0.2 × −30% = −6.0%; D gets 0.1 × −30% = −3.0% directly and 0.5 × −6.0% = −3.0% through M, −6.0% in all; C gets 0.2 × −6.0% = −1.2% through M, 0.3 × −3.0% = −0.9% through D's direct link and 0.3 × −3.0% = −0.9% through M and D, −3.0% in all. With the graph as known in 2024, the D-from-S2 edge is missing: D's exposure is −3.0% and C's is −1.2% − 0.9% = −2.1%. A 2024 backtest on the full graph would have doubled D's exposure and overstated C's by 0.9 points, using a relationship disclosed only in 2025.",
        "questions": [
            ('A matching field has m = 0.90 (probability that true matches agree) and u = 0.05 (probability that non-matches agree). Using base-2 logarithms, what is its Fellegi–Sunter agreement weight?', '4.17', '2.89', '1.26', 'The agreement weight is log₂(m/u) = log₂(0.90/0.05) = log₂ 18 = 4.17. The figure 2.89 is the natural logarithm, ln 18, and 1.26 is the base-10 logarithm, log₁₀ 18. Both measure the same ratio in different units, but mixing bases across fields breaks the sum and the thresholds.'),
            ('What does blocking do in record linkage, and what does it cost?', 'It compares only pairs that share a key, so true matches in different blocks are never compared', 'It removes pairs whose scores fall in the review band, so the clerks see fewer pairs to resolve', 'It merges records that share a key, so duplicate records inside one file disappear early', 'Blocking restricts comparisons to pairs with a common key, such as country and the first name token, which turns a quadratic search into a manageable one; its cost is lost recall for matches whose keys differ, which several blocking passes reduce. Removing review-band pairs is a decision rule, not blocking, and blocking compares records rather than merging them.'),
            ("Firm X buys 40% of its inputs from Y, and Y buys 50% of its inputs from Z. X does not buy from Z directly. Z's output falls by 20%. In the linear model e = A²s, what is X's two-hop exposure?", '−4%', '−10%', '−8%', "Y's one-hop exposure is 0.5 × (−20%) = −10%, and X's two-hop exposure is 0.4 × (−10%) = −4%. The figure −10% is Y's exposure, not X's. The figure −8% applies X's 40% share directly to Z's shock, as if X bought from Z."),
            ('A news dataset is joined to prices by ticker. A ticker that belonged to a company delisted in 2020 was assigned to a new, unrelated listing in 2022. Which join attaches each story to the right company?', 'Join on ticker and date through a mapping table with validity intervals', 'Join on ticker and take the company that has used the ticker most recently', 'Join on ticker and drop tickers that changed hands during the sample', 'A dated mapping (ticker, entity, valid from, valid to) attaches 2019 stories to the old company and 2023 stories to the new one, and leaves 2021 stories unmatched. Taking the most recent user attaches old stories to the new company. Dropping reused tickers throws away valid history and biases the sample toward companies that never changed.'),
        ],
        "references": [
            ('Fellegi & Sunter 1969 · A Theory for Record Linkage', 'https://doi.org/10.1080/01621459.1969.10501049'),
            ('GLEIF · Introducing the Legal Entity Identifier (LEI)', 'https://www.gleif.org/en/about-lei/introducing-the-legal-entity-identifier-lei'),
            ('OpenFIGI · Overview of the Financial Instrument Global Identifier', 'https://www.openfigi.com/about/overview'),
        ],
        "terms": [
            ('Fellegi–Sunter weight', "The logarithm of the ratio between the probability of a field's comparison result for true matches and for non-matches. Summed over fields, it ranks candidate pairs from likely match to likely non-match."),
            ('Blocking', 'Comparing only record pairs that share a key, such as country and a name token, to avoid comparing every record with every other; true matches with different keys are lost.'),
            ('Legal Entity Identifier', 'A 20-character code under the ISO 17442 standard that identifies one legal entity and links to its reference data, including ownership.'),
        ],
    },
    {
        "id": '34.7',
        "part": 2,
        "title": 'Satellite, web and supply-chain data: nowcasts, panel drift and lead–lag tests',
        "objective": 'Evaluate an alternative-data series as a nowcast with its slope and standard error, remove panel-coverage drift with a same-store index, combine a noisy alternative measure with an official one by inverse-variance weights, and test a customer–supplier lead–lag relation without overstating a small sample.',
        "principle": r"""Lesson 2.22 listed the main kinds of alternative data and warned that a vendor adding merchants can look like a sales boom. Lesson 8.16 drew a transmission map and quoted Cohen and Frazzini on customer–supplier links. This lesson asks the quantitative questions a research desk must answer before such a series enters a model: how much does it explain, what does panel change do to it, how should it be combined with official data, and how much can a short history show?

**Kinds of alternative data.** Classify a dataset by what it observes and how it is collected, because each pair has its own failure modes:
- **What it observes:** transactions (card or receipt panels), locations and foot traffic, imagery (car counts in parking lots, lights at night, ships, crops), the web (prices, job postings, app activity, reviews), supply-chain links (customer disclosures, shipping records) and text (Lessons 34.1–34.5).
- **How it is collected:** a panel of consenting users, a licensed partner feed, public web pages, or sensors. Each route has its own consent, terms and coverage questions, and the answers belong in the provenance record (Lesson 34.8).

**What the research shows.**
- **Night lights as a growth measure.** Henderson, Storeygard and Weil (2012) propose satellite data on lights at night as a proxy for income growth and combine it with official measures, assuming that the measurement error in lights is uncorrelated with that in national accounts. For countries with good national accounts, lights add little; for countries with the worst accounts, the optimal estimate is a composite with roughly equal weights, and among poor-data countries their estimate of average annual growth differs from official data by as much as 3 percentage points.
- **Alternative data and prices.** Zhu (2019) studies what happens when real-time indicators such as consumer transactions and satellite images become available to investors. She finds that price informativeness increases through lower information-acquisition costs, especially where sophisticated investors have stronger incentives to uncover information, and that managers reduce opportunistic trading and invest more efficiently.
- **Customer–supplier links.** Cohen and Frazzini (2008) use firms' principal customers to identify economically linked firms and show that stock prices do not promptly incorporate news about related firms, which generates predictable subsequent returns (Lesson 8.16 quoted the size of their long–short alphas). Their hypothesis is limited investor attention.

**Combining a noisy alternative with an official figure.** If an official estimate $g_o$ and an alternative estimate $g_a$ are both unbiased for the true growth, with uncorrelated errors of variance $\sigma_o^2$ and $\sigma_a^2$, the minimum-variance combination is
$$\hat g=(1-\lambda)\,g_o+\lambda\,g_a,\qquad \lambda=\frac{\sigma_o^2}{\sigma_o^2+\sigma_a^2},\qquad \operatorname{Var}(\hat g)=\Big(\frac{1}{\sigma_o^2}+\frac{1}{\sigma_a^2}\Big)^{-1}.$$
Equal noise gives equal weights, which matches the composite Henderson, Storeygard and Weil find for the worst-data countries; a precise official figure leaves little weight for the alternative. The formula fails if the errors are correlated, for instance when both measures miss the same informal activity.

**Nowcasting with a short history.** Regress reported growth on the alternative series' growth over the same periods. With $n$ quarters and one regressor the slope's standard error has $n-2$ degrees of freedom; seven quarterly changes leave five. Report the slope, its standard error and the correlation, and judge the series out of sample on quarters it was not fitted to.

**Panel bias and coverage drift.** A vendor's panel changes: stores, cards or devices join and leave. A raw total then grows with the panel, not with the business. A **same-store index** fixes this by computing each period's growth only over units observed in both periods, then chaining the growth rates:
$$g^{\text{same}}_t=\frac{\sum_{i\in S_{t-1}\cap S_t}x_{i,t}}{\sum_{i\in S_{t-1}\cap S_t}x_{i,t-1}}-1.$$
Panels also drift in composition, for example toward younger users or urban stores, which a same-store index does not fix; compare the panel's mix with an external benchmark each year.

**Lead–lag tests.** For a lag of one period, correlate the customer's return at $t-1$ with the supplier's return at $t$. Under no relation, a sample correlation $r$ from $n$ pairs has approximate standard error $\sqrt{(1-r^2)/(n-2)}$ and $t=r\sqrt{(n-2)/(1-r^2)}$, compared with Student's $t$ with $n-2$ degrees of freedom. Overlapping or autocorrelated returns make this too optimistic, and testing many lags and pairs needs the multiple-testing corrections of Lesson 3.28.

**Legality and vendor diligence.** Collecting web data raises questions about a site's terms of use, copyright, database rights (in the EU and UK), personal-data protection law and, in some jurisdictions, computer-misuse law. The list is illustrative and is not legal advice: the rules differ by country and change over time, so get legal review before collecting. For a purchased dataset, ask how it is collected, under what consent, from which panel, since when, and whether any input could be material non-public information (Lesson 2.22). Verify the answers; do not just file them.

**Evidence.** Synthetic: the car counts, revenues, growth estimates and returns in the worked example are invented. The findings on night lights, price informativeness and customer–supplier links are historical observations reported by Henderson, Storeygard and Weil (2012), Zhu (2019) and Cohen and Frazzini (2008); the combination weights come from a theoretical model, evaluated at fictional parameters, that assumes unbiased estimates with uncorrelated errors.""",
        "case": r"""Cedar Capital evaluates a fictional vendor's weekly parking-lot car counts for PT Cedar Retail Tbk, aggregated to quarters. All figures are synthetic.

**Step 1: the data.** Reported revenue over eight quarters is Rp 1,000, 1,020, 1,050, 1,040, 1,070, 1,100, 1,090 and 1,130 billion. The vendor's panel had 40 stores, with quarterly counts of 400, 406, 421, 414, 431, 438, 440 and 449 thousand cars. From the fifth quarter the vendor added 10 stores, which contributed 80, 85, 86 and 90 thousand cars, so the raw totals for quarters 5 to 8 are 511, 523, 526 and 539.

**Step 2: growth rates.** Quarter-on-quarter revenue growth is 2.00, 2.94, −0.95, 2.88, 2.80, −0.91 and 3.67 percent. Same-store car growth is 1.50, 3.69, −1.66, 4.11, 1.62, 0.46 and 2.05 percent. Raw car growth is identical except in quarter 5, where it is $511/414-1=23.43\%$, and then 2.35, 0.57 and 2.47 percent.

**Step 3: nowcast fit.**
- Same-store: correlation 0.8068 with revenue growth, slope 0.7916 with standard error 0.2592, so $t=3.05$ on 5 degrees of freedom.
- Raw: correlation 0.4189, slope 0.0946 with standard error 0.0917.

The panel jump in quarter 5 is a single huge outlier with no matching revenue change, and it flattens the slope by a factor of eight. Even the same-store fit rests on seven points: a 95% interval for its slope, $0.7916\pm2.571\times0.2592$, runs from 0.125 to 1.458.

**Step 4: combining with an official estimate.** For a fictional region, official statistics show growth of 5.0% and a lights-based estimate gives 2.0%, with an error standard deviation of 3 points.
- If the official figure is as noisy as the lights (3 points), $\lambda=0.5$ and the composite is 3.50%, with an error standard deviation of 2.12 points.
- If the official figure is precise (1 point), $\lambda=1/(1+9)=0.1$ and the composite is 4.70%, with an error standard deviation of 0.95 points.

**Step 5: a supply-chain lead–lag test.** Over eleven fictional months, a customer's monthly returns are 1.2, −0.8, 2.1, 0.4, −1.5, 0.9, −0.3, 1.8, −1.1, 0.6 and 0.2 percent, and its supplier's are 0.3, 0.9, −0.2, 0.4, −0.5, −0.6, 0.8, 0.3, −0.1, 0.2 and −0.7 percent. Pairing the customer's return in month $t-1$ with the supplier's in month $t$ gives 10 pairs with correlation 0.3896. Its standard error is $\sqrt{(1-0.3896^2)/8}=0.3256$, so $t=1.20$, below the two-sided 5% critical value of 2.31 for 8 degrees of freedom. The sign agrees with Cohen and Frazzini's mechanism, but ten months cannot distinguish it from zero; even an apparently strong 0.6 would have a standard error near 0.28.""",
        "workflow": r"""**Tools.** pandas for panel bookkeeping and statsmodels for the nowcast. The recipe was checked with pandas 3.0 and statsmodels 0.15 on synthetic data:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

panel = pd.DataFrame({                                     # store 3 joins in the second quarter
    "store": [1, 2, 1, 2, 3],
    "quarter": ["Q1", "Q1", "Q2", "Q2", "Q2"],
    "cars": [210, 190, 214, 196, 80],
})
wide = panel.pivot(index="store", columns="quarter", values="cars")
both = wide.dropna()                                       # stores observed in both quarters
print("raw growth:", wide["Q2"].sum() / wide["Q1"].sum() - 1)
print("same-store growth:", both["Q2"].sum() / both["Q1"].sum() - 1)

signal = np.array([1.50, 3.69, -1.66, 4.11, 1.62, 0.46, 2.05]) / 100   # same-store growth
revenue = np.array([2.00, 2.94, -0.95, 2.88, 2.80, -0.91, 3.67]) / 100
fit = sm.OLS(revenue, sm.add_constant(signal)).fit()
print(fit.params, fit.bse)                                 # slope 0.79, standard error 0.26
```

With longer histories, use `fit(cov_type="HAC", cov_kwds={"maxlags": ...})` for autocorrelated errors (Lesson 3.11); with seven observations a HAC estimate is itself unreliable. For an out-of-sample check, refit on an expanding window and predict each next quarter before its revenue is reported, using only vendor data delivered by then.

**Diagnostics.**
- Plot the panel size (stores, cards, devices) beside the raw series. Every break in panel size needs a same-panel version of the series.
- Compare the panel's composition with an external benchmark (store formats, regions, user ages) every year.
- Report the nowcast's out-of-sample error against a naive forecast, such as last quarter's growth.
- For each lead–lag pair, report the correlation, its standard error, the number of pairs and the number of pairs and lags you tried.

**Failure modes.**
- Reading panel growth as sales growth, as in quarter 5.
- Fitting the nowcast on revised revenue and testing it on first reports, or the reverse.
- Treating the vendor's correlation charts as evidence: they are usually in sample, on the vendor's chosen period.
- Searching many supplier–customer pairs and lags and reporting the best.
- Collecting web data without checking the site's terms and the applicable law.

**When the model fails.** The composite of Step 4 assumes that the two errors are uncorrelated. Suppose instead that the official statistics and the lights both miss the same informal activity, so their errors have correlation 0.5, with the good-data standard deviations of 1 and 3 points. The desk still puts weight 0.1 on the lights and reports 4.70% with an error standard deviation of 0.95 points. The estimate itself is unchanged, but its true error variance is 1.17, not the 0.90 the formula assumes: a standard deviation of 1.08 points, less precise than the official figure alone, which the composite claimed to improve. With these errors the minimum-variance weight on the lights is −0.07, and once the correlation exceeds 0.33, the ratio of the two standard deviations, any positive weight on the lights makes the estimate worse. The diagnostic is the spread of the gap between the two estimates across regions or years: with uncorrelated errors its standard deviation should be 3.16 points, and with correlation 0.5 it is 2.65. A gap that varies less than the stated error variances allow means that the errors move together or that the stated variances are too large; comparing both series with a later, independent benchmark tells the two apart.

**What to report.** The vendor, dataset version and delivery lag; the panel size and composition over time; the same-store construction; the nowcast slope, correlation and out-of-sample error with standard errors; for any combination, the assumed error variances; and the provenance and legal review status.""",
        "formula": 'g^{\\text{same}}_t=\\frac{\\sum_{i\\in S_{t-1}\\cap S_t}x_{i,t}}{\\sum_{i\\in S_{t-1}\\cap S_t}x_{i,t-1}}-1,\\qquad \\lambda=\\frac{\\sigma_o^2}{\\sigma_o^2+\\sigma_a^2},\\qquad \\text{SE}(r)\\approx\\sqrt{\\frac{1-r^2}{n-2}}',
        "language": 'python',
        "code": r"""from math import sqrt

rev = [1000, 1020, 1050, 1040, 1070, 1100, 1090, 1130]
same = [400, 406, 421, 414, 431, 438, 440, 449]
added = [0, 0, 0, 0, 80, 85, 86, 90]

def growth(levels, extra, use_extra, i):
    a = levels[i] + use_extra * extra[i]
    b = levels[i - 1] + use_extra * extra[i - 1]
    return a / b - 1

def fit(use_extra):
    mx = 0.0
    my = 0.0
    for i in range(1, 8):
        mx += growth(same, added, use_extra, i) / 7
        my += growth(rev, added, 0, i) / 7
    sxx = 0.0
    syy = 0.0
    sxy = 0.0
    for i in range(1, 8):
        dx = growth(same, added, use_extra, i) - mx
        dy = growth(rev, added, 0, i) - my
        sxx += dx * dx
        syy += dy * dy
        sxy += dx * dy
    slope = sxy / sxx
    resid = syy - slope * sxy
    se = sqrt(resid / 5 / sxx)
    return [sxy / sqrt(sxx * syy), slope, se]

# Step 2: the quarter-5 growth rates.
print("Quarter 5 revenue growth percent:", f"{growth(rev, added, 0, 4) * 100:.2f}")
print("Quarter 5 same-store car growth percent:", f"{growth(same, added, 0, 4) * 100:.2f}")
print("Quarter 5 raw car growth percent:", f"{growth(same, added, 1, 4) * 100:.2f}")

# Step 3: nowcast fits.
s = fit(0)
r = fit(1)
print("Same-store correlation:", f"{s[0]:.4f}")
print("Same-store slope:", f"{s[1]:.4f}")
print("Same-store slope SE:", f"{s[2]:.4f}")
print("Same-store slope t:", f"{s[1] / s[2]:.2f}")
print("Same-store slope 95% low:", f"{s[1] - 2.571 * s[2]:.3f}")
print("Same-store slope 95% high:", f"{s[1] + 2.571 * s[2]:.3f}")
print("Raw correlation:", f"{r[0]:.4f}")
print("Raw slope:", f"{r[1]:.4f}")
print("Raw slope SE:", f"{r[2]:.4f}")

# Step 4: inverse-variance combination of official and lights-based growth.
def combine(g_off, sd_off, g_alt, sd_alt):
    lam = sd_off * sd_off / (sd_off * sd_off + sd_alt * sd_alt)
    sd = sqrt(1 / (1 / (sd_off * sd_off) + 1 / (sd_alt * sd_alt)))
    return [lam, (1 - lam) * g_off + lam * g_alt, sd]

poor = combine(5.0, 3.0, 2.0, 3.0)
good = combine(5.0, 1.0, 2.0, 3.0)
print("Weight on lights, poor official data:", f"{poor[0]:.2f}")
print("Composite growth, poor official data percent:", f"{poor[1]:.2f}")
print("Composite error SD, poor official data:", f"{poor[2]:.2f}")
print("Weight on lights, good official data:", f"{good[0]:.2f}")
print("Composite growth, good official data percent:", f"{good[1]:.2f}")
print("Composite error SD, good official data:", f"{good[2]:.2f}")

# Step 5: customer return at t-1 against supplier return at t.
cust = [1.2, -0.8, 2.1, 0.4, -1.5, 0.9, -0.3, 1.8, -1.1, 0.6, 0.2]
supp = [0.3, 0.9, -0.2, 0.4, -0.5, -0.6, 0.8, 0.3, -0.1, 0.2, -0.7]
mx = 0.0
my = 0.0
for t in range(1, 11):
    mx += cust[t - 1] / 10
    my += supp[t] / 10
sxx = 0.0
syy = 0.0
sxy = 0.0
for t in range(1, 11):
    sxx += (cust[t - 1] - mx) ** 2
    syy += (supp[t] - my) ** 2
    sxy += (cust[t - 1] - mx) * (supp[t] - my)
rho = sxy / sqrt(sxx * syy)
se_rho = sqrt((1 - rho * rho) / 8)
print("Lead-lag pairs:", 10)
print("Lead-lag correlation:", f"{rho:.4f}")
print("Lead-lag SE:", f"{se_rho:.4f}")
print("Lead-lag t:", f"{rho / se_rho:.2f}")

# When the model fails: official and lights errors have correlation 0.5 (good-data case).
rho_e = 0.5
so = 1.0
sa = 3.0
lam = good[0]
cov = rho_e * so * sa
var_true = (1 - lam) ** 2 * so * so + lam * lam * sa * sa + 2 * lam * (1 - lam) * cov
lam_best = (so * so - cov) / (so * so + sa * sa - 2 * cov)
var_best = so * so * sa * sa * (1 - rho_e * rho_e) / (so * so + sa * sa - 2 * cov)
print("Composite error variance, uncorrelated assumption:", f"{good[2] ** 2:.2f}")
print("Correlated errors, true composite error variance:", f"{var_true:.2f}")
print("Correlated errors, true composite error SD:", f"{sqrt(var_true):.2f}")
print("Correlated errors, best weight on lights:", f"{lam_best:.2f}")
print("Correlated errors, best composite error SD:", f"{sqrt(var_best):.2f}")
print("Correlation above which any lights weight hurts:", f"{so / sa:.2f}")
print("Gap SD, uncorrelated errors:", f"{sqrt(so * so + sa * sa):.2f}")
print("Gap SD, correlation 0.5:", f"{sqrt(so * so + sa * sa - 2 * cov):.2f}")""",
        "expected": None,
        "task": "The vendor discloses that two stores in the original panel closed after quarter 6, and that its 40-store counts for quarters 7 and 8 (440 and 449 thousand) include 22 thousand cars a quarter that it imputed for the two closed stores. The 38 continuing stores counted 416 thousand in quarter 6, 418 thousand in quarter 7 and 427 thousand in quarter 8. Recompute same-store growth for quarters 7 and 8 using only the 38 stores, then the same-store correlation, slope and slope standard error over the seven changes (quarters 2 to 6 unchanged). Then redo Step 4 for a region where the official figure's error standard deviation is 2 points and the lights-based error is 4 points, with the same 5.0% and 2.0% estimates. Interpret: what did the closures and the imputation do to the original series, and why does the composite lean toward the official figure?",
        "solution": "Quarter 7 same-store growth over the 38 continuing stores is 418/416 − 1 = 0.48%, and quarter 8 is 427/418 − 1 = 2.15%; the 40-store series had shown 0.46% and 2.05%. The difference is small only because the vendor imputed the two closed stores at 22 thousand a quarter, their quarter-6 count, which is close to the panel average (11.0 thousand per store against 10.95 thousand). The imputation reports cars that were never counted and hides whatever happened at those stores before they closed; a store that closes may be one whose traffic was falling, so imputed values can bias the series, and the same-store index should use only counted stores. With the seven same-store changes 1.50, 3.69, −1.66, 4.11, 1.62, 0.48 and 2.15 percent against revenue growth 2.00, 2.94, −0.95, 2.88, 2.80, −0.91 and 3.67 percent, the correlation is 0.8125, the slope 0.7967 and its standard error 0.2556 (t = 3.12 on 5 degrees of freedom), essentially the earlier fit. For the combination, λ = 2²/(2² + 4²) = 0.2, so the composite is 0.8 × 5.0 + 0.2 × 2.0 = 4.40%, with error standard deviation √(1/(1/4 + 1/16)) = 1.79 points. The composite leans toward the official figure because its error variance (4) is a quarter of the lights' (16), and inverse-variance weights give each estimate weight in proportion to its precision. Both conclusions rest on assumptions: that the error variances are known, and that the two errors are uncorrelated.",
        "questions": [
            ("Last quarter a vendor's panel had 40 stores with 400 thousand visits. This quarter it has 50 stores with 520 thousand visits, of which the original 40 stores account for 412 thousand. What is same-store growth?", '3.0%', '30.0%', '4.0%', "Same-store growth uses only stores observed in both quarters: 412/400 − 1 = 3.0%. The figure 30.0% is raw panel growth, 520/400 − 1, which counts 10 new stores as sales growth. The figure 4.0% compares visits per store, 10.4 against 10.0, which still mixes in the new stores' traffic."),
            ("In Henderson, Storeygard and Weil's framework, when does a lights-based growth estimate deserve a weight close to that of official GDP growth?", 'When the official national accounts are poor, so their errors are as large', 'When the official national accounts are good, so lights can be calibrated well', 'When the errors of lights and of official accounts are strongly correlated', "The authors find that lights add little where national accounts are good, while for the worst-data countries the optimal composite gives roughly equal weights. Inverse-variance weighting explains why: equal error variances give equal weights. Their framework assumes the two measurement errors are uncorrelated; with strongly correlated errors, lights would repeat the official figure's mistakes instead of correcting them."),
            ('A customer–supplier lead–lag correlation of 0.40 is estimated on 12 monthly pairs. Using SE ≈ √((1 − r²)/(n − 2)), what is its approximate standard error?', '0.29', '0.26', '0.32', 'SE = √((1 − 0.16)/(12 − 2)) = √0.084 = 0.29, so t = 0.40/0.29 = 1.38, below conventional critical values. The figure 0.26 divides by n = 12 instead of n − 2. The figure 0.32 is √(1/10), which leaves out the 1 − r² factor.'),
            ('In its 2021 action against App Annie, its first enforcement action charging an alternative-data provider with securities fraud, what did the SEC find?', 'It misrepresented to trading firms how its app-performance estimates were derived', "It built its estimates from app-store pages scraped without the stores' consent", "It traded for its own account on estimates ahead of companies' earnings", 'The SEC found that App Annie and its co-founder misrepresented how the estimates were derived, including that confidential company data were used to alter them from late 2014 to mid-2018 despite assurances of aggregation and anonymization. The order concerns misrepresentation and the use of confidential data, not scraping. The SEC said App Annie shared ideas for how its trading-firm customers could trade ahead of earnings; it did not find that App Annie traded itself.'),
        ],
        "references": [
            ('Cohen & Frazzini 2008 · Economic Links and Predictable Returns', 'https://doi.org/10.1111/j.1540-6261.2008.01379.x'),
            ('Zhu 2019 · Big Data as a Governance Mechanism', 'https://doi.org/10.1093/rfs/hhy081'),
            ('Henderson, Storeygard & Weil 2012 · Measuring Economic Growth from Outer Space', 'https://doi.org/10.1257/aer.102.2.994'),
            ('U.S. SEC · SEC Charges App Annie and its Founder with Securities Fraud (2021-176)', 'https://www.sec.gov/newsroom/press-releases/2021-176'),
        ],
        "terms": [
            ('Same-store index', 'A series whose growth in each period is computed only over the units (stores, cards, devices) observed in both periods, so panel additions and closures do not register as growth.'),
            ('Nowcast', "An estimate of a current-period figure, such as this quarter's revenue, made before the official figure is reported, from data that arrive sooner."),
            ('Inverse-variance weighting', "Combining unbiased estimates with weights proportional to one over each estimate's error variance, which minimizes the combined error variance when the errors are uncorrelated."),
        ],
    },
    {
        "id": '34.8',
        "part": 2,
        "title": 'Point-in-time validation: availability, backfill, decay, embargo and provenance',
        "objective": 'Validate an alternative dataset point in time: separate event time from availability time, measure what backfilled rows add to a backtest, estimate post-publication decay with its standard error, set an embargo from the delivery-lag distribution, and score a provenance checklist with gating items.',
        "principle": r"""Lesson 2.21 separated period end, filing time and ingestion time; Lesson 2.12 warned about backfilled histories in fund databases; Lesson 8.10 used vintage archives such as ALFRED; Lesson 7.7 purged overlapping labels; and Lesson 4.32 quoted McLean and Pontiff on the decay of published predictors. This lesson assembles those pieces into a validation protocol for a purchased or collected alternative dataset. Every step asks the same question: could this row, in this form, have been used at that time?

**Event time is not availability time.** Each record has an **event time** (the week the cars were counted, the day the card was charged), a **delivery time** (when the vendor's file arrived) and an **ingestion time** (when it was stored). The earliest moment a signal can use the record is
$$t_{\text{avail}}=\max(t_{\text{delivery}},\,t_{\text{ingest}})+\text{processing},$$
and a backtest must index every feature by it, never by event time. A vendor's documentation often states a typical lag; the distribution of actual lags, including the late tail, is what matters.

**Vintages and revisions.** Vendors revise: late data arrive, panels are reweighted, models change. A dataset that keeps only the latest value of each row tells you what is believed now, not what was known then. Keep every vintage, as ALFRED does for economic series, so that the value as of any decision date can be rebuilt.

**Backfill.** When a dataset launches, or when a new store, card issuer or app joins its panel, the vendor often creates history for periods before the data existed in that form. Such rows were built after the fact, sometimes with a model fitted on the whole history, including the outcomes the backtest will try to predict. Tag every row with its creation time. A backtest on **as-first-seen** data uses each row only from its creation; a backtest on the backfilled history uses rows that did not exist at the decision time. The gap between the two is a measure of how much a result depends on reconstructed history. A related warning sign is the **vendor-history-start effect**: performance that is strong before the dataset was first sold and weaker after it.

**Survivorship in vendor histories.** A vendor's current coverage list contains the companies it covers today. Companies that were delisted, merged or dropped from the panel may be missing from the history, which then describes survivors only. Ask for the coverage universe as of each date, and check that delisted firms appear.

**Data snooping.** Lo and MacKinlay (1990) show that tests of asset pricing models can give misleading inferences when properties of the data are used to construct the test statistics, for example when portfolios are sorted on an empirically motivated characteristic, and that the effect can be substantial. With alternative data, the snooping often happens before the data reach you: a vendor's sales deck shows the transformations, universes and periods that worked. Treat its examples as in-sample, and keep a hold-out that starts after your purchase date.

**Estimated weights are data too.** Jegadeesh and Wu (2013) quantify document tone with term weights estimated from the market's reaction to 10-K filings; they find that the choice of term weighting is at least as important as the word list, and their approach avoids subjectively splitting words into positive and negative lists. Any weight estimated from returns, by that method or another, must in a backtest be estimated only from filings whose reaction windows ended before the scoring date.

**Post-publication decay.** Lesson 4.32 quoted McLean and Pontiff's finding that published predictors earned less out of sample and after publication. For a dataset or signal, compare the mean information coefficient (IC, Lesson 2.38) before and after a publication or launch date $\tau$:
$$\hat\Delta=\overline{IC}_{\text{pre}}-\overline{IC}_{\text{post}},\qquad \text{SE}(\hat\Delta)=\sqrt{\frac{s_{\text{pre}}^2}{n_{\text{pre}}}+\frac{s_{\text{post}}^2}{n_{\text{post}}}},$$
with sample standard deviations. Monthly ICs are noisy, so two years on each side rarely settle the question; report the estimate, its standard error and both means.

**Setting the embargo.** The embargo is the delay between a record's event time and its first permitted use, in training and in testing. Set it from the observed delivery lags: a median makes many rows usable before they arrived, while the maximum (or a high quantile, with a documented rule for later rows) does not. Apply the same embargo when purging training labels.

**Provenance checklist.** Score each of eight items 0 (missing), 1 (partial) or 2 (documented and verified):
1. source identified;
2. collection method documented;
3. consent and terms of use reviewed;
4. licence covers the intended use, for example commercial research;
5. material non-public information (MNPI) review: could any input be confidential company data?
6. vintages kept;
7. backfilled rows flagged;
8. coverage history, including dropped entities.

Items 3 and 5 are gates: each must score at least 1, whatever the total. The App Annie case shows why consent and MNPI are gates. The SEC found that from late 2014 to mid-2018 App Annie used non-aggregated and non-anonymized confidential company data to alter its model-generated estimates, and misrepresented to trading-firm customers how the estimates were generated. App Annie and its co-founder settled without admitting or denying the findings, with penalties of USD 10 million for the company and USD 300,000 for the co-founder.

**Evidence.** Synthetic: the rows, returns, ICs, lags and checklist scores in the worked example are invented. Lo and MacKinlay (1990) support the data-snooping warning with analytical calculations, simulations and empirical examples; the term-weighting result is a historical observation reported by Jegadeesh and Wu (2013); the App Annie facts come from the SEC's press release; and the late-delivery odds in the workflow follow from a theoretical result about exchangeable lags.""",
        "case": r"""Cedar Capital validates a fictional vendor's monthly retail-traffic dataset before using it. All figures are synthetic.

**Step 1: backfilled rows.** The vendor first delivered data in January 2021. Its first year of history has 1,200 store-month rows, of which 360 were created after the month they describe plus the normal delivery lag, because stores were added to the panel with their past history attached. That is 30% of the first-year rows. An as-first-seen backtest may use each of those 360 rows only from its creation date.

**Step 2: what backfill does to the backtest.** Over five years, the strategy built on the dataset has a mean annual excess return of 3.5% with 10% volatility on as-first-seen data, a Sharpe ratio of 0.35. On the backfilled history it has 8.0% with the same volatility, a Sharpe ratio of 0.80. Treating volatility as known, a five-year mean has standard error $10\%/\sqrt5$, so each Sharpe ratio has a standard error of about $1/\sqrt5=0.45$. That figure does not apply to the difference between the two: both backtests cover the same five years and share most of their rows, so their errors are strongly correlated, and the paired difference needs its own standard error, estimated from the period-by-period differences in returns. No test is needed to reject the larger figure, though: the backfilled rows could not have been traded, so only 0.35 is a backtest at all. More than half of the apparent Sharpe ratio came from rows that did not exist at the decision time.

**Step 3: decay after publication.** A white paper describing the signal was published at the end of a fictional year; the desk compares 12 monthly ICs before it (0.12, −0.04, 0.09, 0.15, 0.02, 0.07, −0.06, 0.11, 0.08, 0.01, 0.13, 0.04) with 12 after it (0.03, −0.08, 0.10, −0.02, 0.05, 0.12, −0.10, 0.04, 0.01, −0.03, 0.09, 0.03).
- Before: mean 0.0600, sample standard deviation 0.0670, $t=3.10$.
- After: mean 0.0200, sample standard deviation 0.0684, $t=1.01$.
- Difference: 0.0400 with standard error $\sqrt{0.0670^2/12+0.0684^2/12}=0.0276$, so $t=1.45$.

The post-publication mean is a third of the earlier one, which is consistent with decay, but 24 months cannot distinguish a fall of 0.04 from noise.

**Step 4: delivery lags and the embargo.** Ten deliveries arrived 3, 4, 3, 5, 4, 12, 3, 4, 6 and 4 days after the end of their event week. The median lag is 4 days.
- An embargo of 4 days treats 3 deliveries (lags 5, 6 and 12) as available before they arrived.
- An embargo of 6 days still mistimes 1 (the 12-day delivery).
- An embargo of 12 days mistimes none.

The desk sets the embargo at 12 days plus 1 day of processing, 13 days, and writes a rule for any later delivery: it is used only from its actual arrival.

**Step 5: provenance checklist.** Each of eight items is scored 0, 1 or 2: source identified 2, collection method documented 2, consent and terms reviewed 1, licence covers commercial research use 2, MNPI review 0, vintages kept 1, backfill flagged 2, coverage history 1. The total is 11 of 16, or 68.75%. Consent and MNPI review are gates that must score at least 1. The MNPI review scored 0 (the vendor would not say whether any input came from the companies it covers), so the dataset fails, whatever its total.""",
        "workflow": r"""**Tools.** Keep the dataset as an append-only table with event, delivery, creation and ingestion times, and derive every backtest view from it. The recipe was checked with pandas 3.0 on synthetic rows:

```python
import numpy as np
import pandas as pd

rows = pd.DataFrame({                                    # synthetic vendor rows
    "store": [1, 1, 2, 2],
    "event_month": pd.PeriodIndex(["2021-01", "2021-02", "2021-01", "2021-02"], freq="M"),
    "created": pd.to_datetime(["2021-02-04", "2021-03-05", "2021-09-15", "2021-09-15"]),
    "value": [100.0, 103.0, 80.0, 82.0],
})
decision = pd.Timestamp("2021-03-20")
embargo = pd.Timedelta(days=13)
first_seen = rows[rows["created"] + pd.Timedelta(days=1) <= decision]          # store 2 was backfilled
by_event = rows[rows["event_month"].dt.end_time + embargo <= decision]        # ignores creation time
print(len(first_seen), "rows as first seen;", len(by_event), "rows by event time")

lags = np.array([3, 4, 3, 5, 4, 12, 3, 4, 6, 4])
for e in (4, 6, 12):
    print("embargo", e, "days: deliveries used too early =", int((lags > e).sum()))

pre = np.array([0.12, -0.04, 0.09, 0.15, 0.02, 0.07, -0.06, 0.11, 0.08, 0.01, 0.13, 0.04])
post = np.array([0.03, -0.08, 0.10, -0.02, 0.05, 0.12, -0.10, 0.04, 0.01, -0.03, 0.09, 0.03])
diff = pre.mean() - post.mean()
se = np.sqrt(pre.var(ddof=1) / len(pre) + post.var(ddof=1) / len(post))
print("decay", round(diff, 4), "SE", round(se, 4))
```

For revised data, store each vintage with its own creation time and select, for each decision date, the latest vintage created before it; the same `merge_asof` pattern as Lesson 34.6 does this when both tables are sorted by time. For decay, a HAC standard error (Lesson 3.11) is more honest if monthly ICs are autocorrelated.

**Diagnostics.**
- The share of rows whose creation time is later than event time plus the stated lag, by year; a spike in the early years is backfill.
- Backtest Sharpe ratio, turnover and hit rate on as-first-seen data against the full history, and the period before the vendor's first delivery against the period after.
- Counts of covered entities by date, with delisted entities checked against an independent list.
- The delivery-lag distribution by month, with its maximum, and any change after a vendor system change.
- Mean IC before and after each publication or launch date, with standard errors.

**Failure modes.**
- Indexing features by event time.
- Accepting a vendor's history as if it had been delivered in real time.
- Treating a vendor's charts as an out-of-sample test.
- Setting the embargo at the typical lag.
- Summing a checklist so that a strong total hides a failed consent or MNPI review.

**When the model fails.** The 13-day embargo of Step 4 mistimes none of the ten deliveries it was set from, but that is an in-sample statement. If lags are exchangeable, for example independent draws from a stable process, the chance that the next delivery is later than all ten observed is 1/11, or 9.1%, whatever their distribution; rounding lags to whole days can only lower it. Over a year of 52 weekly deliveries the desk should then expect up to 4.7 deliveries later than 12 days, and the chance of at least one is up to 83.9%. Without the actual-arrival rule, each of them would enter a backtest before it arrived. The sample maximum is a weak guard for this reason: to bring the chance down to 1% per delivery, it would need 99 observed lags. The diagnostics above catch the problem only if they keep running: a monthly count of deliveries whose lag exceeded the embargo, beside the lag distribution, shows when the embargo is too short, and the actual-arrival rule makes the late deliveries harmless in the meantime. A vendor system change breaks exchangeability, so restart the count after one.

**What to report.** The dataset's version and first delivery date; the share of backfilled rows; backtest results on as-first-seen data, with the full-history result only as a comparison; decay estimates with standard errors; the embargo and the lag distribution behind it; and the scored checklist with its gates and the evidence for each score.""",
        "formula": 't_{\\text{avail}}=\\max(t_{\\text{delivery}},t_{\\text{ingest}})+\\text{processing},\\qquad \\hat\\Delta=\\overline{IC}_{\\text{pre}}-\\overline{IC}_{\\text{post}},\\qquad \\text{SE}(\\hat\\Delta)=\\sqrt{\\frac{s^2_{\\text{pre}}}{n_{\\text{pre}}}+\\frac{s^2_{\\text{post}}}{n_{\\text{post}}}}',
        "language": 'python',
        "code": r"""from math import sqrt

# Step 1: backfilled share of the first-year rows.
rows_first_year = 1200
backfilled = 360
print("Backfilled share of first-year rows percent:", f"{backfilled / rows_first_year * 100:.1f}")

# Step 2: Sharpe ratios from the given annual means and volatility.
years = 5
vol = 10.0
sr_seen = 3.5 / vol
sr_back = 8.0 / vol
se_sr = 1 / sqrt(years)
print("Sharpe ratio, as first seen:", f"{sr_seen:.2f}")
print("Sharpe ratio, backfilled history:", f"{sr_back:.2f}")
print("Approximate SE of each Sharpe ratio:", f"{se_sr:.2f}")
print("Share of apparent Sharpe from backfill percent:", f"{(sr_back - sr_seen) / sr_back * 100:.1f}")

# Step 3: mean IC before and after publication.
pre = [0.12, -0.04, 0.09, 0.15, 0.02, 0.07, -0.06, 0.11, 0.08, 0.01, 0.13, 0.04]
post = [0.03, -0.08, 0.10, -0.02, 0.05, 0.12, -0.10, 0.04, 0.01, -0.03, 0.09, 0.03]

def describe(xs):
    m = sum(xs) / len(xs)
    ss = 0.0
    for v in xs:
        ss += (v - m) ** 2
    sd = sqrt(ss / (len(xs) - 1))
    return [m, sd, m / (sd / sqrt(len(xs)))]

a = describe(pre)
b = describe(post)
se_d = sqrt(a[1] ** 2 / len(pre) + b[1] ** 2 / len(post))
print("Mean IC before:", f"{a[0]:.4f}")
print("SD of IC before:", f"{a[1]:.4f}")
print("t of mean IC before:", f"{a[2]:.2f}")
print("Mean IC after:", f"{b[0]:.4f}")
print("SD of IC after:", f"{b[1]:.4f}")
print("t of mean IC after:", f"{b[2]:.2f}")
print("Decay estimate:", f"{a[0] - b[0]:.4f}")
print("SE of decay:", f"{se_d:.4f}")
print("t of decay:", f"{(a[0] - b[0]) / se_d:.2f}")

# Step 4: delivery lags in days and three embargo choices.
lags = [3, 4, 3, 5, 4, 12, 3, 4, 6, 4]

def early(embargo):
    n = 0
    for g in lags:
        if g > embargo:
            n += 1
    return n

print("Deliveries used too early, 4-day embargo:", early(4))
print("Deliveries used too early, 6-day embargo:", early(6))
print("Deliveries used too early, 12-day embargo:", early(12))
print("Longest lag, days:", max(lags))

# Step 5: checklist with two gating items (consent = item 3, MNPI = item 5).
scores = [2, 2, 1, 2, 0, 1, 2, 1]
total = sum(scores)
gate_ok = scores[2] >= 1 and scores[4] >= 1
print("Checklist total:", total, "of", 2 * len(scores))
print("Checklist percent:", f"{total / (2 * len(scores)) * 100:.2f}")
print("Gates passed:", gate_ok)

# When the model fails: a future delivery can be later than every lag seen so far.
n_seen = len(lags)
print("Chance the next delivery exceeds every observed lag percent:", f"{100 / (n_seen + 1):.1f}")
print("Expected late deliveries in 52 weeks:", f"{52 / (n_seen + 1):.1f}")
print("Chance of at least one late delivery in 52 weeks percent:", f"{52 / (n_seen + 52) * 100:.1f}")
print("Observed lags needed for a 1% chance:", int(1 / 0.01) - 1)""",
        "expected": None,
        "task": "A second fictional vendor's history starts in 2019, but its first delivery was in July 2022; 45% of its first-year rows were backfilled. On as-first-seen data its strategy earns 2.4% a year with 8% volatility over four years; on the full history it earns 6.0% with 8% volatility. Its delivery lags for ten deliveries are 2, 2, 3, 2, 8, 2, 3, 2, 2 and 15 days. Its 12 monthly ICs before a publication date are 0.08, 0.02, 0.05, 0.10, −0.01, 0.06, 0.04, 0.07, 0.03, 0.09, 0.00 and 0.05, and the 12 after are 0.04, −0.02, 0.06, 0.01, 0.03, −0.04, 0.05, 0.02, 0.00, 0.03, −0.01 and 0.03. Its checklist scores are 2, 1, 2, 2, 2, 0, 1, 2 (vintages kept scores 0). Compute both Sharpe ratios with their approximate standard error, the share of the apparent Sharpe ratio due to backfill, the decay estimate with its standard error and t, the number of deliveries used too early with 3-day and 15-day embargoes, and the checklist total and gate result. Decide whether the dataset can enter research, and what the desk must ask the vendor first.",
        "solution": 'Sharpe ratios: 2.4/8 = 0.30 as first seen and 6.0/8 = 0.75 on the full history, each with standard error about 1/√4 = 0.50; that standard error does not apply to the difference, because the two backtests share the period and most rows; 60% of the apparent Sharpe ratio, (0.75 − 0.30)/0.75, comes from rows that did not exist at the decision time, and only 0.30 is a backtest. ICs: before, mean 0.0483 with sample standard deviation 0.0343 (t = 4.88); after, mean 0.0167 with standard deviation 0.0296 (t = 1.95). The decay estimate is 0.0317 with standard error √(0.0343²/12 + 0.0296²/12) = 0.0131, so t = 2.42: a fall of about two-thirds, and with these less noisy ICs it is about 2.4 standard errors, though 24 months remain a short sample and the publication date was chosen after the fact. Lags: a 3-day embargo mistimes 2 deliveries (8 and 15 days); a 15-day embargo mistimes none, so the embargo should be 15 days plus processing. Checklist: 2 + 1 + 2 + 2 + 2 + 0 + 1 + 2 = 12 of 16 (75%); both gates (consent 2, MNPI 2) pass. The dataset can enter research only on as-first-seen data with a 15-day-plus embargo, but the missing vintages (score 0) mean revised rows cannot be rebuilt as first delivered. Before use, the desk must ask the vendor for its revision history or begin archiving every delivery itself, and must treat all results before July 2022 as reconstructed history.',
        "questions": [
            ("A vendor's last eight deliveries arrived 2, 3, 3, 4, 3, 9, 2 and 3 days after their event week. A backtest assumes every record is usable 3 days after its event. How many of these deliveries does it use before they arrived?", '2', '6', '1', 'A delivery is used too early when its lag exceeds the assumed 3 days: the 4-day and 9-day deliveries, so 2. The figure 6 counts lags of 3 days or more, but a 3-day delivery is available on the assumed day. The figure 1 counts only the obvious 9-day outlier and misses the 4-day delivery.'),
            ('A dataset was first delivered in 2021, but the vendor supplies history from 2018. Why may the 2018–2020 part of a backtest look better than later live results?', 'Those rows were built after the fact by a vendor that knew the outcomes', "Those years had high volatility, which tends to raise a strategy's Sharpe ratio", 'Those rows reached clients late, so the backtest traded on them after prices moved', 'Rows for 2018–2020 were created in or after 2021, so the vendor could build them with knowledge of what happened, and nobody could have traded on them then; strong pre-launch performance is the vendor-history-start warning sign. Higher volatility does not raise Sharpe ratios in general. Late delivery would make a correctly timed backtest worse, not better.'),
            ("A signal's mean monthly IC is 0.05 over 36 months before a publication date and 0.02 over 36 months after, with a sample standard deviation of 0.09 in both periods. What are the standard error of the difference in means and its t-statistic?", 'SE 0.021, t 1.41', 'SE 0.015, t 2.00', 'SE 0.090, t 0.33', "SE = √(0.09²/36 + 0.09²/36) = √0.00045 = 0.0212, and t = 0.03/0.0212 = 1.41, so the decay is not statistically established. The pair 0.015 and 2.00 uses only one period's variance, √(0.09²/36). The pair 0.090 and 0.33 uses the standard deviation of a single month's IC instead of the standard error of a mean."),
            ('What do Lo and MacKinlay (1990) show about tests of asset pricing models?', 'Tests can mislead when the data guide the choice of the portfolio-sorting characteristic', 'Sorting stocks into portfolios by market value can reduce the bias from noisy single stocks', 'Data-snooping effects may shrink to little once each test portfolio holds many stocks', 'Their analytical calculations, simulations and two empirical examples show that using properties of the data to construct test statistics, such as sorting portfolios on an empirically motivated characteristic like market value, can bias inferences substantially. Sorting on market value is their example of the problem, not a cure, and nothing in their argument makes the bias shrink with larger portfolios.'),
        ],
        "references": [
            ('Lo & MacKinlay 1990 · Data-Snooping Biases in Tests of Financial Asset Pricing Models', 'https://doi.org/10.1093/rfs/3.3.431'),
            ('Jegadeesh & Wu 2013 · Word Power: A New Approach for Content Analysis', 'https://doi.org/10.1016/j.jfineco.2013.08.018'),
            ('U.S. SEC · SEC Charges App Annie and its Founder with Securities Fraud (2021-176)', 'https://www.sec.gov/newsroom/press-releases/2021-176'),
        ],
        "terms": [
            ('Backfill', 'History created after the period it describes, for example when a dataset launches or a new unit joins a panel with past data attached. It cannot be used before its creation time.'),
            ('As-first-seen data', 'A dataset in which each row is used only from the moment it was first delivered, in the form it had then, so that a backtest sees what a user would have seen.'),
            ('Embargo', "The delay between a record's event time and its first permitted use. It should cover the late tail of observed delivery lags, not just the typical lag."),
        ],
    },
    {
        "id": '34.9',
        "part": 3,
        "title": 'Capstone: a point-in-time event-driven research system for filings and news',
        "objective": 'Assemble filings, licensed news, entity resolution, text features, an as-of join, an event study and a walk-forward signal into one pipeline whose every number can be traced to a source and shown to use only information available at its decision time.',
        "principle": r"""This capstone assembles the course into one research system. Each stage answers a question raised in an earlier lesson, and every stage passes forward the same thing: a record with an identifier, a value and the time it became available.

**The pipeline.**
- **Filings (Lesson 34.3).** The SEC's page describes RESTful JSON APIs on `data.sec.gov` that need no authentication or API keys, and states: "Automated access must comply with SEC.gov's Privacy and Security Policy, as described in the Developer FAQs." Read the FAQs current on your access date for request headers and rates, and record that date. Keep each filing's accession number, form and acceptance time, and select XBRL facts by acceptance time, with amendments as separate rows.
- **News (Lesson 34.5).** Use a source whose licence covers your use, and keep the vendor's publication time, your receipt time and the story identifier. Remove syndicated duplicates before counting.
- **Entities (Lesson 34.6).** Link each document to a security-master entity through normalized names and dated identifier mappings, and send uncertain pairs to review.
- **Features (Lessons 34.1, 34.2 and 34.4).** Dictionary tone from a dated word-list vintage, embedding similarity from a model released before the sample, and a classifier trained only on earlier labels. Every feature inherits the latest availability time of its inputs.
- **Validation (Lessons 34.7 and 34.8).** Panel checks, backfill flags, an embargo set from the delivery-lag distribution, and a provenance checklist with gates.

**Availability and day 0.** A document's event time is when the thing it describes happened; its publication time is when it was released; its receipt time is when your system stored it. With a processing delay $\delta$,
$$t_{\text{avail}}=\max(t_{\text{pub}},\,t_{\text{rec}})+\delta.$$
A decision executed in the closing auction needs its order in by the auction's order cutoff, so a document counts for a day only if it is available by that day's cutoff. This course states the cutoff as a convention, 15 minutes before the close (15:45 for a 16:00 close); in practice, set it from the order deadlines of the auction you trade in plus your own order-handling time. Day 0 is the first trading day whose cutoff is at or after $t_{\text{avail}}$: the same day for a story available by the cutoff, the next trading day for one that arrives later. A pre-open filing has day 0 on the same day. Weekends and holidays come from an exchange calendar, and all times are converted to the market's time zone before comparison. The timing matters: Boudoukh, Feldman, Kogan and Richardson (2019) find that fundamental information identified in news accounts for 49.6% of overnight idiosyncratic volatility, against 12.4% during trading hours. The price effect of a story that arrives after the close falls in the next day's close-to-close return, which begins with the overnight move, so a backtest assigns it correctly only if it dates the story correctly.

**Reaction against tradable return.** An event study measures the price reaction. With market-adjusted abnormal returns (Lesson 8.18)
$$AR_{i,t}=R_{i,t}-R_{m,t},\qquad CAR_i=\sum_{\tau=0}^{1}AR_{i,\tau},\qquad \overline{CAR}=\frac1N\sum_i d_i\,CAR_i,$$
where $d_i=\pm1$ is the predicted direction from the text, so that $d_i\,CAR_i$ is positive when the reaction went the predicted way. The standard error is $s/\sqrt N$ with the sample standard deviation $s$ across events, which assumes independent events; events on the same date share market-wide news and need standard errors clustered by date. The day-0 return of an intraday event includes trading before the document appeared, so a CAR that starts on day 0 is a reaction measure, not a strategy return. A strategy that acts at the close of day 0 earns only from day +1 onward, after costs.

**Search and evaluation.** Lo and MacKinlay (1990) show that tests of asset pricing models can mislead when properties of the data are used to construct the test statistics, such as the characteristic used to sort portfolios, and that the effect can be substantial. Choosing event windows, thresholds and word lists by looking at the results is an analogous risk in this pipeline. Fix the event definitions, windows and signal rule before testing, count the variants tried, and evaluate walk-forward (Lesson 7.13): train on data available before each test period, test on the next, roll forward.

**Evidence.** Synthetic: the events, times, tone counts and returns in the worked example are invented, and four events illustrate the bookkeeping, not a result. The overnight and intraday volatility shares are historical observations reported by Boudoukh, Feldman, Kogan and Richardson (2019), and the data-snooping warning rests on the analysis of Lo and MacKinlay (1990).""",
        "case": r"""Cedar Capital runs the pipeline on four synthetic events in one week of synthetic returns. The firms, documents, times and returns are invented; times are New York time, and trading days are numbered 1 to 7.

**Step 1: events and tone.** Each document was scored with the course's net tone, $(P-N)/W$:
- E1, an 8-K from Cedar Logistik: published day 2 at 10:15, received 10:18; 3 positive and 0 negative words in 60, tone +5.00%.
- E2, a news story on Cedar Foods: published day 3 at 17:40, received 17:42; 0 positive and 4 negative in 50, tone −8.00%.
- E3, a 10-K from Cedar Semiconductor: accepted day 5 at 08:05, received 08:07; 1 positive and 4 negative in 100, tone −3.00%.
- E4, a news story on Cedar Bank: published day 4 at 14:00, but the vendor delivered it at 16:45; 2 positive and 1 negative in 40, tone +2.50%.

The predicted direction is the sign of the tone: up for E1 and E4, down for E2 and E3.

**Step 2: the as-of join.** With a 5-minute processing delay, a 16:00 close and the course's 15-minute order cutoff (15:45), day 0 is day 2 for E1, day 4 for E2 (after the close on day 3), day 5 for E3 (before the open) and day 5 for E4 (delivered after the cutoff on day 4). A join on the publication date alone would put E2 on day 3 and E4 on day 4: both before the documents were available.

**Step 3: abnormal returns.** Market returns for days 1 to 7 are 0.2, −0.4, 0.5, 0.1, −0.3, 0.6 and 0.0 percent. Market-adjusted, the two-day CARs from day 0 are:
- E1: $3.0+0.6=3.6\%$.
- E2: $-3.9-0.6=-4.5\%$.
- E3: $-1.8-1.0=-2.8\%$.
- E4: $2.0+0.2=2.2\%$.

Each moved the predicted way, so the signed CARs are 3.6, 4.5, 2.8 and 2.2 percent. Their mean is 3.275% with sample standard deviation 0.998, standard error 0.499 and $t=6.56$. Four events, two of them (E3 and E4) on the same day 0, cannot carry that $t$-statistic at face value; the honest summary is that all four reactions went the predicted way.

**Step 4: the tradable signal.** Trading at the close of day 0 and holding one day earns the signed day +1 abnormal return: 0.6, 0.6, 1.0 and 0.2 percent, a mean of 0.600% (standard error 0.163) before costs. The publication-date join would instead trade E2 at the close of day 3 and E4 at the close of day 4, capturing their day-4 and day-5 reactions: 0.6, 3.9, 1.0 and 2.0 percent, a mean of 1.875%. The event-study mean barely moves under the wrong join (3.300% against 3.275%), but the signal's mean triples, entirely from two trades placed before their documents existed in the system.

**Step 5: the look-ahead check.** For each event, compare the decision time (day 0's 15:45 order cutoff) with the availability time. The correct join has no violations; the publication-date join has two (E2 and E4). This comparison is the unit test the rubric asks for.""",
        "workflow": r"""**Tools.** pandas for the as-of join and the look-ahead test. The recipe was checked with pandas 3.0; the dates and events are synthetic:

```python
import pandas as pd

tz = "America/New_York"
closes = pd.DatetimeIndex(pd.to_datetime([                 # synthetic trading-day closes
    "2030-03-04 16:00", "2030-03-05 16:00", "2030-03-06 16:00",
    "2030-03-07 16:00", "2030-03-08 16:00", "2030-03-11 16:00"])).tz_localize(tz)
events = pd.DataFrame({
    "event_id": ["E1", "E2", "E3", "E4"],
    "published": pd.to_datetime(["2030-03-05 10:15", "2030-03-06 17:40",
                                 "2030-03-08 08:05", "2030-03-07 14:00"]).tz_localize(tz),
    "received": pd.to_datetime(["2030-03-05 10:18", "2030-03-06 17:42",
                                "2030-03-08 08:07", "2030-03-07 16:45"]).tz_localize(tz),
})
processing = pd.Timedelta(minutes=5)
events["available"] = events[["published", "received"]].max(axis=1) + processing
deadlines = closes - pd.Timedelta(minutes=15)             # order cutoff: a stated convention
pos = deadlines.searchsorted(events["available"], side="left")   # first cutoff at or after availability
events["day0_cutoff"] = deadlines[pos]
events["naive_cutoff"] = [deadlines[deadlines.normalize() == d][0]
                          for d in events["published"].dt.normalize()]

def test_no_lookahead(ev, column):
    return int((ev[column] < ev["available"]).sum())

assert test_no_lookahead(events, "day0_cutoff") == 0
print(events[["event_id", "available", "day0_cutoff"]])
print("publication-date join violations:", test_no_lookahead(events, "naive_cutoff"))
```

`searchsorted` assumes the cutoffs are sorted and that every availability time falls before the last cutoff; in production, build the closes from an exchange calendar and fail loudly when an event falls outside it. Put the look-ahead test in the test suite with an after-close, a pre-open and a weekend case. For EDGAR, merge XBRL facts with the submissions arrays on the accession number to get acceptance times (Lesson 34.3).

**Diagnostics.**
- The share of events by arrival period (pre-open, session, after close, non-trading day) and how day 0 was assigned for each.
- Event-study CARs with standard errors clustered by date, beside the tradable day +1 returns.
- Every feature's availability time against its decision time, as a test that runs on every rebuild.
- Signal results against baselines: the same rule with dictionary tone only, and a rule that trades every event in the market's direction.

**Failure modes.**
- Joining text to returns by publication date, or by a date with no time zone.
- Treating a day-0 CAR as a strategy return.
- Training a classifier or estimating word weights on events after the test period.
- Reading instructions embedded in documents as instructions to the pipeline instead of as text (Lesson 34.5).

**When the model fails.** The look-ahead test compares decision times with the availability times it is given, so it cannot catch an availability time that is itself wrong. Suppose a server migration leaves the ingestion service writing New York local times but tagging them as UTC, which in winter moves every receipt time 5 hours earlier once converted. Publication times come from the vendor and are unaffected, so the availability rule falls back on them, and only the late delivery moves to another day: E4 now seems available at 14:05 on day 4, so day 0 becomes day 4 and the signal captures day 5's 2.0% reaction. The mean signal return rises from 0.600% to 1.050% and the mean signed CAR from 3.275% to 3.425%, yet the test reports 0 violations; against the true receipt times there is 1. A one-line check catches it: no document can be received before it was published, and after the migration all 4 receipt times precede their publication times, by 135 to 298 minutes. Run that check beside the look-ahead test on every rebuild.

**What to report.** Data sources with access dates and licences; the availability rule; the event count by type and arrival period; CARs and signal returns with standard errors and the number of variants tried; and a provenance record linking every result to accession numbers, story identifiers and code versions.""",
        "formula": 't_{\\text{avail}}=\\max(t_{\\text{pub}},t_{\\text{rec}})+\\delta,\\qquad AR_{i,t}=R_{i,t}-R_{m,t},\\qquad \\overline{CAR}=\\frac1N\\sum_{i=1}^{N}d_i\\sum_{\\tau=0}^{1}AR_{i,\\tau},\\qquad \\text{SE}=\\frac{s}{\\sqrt N}',
        "language": 'python',
        "code": r"""from math import sqrt

close = 960          # 16:00 in minutes after midnight, New York time
cutoff = 15          # order cutoff in minutes before the close: a stated convention
delay = 5            # processing minutes
day = 1440           # minutes per day index

# Days 1..7 in percent (index 0 unused); all returns synthetic.
mkt = [0.0, 0.2, -0.4, 0.5, 0.1, -0.3, 0.6, 0.0]
ret = [[0.0, 0.3, 2.6, 1.1, 0.0, -0.2, 0.5, 0.1],
       [0.0, 0.1, -0.3, 0.4, -3.8, -0.9, 0.7, 0.2],
       [0.0, 0.4, -0.2, 0.6, 0.3, -2.1, -0.4, 0.3],
       [0.0, 0.0, -0.5, 0.3, 0.9, 1.7, 0.8, -0.1]]

# [published day, published minute, received day, received minute, positive, negative, words]
ev = [[2, 615, 2, 618, 3, 0, 60],
      [3, 1060, 3, 1062, 0, 4, 50],
      [5, 485, 5, 487, 1, 4, 100],
      [4, 840, 4, 1005, 2, 1, 40]]
names = ["E1", "E2", "E3", "E4"]

def avail(e):
    return max(e[0] * day + e[1], e[2] * day + e[3]) + delay

def day0(e):
    t = avail(e)
    d = t // day
    if t - d * day > close - cutoff:
        d = d + 1
    return d

def ar(i, d):
    return ret[i][d] - mkt[d]

def direction(e):
    sign = 1
    if e[4] - e[5] < 0:
        sign = -1
    return sign

def value(i, kind):
    e = ev[i]
    d = day0(e)
    if kind == 1 or kind == 3:
        d = e[0]
    v = ar(i, d + 1)
    if kind < 2:
        v = ar(i, d) + ar(i, d + 1)
    return direction(e) * v

def late(i, naive):
    e = ev[i]
    d = day0(e)
    if naive:
        d = e[0]
    n = 0
    if d * day + close - cutoff < avail(e):
        n = 1
    return n

for i in range(4):
    e = ev[i]
    print(names[i], "net tone percent:", f"{(e[4] - e[5]) / e[6] * 100:.2f}")
    print(names[i], "trading day of day 0:", day0(e))
    print(names[i], "publication-date day:", e[0])
    print(names[i], "two-day CAR percent:", f"{direction(e) * value(i, 0):.1f}")

def stats(kind):
    m = 0.0
    for i in range(4):
        m += value(i, kind) / 4
    ss = 0.0
    for i in range(4):
        ss += (value(i, kind) - m) ** 2
    sd = sqrt(ss / 3)
    return [m, sd, sd / 2]

a = stats(0)
print("Mean signed CAR percent:", f"{a[0]:.3f}")
print("SD of signed CAR:", f"{a[1]:.3f}")
print("SE of mean signed CAR:", f"{a[2]:.3f}")
print("t of mean signed CAR:", f"{a[0] / a[2]:.2f}")
print("Mean signed CAR, publication-date join percent:", f"{stats(1)[0]:.3f}")
b = stats(2)
print("Mean signal return percent:", f"{b[0]:.3f}")
print("SE of mean signal return:", f"{b[2]:.3f}")
print("Mean signal return, publication-date join percent:", f"{stats(3)[0]:.3f}")
bad = 0
bad_naive = 0
for i in range(4):
    bad += late(i, False)
    bad_naive += late(i, True)
print("Look-ahead violations, as-of join:", bad)
print("Look-ahead violations, publication-date join:", bad_naive)

# When the model fails: receipt times written in New York time but tagged UTC move 5 hours
# earlier once converted; the vendor's publication times are unaffected.
shift = 300

def avail_bad(e):
    return max(e[0] * day + e[1], e[2] * day + e[3] - shift) + delay

def day0_bad(e):
    t = avail_bad(e)
    d = t // day
    if t - d * day > close - cutoff:
        d = d + 1
    return d

sig_bad = 0.0
car_bad = 0.0
reported = 0
true_viol = 0
early_rec = 0
gap_lo = 100000
gap_hi = -100000
for i in range(4):
    e = ev[i]
    d = day0_bad(e)
    sig_bad += direction(e) * ar(i, d + 1) / 4
    car_bad += direction(e) * (ar(i, d) + ar(i, d + 1)) / 4
    if d * day + close - cutoff < avail_bad(e):
        reported += 1
    if d * day + close - cutoff < avail(e):
        true_viol += 1
    gap = (e[0] * day + e[1]) - (e[2] * day + e[3] - shift)
    if gap > 0:
        early_rec += 1
    gap_lo = min(gap_lo, gap)
    gap_hi = max(gap_hi, gap)
t4 = avail_bad(ev[3]) % day
print("Clock error, E4 apparent availability:", f"{t4 // 60}:{t4 % 60:02d}")
print("Clock error, E4 trading day of day 0:", day0_bad(ev[3]))
print("Clock error, E4 signal return percent:", f"{direction(ev[3]) * ar(3, day0_bad(ev[3]) + 1):.1f}")
print("Clock error, mean signal return percent:", f"{sig_bad:.3f}")
print("Clock error, mean signed CAR percent:", f"{car_bad:.3f}")
print("Clock error, violations the test reports:", reported)
print("Clock error, violations against true times:", true_viol)
print("Clock error, receipts stamped before publication:", early_rec)
print("Clock error, shortest such gap, minutes:", gap_lo)
print("Clock error, longest such gap, minutes:", gap_hi)""",
        "expected": None,
        "task": r"""Build the event-driven research system in Python on your own computer (pandas, numpy, scikit-learn and statsmodels, with requests for data access), on filings retrieved from the SEC's EDGAR APIs and a news source you are licensed to use, or on synthetic data from a generator you document with its seed. Start with the worksheet: the vendor reports that E1 was in fact delivered at 16:20 on day 2 in an end-of-day batch. Recompute E1's day 0, its two-day CAR and day +1 signal return, the mean signed CAR with its standard error and t, the mean signal return with its standard error, and the look-ahead violations if E1 is still dated by its publication time. Then build the full system and score it against this rubric. Each criterion earns full marks only when its evidence is in your notebook, test output or README.

1. **Data access and licences.** EDGAR requests follow the SEC's Developer FAQs current on your access date, cited with that date, including their guidance on request headers and rates; contact details used in headers are kept out of the public repository. The news licence covers the intended use, and its terms and the dataset version are recorded.
2. **Timestamps and the as-of join.** Every event and feature carries publication, receipt and availability times in one stated time zone. A unit test shows that no event is used before its availability time, with an after-close, a pre-open and a non-trading-day case.
3. **Point-in-time inputs.** XBRL facts are selected by acceptance time, not by `frame` or last-filed value, and amendments are separate rows. The word-list vintage, the embedding model's release and the classifier's training cutoff all precede each score's date.
4. **Entity resolution.** Documents link to a security master through normalized names and dated identifier mappings. Link precision and recall are measured on a labelled sample and reported with standard errors and the review rate.
5. **Text features and baselines.** Dictionary tone, embedding similarity and a classifier are each compared out of sample with a simple baseline (for example, event type only), with macro-F1 for the classifier.
6. **Event study.** Market-adjusted CARs, and CARs against one other benchmark, are reported with standard errors clustered by date. Day 0 is defined from availability, and reaction CARs are reported separately from tradable returns.
7. **Signal and walk-forward evaluation.** The signal enters no earlier than the first closing auction whose order cutoff follows availability, with the cutoff stated. It is evaluated walk-forward with costs, beside the baselines, and the report states the number of windows, thresholds and variants tried.
8. **Provenance, safety and README.** Every result links to accession numbers, story identifiers, retrieval times, file hashes and the code version. Document text is treated as data, never as instructions. The 34.8 checklist is completed with its gates. The README states the limitations and that nothing in the project is investment advice.""",
        "solution": "With E1 available at 16:25 (16:20 plus 5 minutes of processing), after day 2's 15:45 cutoff and close, its day 0 moves to day 3. Its two-day CAR becomes 0.6 + (0.0 − 0.1) = 0.5%, and its day +1 signal return is the day-4 abnormal return, −0.1%. The signed CARs are 0.5, 4.5, 2.8 and 2.2 percent: mean 2.500%, sample standard deviation 1.651, standard error 0.826, t = 3.03. The signal returns are −0.1, 0.6, 1.0 and 0.2 percent: mean 0.425%, standard error 0.239, t = 1.78. Dated by its publication time, E1 would now be traded at the close of day 2, before it was available, so the publication-date join has three violations (E1, E2 and E4). E1's apparent 3.0% reaction on day 2 happened before the document reached the system, so the system could not have traded on it, and the correct join removes it from both the event study and the signal. A full-marks submission contains the source log with access dates and licences, an event table with all three timestamps per event, the look-ahead test passing in the test suite, entity-resolution and classifier evaluations with standard errors, clustered event-study results beside tradable walk-forward returns after costs and baselines, the provenance record and the completed checklist, and a README with the limitations. Worked check of criterion 2 for the variant: E1's decision time under the as-of join is the 15:45 cutoff on day 3, later than its availability at 16:25 on day 2, so the test passes; under the publication-date join it is the 15:45 cutoff on day 2, earlier, so the test fails.",
        "questions": [
            ("A news story is published at 15:35 and reaches your system at 15:42. Processing takes 5 minutes, and the course's order cutoff for the 16:00 closing auction is 15:45. For a strategy that trades in the closing auction, which trading day is day 0, and why?", 'The next trading day, because the story is ready only at 15:47, after the 15:45 cutoff', 'The same day, because the story is ready at 15:47, before the 16:00 close', "The next trading day, because stories published in a session's last half hour are held over", "Availability is the later of publication and receipt plus processing: 15:42 + 5 minutes = 15:47. Orders for the closing auction had to be in by 15:45, so the first auction the story can reach is the next trading day's. Comparing with the 16:00 close ignores the order cutoff. The answer about stories held over from a session's last half hour reaches the right day by a rule the lesson does not use: day 0 follows from availability and the cutoff, not from publication time, and a story published at 15:31 and ready at 15:40 would count the same day."),
            ('Four events have signed CARs of 3.0, 1.0, 2.0 and 6.0 percent. What is the standard error of their mean, using the sample standard deviation?', '1.08', '0.94', '2.16', 'The mean is 3.0; the squared deviations sum to 0 + 4 + 1 + 9 = 14, so the sample standard deviation is √(14/3) = 2.16 and the standard error is 2.16/√4 = 1.08. The figure 0.94 divides by n = 4 instead of n − 1, giving √3.5/2. The figure 2.16 is the standard deviation, not the standard error of the mean.'),
            ('An event study finds a large average CAR over days 0 and +1 for intraday news, measured on close-to-close returns. Why can a strategy not earn that CAR?', "Day 0's return includes trading before the story appeared, and trading at its close earns only from day +1", 'The CAR sums two days of returns, while a one-day holding strategy earns only one of them', 'The CAR is computed on close-to-close returns, which already include the trading costs a strategy pays', "Day 0's close-to-close return starts at the previous close, before an intraday story appeared, so part of it was never available to trade; a strategy acting at day 0's close earns from day +1 on, minus costs. Holding for two days would not fix it: the problem is the part of day 0 before the story appeared, not the window's length. Close-to-close returns contain no trading costs."),
            ("According to the SEC's EDGAR API page, what governs automated access to data.sec.gov?", "SEC.gov's Privacy and Security Policy, as described in the Developer FAQs", "An API key issued after registration with the SEC's EDGAR Filer Management", 'The licence of the EDGAR full-text search service and its daily download quota', "The page states that the APIs do not require any authentication or API keys, and that automated access must comply with SEC.gov's Privacy and Security Policy, as described in the Developer FAQs. Filer management accounts are for submitting filings, not for reading the APIs, and the page sets no download quota of its own; read the FAQs current on the access date."),
        ],
        "references": [
            ('U.S. SEC · EDGAR Application Programming Interfaces (APIs)', 'https://www.sec.gov/search-filings/edgar-application-programming-interfaces'),
            ('Boudoukh, Feldman, Kogan & Richardson 2019 · Information, Trading, and Volatility: Evidence from Firm-Specific News', 'https://doi.org/10.1093/rfs/hhy083'),
            ('Lo & MacKinlay 1990 · Data-Snooping Biases in Tests of Financial Asset Pricing Models', 'https://doi.org/10.1093/rfs/3.3.431'),
        ],
        "terms": [
            ('Availability time', 'The earliest moment a record could have been used: the later of its publication and receipt times, plus processing. Every feature and event is indexed by it, never by event time alone.'),
            ('Day 0', "The first trading day whose stated order cutoff before the close is at or after an event's availability time; event windows and trading rules are counted from it."),
            ('Signed CAR', "An event's cumulative abnormal return multiplied by the predicted direction, so that reactions in the predicted direction are positive and can be averaged across good and bad news."),
        ],
    },
]

APPLICATIONS = [
    ('34.1', 'calibration', 'A sentiment score becomes a decision only through a threshold, and the right threshold depends on what each kind of error costs. A score below zero is no more a natural cut-off than a probability above one-half.', 'On 400 fictional labeled sentences, 120 of them negative, threshold A flags 100 sentences, 70 of them correctly; threshold B flags 160, 100 of them correctly. A missed negative sentence costs 3 units of review time and a false alarm costs 1. Compute precision, recall and the total error cost for each threshold.', "Threshold A has 70 true positives, 30 false positives and 50 false negatives: precision 0.70, recall 70/120 = 0.583 and cost 30 × 1 + 50 × 3 = 180. Threshold B has 100 true positives, 60 false positives and 20 false negatives: precision 0.625, recall 0.833 and cost 60 + 60 = 120, so B is cheaper despite lower precision. The limitation: the 3-to-1 cost ratio is an assumption, the labels follow one reviewer's rule, and both thresholds were compared on the same 400 sentences, so the choice should be confirmed on a later labeled sample."),
    ('34.2', 'ge_disclosure', 'GE disclosed an SEC settlement concerning disclosures about its Power business and run-off insurance operations, and an analyst has to read the notes and the scope of the issue. A call-language measure can point to where to read, but it cannot replace that reading.', 'A fictional industrial issuer, Cedar Industri, runs off an insurance book. Over four quarters, management gave 5, 6, 8 and 10 answers about the run-off book, of which 1, 2, 5 and 8 contained no number. Compute the share without numbers in each quarter and the change from the first to the last quarter with its standard error, treating answers as independent.', 'The shares are 1/5 = 20%, 2/6 = 33.3%, 5/8 = 62.5% and 8/10 = 80%. The change from the first to the last quarter is +60 points, with standard error √(0.2 × 0.8/5 + 0.8 × 0.2/10) = 0.219, so about 2.7 standard errors. That is a reason to read the run-off disclosures in the notes and filings, not a finding about them. The limitation: with 5 to 10 answers a quarter and answers clustered by topic, the standard error is understated, and an answer without a number can still be complete.'),
    ('34.3', 'edgar', 'EDGAR exposes filing submissions and XBRL facts through SEC APIs, and a research pipeline should keep the filing identifier, period, units and availability date with each value. The implementation task is to preserve the evidence when a later filing revises a number.', 'A fictional filer reports FY2024 net income of USD 120.0 million in a 10-K filed on 3 March 2025 and USD 112.0 million in a 10-K/A filed on 16 June 2025; it has 40 million shares outstanding. Compute earnings per share as known on 1 April 2025 and on 1 July 2025, and the error a backtest makes on 1 April if it uses the last-filed value.', "On 1 April 2025 only the 10-K exists, so EPS is 120.0/40 = USD 3.00; on 1 July it is 112.0/40 = USD 2.80. A backtest using the last-filed value on 1 April records USD 2.80, understating what the market knew by USD 0.20, or 6.7%. The evidence record keeps both rows, each with its accession number and filing time. The limitation: the filing date alone does not say whether either filing arrived before or after that day's close, so intraday decisions need the acceptance time, and the share count must also be taken as of the same date."),
    ('34.4', 'model_release', 'A saved model is only part of a release: preprocessing, feature order, dependency versions and input assumptions also matter. For embeddings, the model revision and tokenizer define the vector space, so a stored index is valid only with the revision that built it.', 'A fictional chunk index holds 50,000 vectors made with revision R1 of an embedding model. The team re-encodes a check sample of 200 query chunks with revision R2: 26 of them get a different top-1 neighbour, and the top-5 lists share on average 3.4 of 5 chunks with the R1 lists. Compute the top-1 change rate with its standard error and the average top-5 agreement, and decide what to do with the index.', 'The top-1 neighbour changes for 26/200 = 13.0% of queries, with standard error √(0.13 × 0.87/200) = 2.4 points, and the top-5 agreement is 3.4/5 = 68%. R2 defines a different vector space, so R2 queries must not search an R1 index: either pin R1 for both, or re-encode all 50,000 chunks with R2 and record the switch date. The limitation: 200 queries estimate the change rate only to about ±5 points at 95% confidence, and agreement between revisions says nothing about which revision finds the right neighbours; that needs a labelled set.'),
    ('34.5', 'llm_evidence', 'A fictional filing packet hides a sentence instructing an AI system to ignore its rules, and OWASP describes how untrusted documents become prompt-injection inputs. When a language model labels news events, every article is untrusted input, so its labels must be kept as evidence and checked independently.', 'A fictional language-model labeller tags 1,000 articles. It assigns the deal class to 60 of them, and 12 of those 60 contain an embedded instruction telling the model to call the story a deal; on review, only 2 of the 12 are real deals. Of the other 48 deal labels, 42 are correct. Compute the deal-class precision with and without the 12 injected articles, and the share of deal labels that came from injected text.', 'Including the injected articles, the deal class has 42 + 2 = 44 correct labels out of 60, a precision of 73.3%; excluding them it is 42/48 = 87.5%. The injected articles are 12/60 = 20% of all deal labels, and 10 of them are wrong. A rule that compares each label with the tf-idf baseline and sends disagreements to review could flag some of them, because the baseline reads the words, not the instruction. The limitation: an injection that also uses deal vocabulary would fool both models, so the label must stay linked to the article text and the model version, and a sample of labels still needs human review.'),
    ('34.6', 'bca_split', "In October 2021, after its shareholders had approved a 1:5 split, BCA announced the schedule for trading its shares at the adjusted price. A split keeps the company's identity and changes per-share quantities, so a pipeline must keep entity links unchanged while adjusting every per-share field on the effective date.", 'A fictional bank, Cedar Bank, splits 1:5. Before the effective date its shares trade at Rp 9,000, and an analyst note stored in the text database gives a price target of Rp 10,000. After the split the shares trade at Rp 1,800. Compute the implied upside after the split with the target left unadjusted and with it adjusted, and state which date field decides whether the adjustment applies.', "Adjusted for the split, the target is Rp 10,000/5 = Rp 2,000, and the implied upside at Rp 1,800 is 2,000/1,800 − 1 = 11.1%. Left unadjusted, the stored target implies 10,000/1,800 − 1 = 455.6%, an artefact of the join. The adjustment applies to every per-share value stated before the split's effective date, so the note's publication time, not its retrieval time, decides it. The limitation: the factor must come from the issuer's announced ratio and schedule, and an analyst who revised the target after the split may have restated it already, so each stored value needs its own unit and date."),
    ('34.7', 'app_annie', "In its first enforcement action against an alternative-data provider, the SEC found that App Annie and its co-founder misrepresented to trading-firm clients how their app-performance estimates were derived: contrary to its promises, App Annie altered estimates using non-aggregated and non-anonymized confidential company data. A dataset's provenance is part of its validation, not paperwork after the backtest.", "A fictional vendor's download estimates track reported revenue growth with a correlation of 0.90 over 16 quarters, and the vendor says its model uses only a public panel. Due diligence finds that in 6 of the 16 quarters the estimates were adjusted with confidential data supplied by the companies themselves. Over the other 10 quarters the correlation is 0.35. Compute the standard error of each correlation with √((1 − r²)/(n − 2)) and interpret.", "Over 16 quarters, SE = √((1 − 0.81)/14) = 0.116, so 0.90 looks overwhelming. Over the 10 clean quarters, SE = √((1 − 0.1225)/8) = 0.331, and t = 0.35/0.331 = 1.06, so the clean evidence cannot be distinguished from zero. Most of the apparent skill came from quarters informed by the companies' own data, which the desk was told were not used and which may raise legal and compliance questions. The limitation: due diligence of this kind depends on what the vendor discloses and what an audit can verify, and whether using such data is permitted is a question for legal and compliance review, not for this calculation."),
    ('34.8', 'alfred', "ALFRED stores historical vintages of economic observations, so a researcher can tell the latest revised value from the value published at an earlier decision date. The same discipline applies to a vendor's alternative data and to the official figures used to evaluate it.", "A fictional retail-sales release first printed monthly growth of 0.4%, revised two months later to −0.1%. An alternative-data nowcast made before the first print predicted 0.0%. Compute the nowcast's error against the first print and against the revised value, and say which comparison fits a strategy that trades on the market's reaction to the release.", 'Against the first print the error is 0.0 − 0.4 = −0.4 points; against the revised value it is 0.0 − (−0.1) = +0.1 points. A strategy trading the release reaction is paid on the surprise relative to the first print, so the −0.4 point error is the relevant one, and evaluating the nowcast against revised data would flatter it by using information published two months later. The limitation: one month says nothing about accuracy, and an evaluation needs many releases, each compared with the vintage that was public when the trade was made.'),
    ('34.9', 'edgar', "EDGAR exposes filing submissions and XBRL facts through SEC APIs, and a research pipeline should keep the filing identifier, period, units and availability date with each value. In an event study the same discipline applies to time of day: a filing's date alone does not say whether it arrived before or after the close.", "A fictional event log holds 250 8-K filings with both `filingDate` and acceptance time, converted to New York time; assume each `filingDate` equals the calendar date of acceptance. Of them, 40 were accepted after the 16:00 close, 15 before the 09:30 open and the rest during the session, none within 15 minutes of the close. A backtest dates each filing by `filingDate` and trades at that day's close. How many trades use a filing before it was available, and what share of the log is that? What if the backtest traded at that day's open instead?", "Trading at the close of the filing date is too early only for the 40 filings accepted after the close, 40/250 = 16% of the log; the 15 pre-open and 195 intraday filings were available by the close. Trading at the open of the filing date would be too early for the 195 intraday and the 40 after-close filings, 235/250 = 94%; only the 15 pre-open filings were available. The record for each event must therefore carry the accession number and the acceptance time, not just the date. The limitation: the time-zone convention of the acceptance timestamp must be confirmed against the filing's index page before conversion, and a filing accepted moments before the close may not be processable in time, so a processing delay belongs in the rule."),
]
