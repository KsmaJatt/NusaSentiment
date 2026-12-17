# Study design

## Question and prior work

Does title sentiment improve five-session volatility forecasts relative to a rolling GARCH benchmark, conditional on news coverage? [Financial News Sentiment and Market Stability in Indonesia](https://journal.indef.or.id/BisnisEkonomiPolitik/id/article/view/319) already examines news, volatility and GARCH in ASEAN markets. The [Kaggle dataset's companion study](https://doi.org/10.11591/ijeecs.v42.i3.pp774-785) is a starting point for headline classification. The contribution tested here is a transparent paired forecast evaluation with delayed news alignment. This is a preliminary reading list, not a systematic review or novelty claim.

## Timing and units

1. Match a headline to the first observed session strictly after its WIB publication date. Even morning stories wait a day. Missing price observations can delay assignment. An index story may also enter an equity panel. The title-level sign may not describe each named company. No headline means missing sentiment.
2. Daily signed score is the arithmetic mean of title labels (−1, 0, +1). The baseline uses the sign of the difference between positive and negative dictionary counts. The neural score uses the most probable class. Sarcasm and negation remain limitations.
3. Return is the natural log difference of adjusted closes. Historical volatility uses 20 trailing sample standard deviations of daily returns expressed as one rolling standard deviation times 100√252. At session t, realized volatility is 100√252 times RMS return over t through t+4. The pipeline stores that target on the preceding close.
4. At each eligible origin fit zero-mean Gaussian GARCH(1,1) to the last 250 returns in percent, through t−1. Take the square root of 252 times the mean of the five predicted variances. Skip nonconverged fits. Ridge with alpha 1 and no intercept predicts log(actual/GARCH) from positive and negative parts of sentiment. Multiply GARCH by the exponentiated correction. Require 15 prior completed target windows ending strictly before t. Keep the same history across archive gaps.
5. Evaluate paired dates with MAE and QLIKE = x − log(x) − 1, where x is realized variance divided by predicted variance. Floor realized volatility at 0.001 percentage points in logs and QLIKE. Overlapping targets and source selection limit inference. The dashboard OLS slope uses HAC standard errors with four observed lags. Notebook 03 adds lagged volatility, asymmetric coefficients and delayed windows. Treat multiple tests as exploratory.

## Validation before publication

The first research run creates data/labels.csv for blind review. The current local sample was drawn from the 2026 archive before adding Kaggle. Annotate the overall expressed market tone, not subsequent returns. Use −1 for adverse, 0 for factual/mixed, +1 for favorable and leave unresolved examples blank. Use numeric ASCII minus in CSV. Have a second independent reviewer annotate before adjudication. Rerun research.py to compute macro F1 when all three classes occur. No human scores are claimed.

Before publication, obtain more sources and point-in-time price histories, audit alias precision, compare source-specific results, freeze the classifier before a new holdout, include a volume-only baseline and use non-overlapping targets or block bootstrap uncertainty. The sample is heavily weighted toward banks. Cross-sector generalizations and causal claims are unsupported.
