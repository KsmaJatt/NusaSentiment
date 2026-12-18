# NusaSentiment

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-3110/)
[![Streamlit dashboard](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://nusasentiment.streamlit.app/)
[![Supabase](https://img.shields.io/badge/Supabase-181818?logo=supabase&logoColor=3FCF8E)](https://supabase.com/)
[![NusaSentiment Daily](https://github.com/KsmaJatt/NusaSentiment/actions/workflows/nusa-daily.yml/badge.svg?branch=main)](https://github.com/KsmaJatt/NusaSentiment/actions/workflows/nusa-daily.yml)
[![Code license MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**[Open the live dashboard on Streamlit](https://nusasentiment.streamlit.app/)**

Indonesian-language Streamlit dashboard and reproducible Python research workflow for news tone and IDX volatility. Explore IHSG and a customizable watchlist starting with ten equities, compare rebased adjusted prices and returns, inspect individual headlines, and export paired five-session volatility forecasts. Compare price-only and sentiment-enhanced five-session direction probabilities in Lab Riset. Experimental research only.

## Run locally

Use Python 3.11 from the repository root. PowerShell example:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python pipeline.py --refresh
.venv/Scripts/python research.py
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m streamlit run app.py --server.address 127.0.0.1
```

For neural scoring, install requirements-ai.txt instead, run python model.py once from the activated environment (~500 MB of weights) and add --ai to the pipeline command before running research.py. Model revision 7074c3266956be9893ac181e834136f026ce733a. Windows shortcuts Start.cmd and Refresh.cmd assume this AI setup. Stop an existing server on port 8501 before restarting. Run Refresh.cmd to perform the same update as the local Windows task. Cloning this project does not install a scheduled task. The original Windows setup runs NusaSentimentDaily at 19:00 Jakarta local time with the signed-in user's limited privileges. StartWhenAvailable is enabled, with two retry attempts spaced 20 minutes apart on failure. Keep the PC online and signed in. Moving this folder requires updating the scheduled action (pythonw.exe in .venv/Scripts, argument daily.py, working directory the project root). Disable it with Disable-ScheduledTask -TaskName NusaSentimentDaily.

The updater admits today's price after 18:00 WIB. It merges relevant ANTARA Bursa, CNBC Market and Google News RSS headlines, scores missing titles locally and rebuilds forecasts. Feed windows are limited and may miss stories during downtime. See data/daily.log and data/status.json. An open dashboard checks for changed snapshots every minute. Pending headlines stay outside session metrics until a later close is available. Open the numbered notebooks in order using the project environment. They read local snapshots and do not require network access.

## Sources and coverage

- Yahoo Finance daily chart data, yfinance fallback. Symbols ^JKSE and BBCA, BBRI, BMRI, BBNI, TLKM, ASII, GOTO, ANTM, ADRO, UNVR with .JK suffix. Start January 2021 or first available date. Historical adjusted values can be revised. See [yfinance use notes](https://github.com/ranaroussi/yfinance).
- [Tri Agung J., CNBC Indonesia stock news](https://www.kaggle.com/datasets/triagungj/cnbc-indonesia-stock-news-sentiment-dataset), January 2024–March 2025. Keep titles mentioning IHSG or a tracked ticker/alias. Dates have no publication time. Row identifiers link to the dataset, not fabricated article URLs. Supplied sentiment labels are not used.
- [Muhammad Bayu Anugrah Utama, Mendeley v1](https://doi.org/10.17632/xtckdsgpzt.1), January 28–April 2, 2026. CNBC Indonesia IHSG-tagged articles. Assume WIB. The two archives have different selection rules and a coverage gap. No news observations for 2021–23.
- [Financial IndoRoBERTa model card](https://huggingface.co/will702/indo-roBERTa-financial-sentiment-v2). Its training data includes the Kaggle corpus. Neural results are retrospective and cannot establish out-of-sample generalization of the text model. The lexicon does not use Kaggle labels.

The two seed archives are static. Daily RSS snapshots supplement them. To add authorized headlines, put UTF-8 CSV at data/extra.csv following sample.csv (fictional, excluded from ingestion by default). Supply market-relevant titles, distinct HTTPS links, and WIB timestamps YYYY-MM-DD HH:MM. Extra rows enter the market pool; ticker matching still applies. Re-run ingestion and research. Exact normalized titles and URLs are deduplicated, earliest first. A source checksum change requires reviewing the new release. Keep snapshots, user labels, and publisher text out of Git and do not redistribute without checking rights.

## Local snapshot and findings

December 17, 2026 build: 2,432 distinct filtered titles, including 1,574 in the IHSG panel across 276 news sessions. Price coverage ends December 16. Individual panels overlap. Not every instrument meets the 20-news-session minimum. TLKM, ASII, ANTM and UNVR have too few sessions for forecasts.

IHSG, all 258 paired test origins, same dates for all models in this build:

| Model | MAE (annualized percentage points) | QLIKE |
|---|---:|---:|
| GARCH | 6.658 | 0.557 |
| GARCH + lexicon | 6.716 | 0.572 |
| GARCH + IndoRoBERTa | 6.576 | 0.633 |

The neural correction reduced MAE slightly and worsened QLIKE. The lexicon lost on both metrics. These results do not demonstrate a dependable forecasting advantage. See [study notes](RESEARCH.md).

## Deployment

Use [the deployment guide](DEPLOY.md) for Supabase Free, GitHub Actions and Streamlit Community Cloud. The hosted entrypoint is `cloud_app.py` (Python 3.11). GitHub Actions refreshes news and sentiment daily at 07:17 WIB, even when prices are current. It checks prices at 18:30, 19:30, 20:30 and 22:00 WIB. It skips processing when prices are current. For an additional news refresh, [run the workflow](https://github.com/KsmaJatt/NusaSentiment/actions/workflows/nusa-daily.yml) in `news-only` mode. See the [step-by-step guide](DEPLOY.md#manual-refresh). The app reads precomputed results using a separate database login, with session-specific watchlists. The local app.py and Windows scheduler stay independent.

## Search the live dashboard

Search by company name, ticker or Yahoo symbol such as BUVA.JK. The bundled [name index](idx_names.json) is derived from [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) by Bramanditya Adi Prabowo and distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). It is a historical directory. You can also enter a full ticker missing from the index.

Outside the scheduled universe, Streamlit requests daily Yahoo Finance prices and Google News RSS when you open a stock. It caches public responses for 30 minutes, matches headlines by ticker or company name, and scores them with the Indonesian lexicon. The research tab computes five-session forecasts on demand when enough data exists. These additions stay in your session and do not change the daily IndoRoBERTa job. Yahoo coverage and RSS availability vary by issuer.

## Adding IDX tickers locally

Run `python catalog.py` on a fresh installation or choose the directory download in the sidebar. The local [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) snapshot by Bramanditya Adi Prabowo (ODbL) is historical. Type a name fragment, ticker or Yahoo .JK code, select the issuer and confirm. The directory is not a list of currently tradable equities. Only saved tickers are polled by the daily job. Local watch.db stores the selection. If Yahoo fails, the dashboard labels unadjusted archived closes and disables live research forecasts for that instrument. A known issuer without usable prices can still show news. New titles use lexical scores until the daily AI pass. Google News queries cover up to one year on first add, then seven days, subject to feed limits.

## License

Copyright (c) 2026 KsmaJatt. The original NusaSentiment source code and notebooks are available under the [MIT License](LICENSE). You may use, modify, and distribute the code, including commercially, provided you retain the copyright and permission notices in copies or substantial portions.

### Third-party data and models

The project license covers only our original work. The following materials have their own terms.

| Material | License and attribution |
| --- | --- |
| [IDX-Dataset](https://github.com/Pholenk/IDX-Dataset) by Bramanditya Adi Prabowo | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The bundled [ticker and company name index](idx_names.json) is an extract distributed under the same license. Retain attribution and follow the share-alike requirements for derivative databases. |
| [CNBC Indonesia stock news dataset](https://www.kaggle.com/datasets/triagungj/cnbc-indonesia-stock-news-sentiment-dataset) by Tri Agung J. | Kaggle lists [MIT](https://opensource.org/license/mit) for this dataset. We filter and deduplicate headlines and calculate our own sentiment scores. |
| [IHSG news dataset, version 1](https://doi.org/10.17632/xtckdsgpzt.1) by Muhammad Bayu Anugrah Utama, Mendeley Data | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We normalize timestamps, deduplicate headlines, and add sentiment scores. Credit the creator, link the license, and indicate changes when sharing. |
| [Financial IndoRoBERTa](https://huggingface.co/will702/indo-roBERTa-financial-sentiment-v2) by will702 | The model card lists [MIT](https://opensource.org/license/mit). We download the model weights separately. |
| Yahoo Finance prices and news from Google News, ANTARA, and CNBC Indonesia | Provider terms and publisher rights apply. See the [yfinance usage notice](https://github.com/ranaroussi/yfinance#readme). Check permissions before redistributing market data or publisher content. |
