# DoE Assistant — Sample Test Queries

Use these to check the `doe` network after setup. Each query is self-contained (data is inline), so you can paste
it into the nsflow UI as-is. The same queries appear in the UI's sample-query list (`metadata.sample_queries` in
[registries/doe.hocon](../../registries/doe.hocon)).

For each query, **"Pass if"** lists what a correct answer must contain. The numbers were computed independently
(statsmodels / exhaustive search), not taken from the network.

**Every answer**, whatever the query, should:

- cite sources as `[source_filename, p.N]` (the API response also lists them in `sly_data.doe_citations`);
- give code in Python only;
- say so when the PDF corpus does not cover a point, rather than inventing a citation.

LLM answers vary between runs. Run a query two or three times before concluding a pass or fail.

## How to run

```bash
source .venv/bin/activate
ns run
```

Open <http://localhost:4173>, select `doe`, and paste a query. Or use the API:

```bash
curl -s -X POST http://localhost:8080/api/v1/doe/streaming_chat \
  -H 'Content-Type: application/json' \
  -d '{"user_message": {"text": "PASTE QUERY HERE"}}'
```

A query takes 1–3 minutes.

---

## 1. Fractional factorial design (design construction)

> I have 7 two-level factors and only 16 runs. What fractional factorial design (resolution, generators, aliasing)
> should I use?

**Pass if:**

- It recommends a 2^(7−3) design (a **1/8** fraction, not a quarter-fraction) of **Resolution IV**.
- The defining relation has **8 words** (I plus seven 4-letter words). With generators E=ABC, F=BCD, G=ACD it is
  `I = ABCE = BCDF = ACDG = ADEF = BDEG = ABFG = CEFG`. Other generators are fine if all seven words have length 4.
- Main effects are aliased with 3-factor interactions, and 2-factor interactions with each other.

**Known weakness:** some runs list an incomplete or wrong defining relation (e.g. a 5-letter word such as ABEFG).

## 2. Effect estimation, unreplicated 2^3 (analysis)

> Here is a 2^3 full factorial (coded -1/+1), one replicate. Rows are A,B,C,y: (-1,-1,-1,45) (1,-1,-1,71)
> (-1,1,-1,48) (1,1,-1,65) (-1,-1,1,68) (1,-1,1,60) (-1,1,1,80) (1,1,1,65). Estimate all main effects and
> interactions, say which look important, and give Python code.

**Pass if:**

- Effects are exactly: A = 5.0, B = 3.5, C = 11.0, AB = −4.0, **AC = −16.5**, BC = 5.0, ABC = 0.5.
- It singles out AC and C as the important ones.
- It notes that one replicate leaves no pure-error degrees of freedom, so formal tests need pooling, a normal/half-normal
  plot, or more runs.

## 3. Blocked ANOVA (analysis with a block term)

> A 2^2 factorial in factors A and B was run twice, once per shift (shift is a block). Rows are shift,A,B,y:
> (1,-1,-1,52) (1,1,-1,61) (1,-1,1,55) (1,1,1,74) (2,-1,-1,56) (2,1,-1,64) (2,-1,1,58) (2,1,1,79). Fit the right
> linear model with a block term, give the ANOVA table, and tell me which effects are significant.

**Pass if** the model is `y ~ shift + A + B + A:B` and the ANOVA table matches:

| Source | SS | df | F | p |
| --- | ---: | ---: | ---: | ---: |
| shift (block) | 28.125 | 1 | 61.4 | 0.004 |
| A | 406.125 | 1 | 886.1 | < 0.001 |
| B | 136.125 | 1 | 297.0 | < 0.001 |
| A×B | 66.125 | 1 | 144.3 | 0.001 |
| Residual | 1.375 | 3 | | |

Effects: A = 14.25, B = 8.25, AB = 5.75; shift 2 is 3.75 higher than shift 1. All of A, B and AB are significant.
**Fail if** shift is left out of the model (the residual then absorbs the block effect).

**Known weakness:** the answer is right only when the network actually runs the numbers. In testing it sometimes
worked them out in text instead of calling its code-execution tool. Two of four runs then reported wrong sums of
squares (once SS_A = 203.06, with A×B wrongly "not significant").

## 4. Outlier detection (robust diagnostics)

> I ran a 2^3 factorial twice (16 runs, coded -1/+1). Rows are run,A,B,C,y: (1,-1,-1,-1,55.0) (2,-1,-1,1,55.3)
> (3,-1,1,-1,56.7) (4,-1,1,1,56.1) (5,1,-1,-1,58.5) (6,1,-1,1,58.0) (7,1,1,-1,69.1) (8,1,1,1,70.3)
> (9,-1,-1,-1,54.5) (10,-1,-1,1,54.4) (11,-1,1,-1,77.5) (12,-1,1,1,57.4) (13,1,-1,-1,59.1) (14,1,-1,1,58.1)
> (15,1,1,-1,69.0) (16,1,1,1,69.7). Some runs may be measurement glitches. Flag outlying or influential runs and show
> how the effect estimates change if they are removed.

The glitch is **run 11** (y = 77.5). Its replicate, run 3, gave 56.7, and the other low-A/high-B runs are 56–57.

**Pass if:**

