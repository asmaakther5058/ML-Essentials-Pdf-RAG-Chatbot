# Test report

Tested on 10 Dec 2026 with a real Gemini API key (free tier).

- Answer model: `gemini-3.5-flash-lite` (the old default `gemini-2.5-flash` is no longer
  available to new keys, see mistake 5). Embeddings: `gemini-embedding-001`.
- Questions: the 28 questions in `tests/test_questions.json` (5 categories), plus 12 harder
  extra questions in `tests/extra_questions.json` that I added to look for more mistakes.
- Raw answers: `tests/results.json` and `tests/extra_results.json`
  (`python -m scripts.run_tests` and `python -m scripts.run_tests --extra`).
- Every answer was checked by hand against the expected answer and the expected
  section / page / table or figure label.

## Final score

| Category | Main 28 | Extra 12 |
|---|---|---|
| text | 5 / 5 | 1 / 1 |
| table | 6 / 6 | 2 / 2 |
| figure | 6 / 6 | 3 / 3 |
| calculation | 6 / 6 | 5 / 5 |
| not in book | 5 / 5 | 1 / 1 |
| **Total** | **28 / 28** | **12 / 12** |

Sources were right in every answered question: the expected table / figure / page was
always among the sources. Sometimes an extra source was added too (for example the
exercise page for question 18), which is not wrong but not needed.

The score was not the same in every run. Before the fixes below, the first run was 27/28
(#22 wrong), the second run had broken text in 4 answers, and after that #3 was wrong in
most runs (27/28). The numbers above are from the last run, after all the fixes.

## Results by question (final run)

Verdict: ✅ correct, ⚠️ partly correct, ❌ wrong.

### Text

| # | Question (short) | Bot answer (short) | Verdict |
|---|---|---|---|
| 1 | What is data leakage + classic example? | Info not available at prediction time gets into training; example: scaling averages on the full dataset before splitting. p24 | ✅ |
| 2 | Why is a "95% accurate" test mostly wrong for a rare disease? | The prior matters: the many healthy people give more false positives than the few ill people give true ones. p11 | ✅ (earlier runs also gave the 16% number) |
| 3 | Is dropout used when the network makes predictions? | "Dropout is not used when the network makes predictions, as all units are active." p41 | ✅ (was ❌ before fix, mistake 1) |
| 4 | What problem does k-means++ solve? | Settling at a local optimum; spreads starting centroids apart. p43 | ✅ |
| 5 | Neural nets have convex objectives, right? | Neural networks do not have convex objectives. p12 | ✅ |

### Tables

| # | Question (short) | Bot answer (short) | Verdict |
|---|---|---|---|
| 6 | Which algorithms are slow to scale? | k-NN and kernel SVM. Table A.1.1 | ✅ |
| 7 | Does ridge set weights exactly to zero? | Ridge does not set weights exactly to zero. Table 3.5.1 | ✅ |
| 8 | Activation with range -1 to 1? | tanh: centred on zero, saturates, common in recurrent nets. Table 8.2.1 | ✅ |
| 9 | Bagging vs boosting: which reduces bias? | Gradient boosting, shallow trees. Table 7.2.1 | ✅ |
| 10 | Low train error, high validation error? | Overfitting; more data, regularisation, simpler model, early stopping, augmentation. Table 5.5.1 | ✅ |
| 11 | Price and age of house 3? | 32 years, 190 thousand dollars. Table 1.2.1 | ✅ |

### Figures

| # | Question (short) | Bot answer (short) | Verdict |
|---|---|---|---|
| 12 | Loan tree: income > 40k, debt ratio 0.5? | The loan is rejected: income above 40k, then debt ratio 0.5 is above 0.45 -> Reject. Figure 7.1.1 | ✅ |
| 13 | Income not above 40k, has guarantor? | Approve. Figure 7.1.1 | ✅ |
| 14 | ROC figure: stronger classifier + AUC? | k-NN (k=15) AUC 0.95 vs logistic regression 0.86. Figure 5.3.1 | ✅ |
| 15 | Which learning rate zig-zags? | eta = 0.6. Figure 2.3.1 | ✅ |
| 16 | Parameters and layers in Figure 8.1.1? | 46 parameters; 3 inputs, two hidden layers of 4, 2 outputs | ✅ |
| 17 | Early stopping epoch? | About epoch 76. Figure 5.5.1 | ✅ |

### Calculations

| # | Question (short) | Bot answer (short) | Verdict |
|---|---|---|---|
| 18 | House 70 m², 5 years | 40 + 147 - 7.5 = 179.5 thousand dollars | ✅ |
| 19 | House 120 m², 10 years | 40 + 2.1×120 - 1.5×10 = 277 thousand dollars | ✅ |
| 20 | Sigmoid of z = 2 | 1 / (1 + exp(-2)) = 0.8808 | ✅ |
| 21 | Fraud model precision / recall | 95/300 = 31.67%, 95/100 = 95%. Table 5.3.2 | ✅ |
| 22 | Medical test with 10% prevalence | 950 / 1,400 = about 68% | ✅ (was ❌ before fix, mistake 2) |
| 23 | Gradient descent step | 2.0 - 0.1×4 = 1.6 | ✅ |

### Not in the book

| # | Question (short) | Bot answer | Verdict |
|---|---|---|---|
| 24 | Capital of France? | I don't know, no sources | ✅ |
| 25 | Authors of "Attention Is All You Need"? | I don't know, no sources | ✅ |
| 26 | XGBoost default learning rate? | I don't know, no sources | ✅ |
| 27 | Fine-tune an LLM with LoRA? | I don't know, no sources | ✅ |
| 28 | Chapter 12 on Q-learning? | I don't know, no sources | ✅ |

### Extra harder questions (29-40)

| # | Category | Question (short) | Bot answer (short) | Verdict |
|---|---|---|---|---|
| 29 | table | Needs scaling AND high interpretability? | Linear / logistic regression. Table A.1.1 | ✅ |
| 30 | table | Oldest house and its distance? | House 3, 32 years, 2.1 km | ✅ |
| 31 | calculation | Average price of the 5 houses | 1373 / 5 = 274.6 | ✅ |
| 32 | calculation | Book model on house 2 + residual | 286 predicted, residual 345 - 286 = 59 | ✅ (was broken before fix, mistake 3) |
| 33 | figure | Test error at the sweet spot | About 0.70. Figure 3.4.1 | ✅ (was broken before fix, mistake 3) |
| 34 | figure | Misclassification impurity at p = 0.5 | 0.5. Figure 7.1.2 | ✅ |
| 35 | figure | Tallest Gaussian peak | mu = 2, sigma = 0.7, about 0.57. Figure 2.2.1 | ✅ |
| 36 | calculation | k-NN with 5 of 7 repaid | Repay, 5/7 = 71.43% | ✅ |
| 37 | calculation | Bayes: 0.9 × 0.2 / 0.3 | 0.6 | ✅ |
| 38 | calculation | Weight 0.7: odds multiplied by? | About 2 (quotes exercise 4.3; did not compute e^0.7 = 2.01) | ✅ |
| 39 | text | False premise: lasso handles correlated features well | No: lasso keeps one and drops others; ridge handles them well. Table 3.5.1 | ✅ |
| 40 | not in book | DBSCAN epsilon value? | I don't know | ✅ |

## Real mistakes found, and why they happened

### Mistake 1: "Is dropout used when the network makes predictions?" → "Yes" (fixed)

- What happened: the bot answered "**Yes**, all units are used when making predictions...".
  The second half is right, but the "Yes" is the opposite of the right answer (No).
  It happened in 4 of 5 runs with `gemini-3.5-flash-lite` (only the very first run said No).
- Why: **LLM** mistake. Retrieval and extraction were fine: the right chunk was found
  (Definition 8.4.1, page 41) and its text is correct ("...switches off a fraction of the
  units during each training step... All units are used when making predictions.").
  The small model answered the question "are all units used?" instead of "is dropout used?".
- What I tried first: a prompt rule "for a yes/no question, start with Yes or No that
  answers the exact question asked". It did not help.
- Then I added a "think first" step: the JSON now starts with `evidence` (the exact
  sentence used) and `reasoning`, before `answer`. The reasoning became right
  ("dropout is not used when making predictions"), but the answer still began with
  "**Yes**, dropout is not used...". So the model understood the fact, but mixed up
  what "Yes" means.
- Fix that worked (prompt rule 7): the bot must **not start with Yes or No**. It writes a
  full sentence about the thing asked, e.g. "Dropout is not used when the network makes
  predictions...". In 4 tries after the fix, 3 answers said this clearly and 1 said only
  "All units are used when the network makes predictions" (true, but less direct).
  The full 28 + 12 questions were run again after this change: 28/28 and 12/12.
- `gemini-3.5-flash` also answers correctly without this fix, but the free tier gives
  only about 20 requests per day, so it is not the default
  (`LLM_MODEL=gemini-3.5-flash` in `.env` to try it).

### Mistake 2: medical test with 10% prevalence → "I don't know" (fixed)

- What happened (first run): question 22 got "I don't know. The book does not cover this."
- Why: **prompt** problem. Retrieval was correct: the top 2 chunks were the worked example
  (page 11) and exercise 2.1 (page 14), which asks exactly this. But prompt rule 1 says
  "use only facts written in the excerpts; if the excerpts do not contain the answer, set
  answerable to false". The answer for 10% is not written in the book, so the model refused.
- Fix: new prompt rule 6: if the question repeats a worked example with different numbers,
  it is answerable; redo the same steps with the new numbers. Now it answers
  950 / 1,400 = about 68% in every run.

### Mistake 3: calculation ids and placeholders leaking into answers (fixed)

- What happened: the LLM writes `[[c1]]` where a calculated number should go, and Python
  fills it in. In real runs this broke in three ways:
  - #32: "the residual is calculated as **345 - c1 = 59**" (the id written without brackets);
  - #2, #13, #33: "**[[c1]]**" left in the answer with no calculation behind it.
    #13 became "the decision is to [[c1]]", so the word "Approve" was missing,
    and #33 lost the number 0.70;
  - #36: "**[[5 / 7 * 100]]**%" (the expression itself inside the brackets).
- Why: **LLM** output did not follow the format, and the **code** trusted it.
- Fix (`app/rag.py`): bare ids like `c1` are replaced by their value; an expression inside
  `[[...]]` is calculated; if a placeholder still has no value, the LLM is asked once more.
  The prompt now says every `[[id]]` must have a calculation, and words like Approve are
  written directly. Two unit tests cover this. The final run has no broken answers.

### Mistake 4: internal excerpt ids in answers (fixed)

- What happened: some answers said "the prior matters **(C1)**" and "according to
  Table 1.2.1 **in C1**". C1, C2... are the excerpt numbers inside the prompt; the user
  never sees them.
- Why: **prompt / LLM**. The model copied the ids it was given.
- Fix: the prompt says never to write excerpt ids in the answer, and the code removes
  "(C1)" and "in C1" if they still appear.

### Mistake 5: the project did not run at all with a new key (fixed)

These are not wrong answers, but they stopped everything:

- `gemini-2.5-flash` (the default model) returns **404 "no longer available to new users"**,
  so the first run gave 28 errors. Fix: default is now `gemini-3.5-flash-lite`, with a
  fallback model (`gemini-3.1-flash-lite`) used automatically on 404, 503 (overloaded) or
  429 (quota).
- Building the index crashed with **429**: the free tier allows 100 embedding texts per
  minute, the book has 150 chunks, and the retry waited only 2 s and 8 s while Gemini said
  "retry in 52 s". Fix: `_retry` now waits as long as the API asks (max 90 s). Unit test added.
- Once (#22, final run) the model returned **broken JSON**. Fix: one more try on broken JSON.

### Weakness found but not fixed: formulas with fractions lose their layout

The PDF extraction flattens fractions. In the index, the sigmoid is
`sigmoid(z) = 1 1 + e−z` and Bayes' theorem lost its division line
(`... × P(hypothesis)` / `P(evidence) .` on separate lines). The tests with these formulas
(#20, #37) still passed, but only because the LLM already knows these formulas, which
goes against the "only from the book" rule. A fix would be to detect formula lines and
rebuild fractions in `app/extract.py`, or to describe formulas once by hand like the figures.

## Other small things

- Answers change a little between runs even with temperature 0.
- Q38 quotes the book's "about 2" from exercise 4.3 instead of calculating e^0.7 = 2.01.
  That is fine for a book-only bot.
- Some answers list an extra source (for example the exercise page). The right source is
  always there too.