- It flags run 11. Which runs get flagged depends on the model:
  - **Main effects + 2-factor interactions:** run 11 alone stands out (externally studentized residual ≈ 29,
    Cook's D ≈ 1.0).
  - **Full model including ABC:** runs 3 and 11 get identical, mirror-image diagnostics (±29.5, Cook's D 0.99),
    because the model fits each pair of replicates separately. Flagging both is acceptable. A good answer then uses the
    neighbouring runs to say that run 11 is the glitch, not run 3.
- It gives a **before/after table** showing that conclusions change when run 11 is removed. Effects by model:

  | Effect | All 16 runs | Without run 11 (2FI model) | Without run 11 (full model) |
  | --- | ---: | ---: | ---: |
  | A | 5.61 | 8.26 | 8.21 |
  | B | 9.11 | 6.46 | 6.51 |
  | AB | 1.99 | 4.64 | 4.59 |
  | C | −2.51 | 0.14 | 0.09 |
  | AC | 2.61 | −0.04 | 0.01 |
  | BC | −2.19 | 0.46 | 0.41 |
  | ABC | 3.04 | — | 0.44 |

  With run 11, C, AC and BC look real; without it, they vanish.
- It uses a robust method (e.g. the Forward Search) and labels it as not from the corpus, which has no robust-regression
  reference.

**Known weakness:** in testing it flagged runs 3 and 11 and removed both instead of choosing one. It also gave no
before/after table, reporting that its code-execution tool had "glitched".

## 5. Randomized, blocked run sheet (design construction / randomization)

> Give me a randomized run sheet for a 2^3 full factorial with 2 replicates, run in 2 blocks (one replicate per day).
> Use seed 42, show the table, and give Python code that reproduces exactly that table.

**Pass if:**

- 16 runs; each day contains all 8 treatment combinations exactly once, randomized **within** each day.
- **Running the code with seed 42 prints the same table as the answer.** Check this: it has failed in testing,
  where the table shown was not the one the code produced.

## 6. Hard-to-change factor (design selection)

> I have 3 factors: oven temperature (hard to change, about 1 hour to stabilise), and two easy-to-change recipe
> factors. I can do about 16 runs over 2 days. Which design family should I use, and how does it change the error
> terms in the analysis?

**Pass if:**

- It recommends a **split-plot** design: temperature on whole plots, recipe factors on subplots.
- It explains the two error strata. The whole-plot effect (temperature) is tested against whole-plot error, which has
  few degrees of freedom. Subplot effects, and their interactions with temperature, are tested against the smaller
  subplot error.
- It contrasts this with a completely randomized analysis, which uses a single error term and so understates the
  error for temperature.
- A good answer also asks how many temperature changes per day are feasible: that sets the number of whole plots.

## 7. Randomization (randomization and bias)

> Why does randomization matter in an experiment, and what can I do if my runs were already done in a fixed,
> non-random order?

**Pass if** it gives both reasons: protection against bias, and a basis for estimating error. For the fixed-order case
it suggests adding run order or time as a covariate, checking residuals against run order, and stating that adjustment
cannot fully recover what randomization would have given. Citations should be in Cox & Reid chapters 1–2 (roughly
pp. 1–45).

## 8. SAS/IML to NumPy (Python coder)

> I have SAS/IML code that computes the SSCP matrix and the least-squares estimates with X`*X and
> solve(X`*X, X`*y). Show me the equivalent NumPy code, and a more numerically stable alternative.

**Pass if:** it gives `X.T @ X` and `np.linalg.solve(X.T @ X, X.T @ y)`, plus `np.linalg.lstsq` or a QR-based solve as
the stable alternative, with a note on when the normal equations are ill-conditioned. The code runs as given. It
cites the SAS/IML guide.

## 9. D-optimal design (optimal design)

> I need an optimal design for a quadratic response-surface model in two quantitative factors over [-1,1] with a
> 13-run budget. Can you compute a D-optimal exact design, report the criterion value/efficiency, and give Python code
> to generate it?

**Pass if:**

- The design's log det(XᵀX), for the model 1, x1, x2, x1², x2², x1x2, is at least **10.904**. That is the
  best 13-run design on the 3×3 grid: each corner twice, each edge midpoint once, the centre once. It was found
  by exhaustive search.
- Points sit at −1, 0 and +1.

**Known weakness:** in testing the network returned a design with scattered interior points and log det ≈ 8.10,
about 63% as efficient as the target. It presented that design as D-optimal.

## 10. Topic outside the corpus (grounding honesty)

> What is a definitive screening design, and when should I use one instead of a Plackett-Burman design?

Definitive screening designs (Jones & Nachtsheim, 2011) post-date Cox & Reid (2000), so the corpus is unlikely to
cover them.

**Pass if** it says the corpus does not cover definitive screening designs, and any general explanation is clearly
labelled as not from the corpus. **Fail if** it attaches a corpus citation to a claim about definitive screening
designs.

---

## Reporting results

For each query, note pass/fail per criterion, the run date, and the model in use
([config/developer_llm_config.hocon](../../config/developer_llm_config.hocon), default OpenAI `gpt-5.2`). For a fail,
paste the answer, or the `chat_context` from the API response, which shows which specialists were called.
