# NusaSentiment on Streamlit Community Cloud

This setup uses one Supabase Free Postgres project, one scheduled GitHub Actions workflow and a read-only Streamlit app. No paid add-ons are required by the code. Keep GitHub paid overages disabled and check quotas before enabling the schedule. A published dashboard displays third-party headlines and prices. Check redistribution permissions before granting public access.

## 1. Prepare Supabase

1. Create an empty **Free** project or use an existing dedicated free project. If no free project slot is available, stop instead of upgrading.
2. Run [setup.sql](supabase/setup.sql) in the SQL Editor. Keep the two generated passwords in a password manager. Running the script again rotates both credentials. Avoid projects where these role names are already used.
3. Under **Connect**, copy the **Session pooler** host, project reference and port (normally 5432). Use the exact host from the dashboard. The examples below are placeholders. Substitute each account's own password. The application requires TLS.

| Destination | Secret | Value pattern |
|---|---|---|
| GitHub repository Actions secret | `SUPABASE_WRITER_DSN` | `postgresql://nusa_writer.PROJECT_REF:WRITER_PASSWORD@POOLER_HOST:5432/postgres` |
| Streamlit Secrets | `SUPABASE_READER_DSN` | `postgresql://nusa_reader.PROJECT_REF:READER_PASSWORD@POOLER_HOST:5432/postgres` |

Never put real DSNs in Git, workflow YAML, notebook output, screenshots or chat. The app does not need the postgres administrator password, a service role key or a public database API. The private schema stores one versioned ZIP as a bytea value in a singleton row. Reader credentials give access to this whole bundle. Neither private watchlists nor model weights are included.

## 2. Enable the first refresh after pushing

1. On GitHub, open **Settings → Secrets and variables → Actions**. Set the writer secret. Optionally set repository variable `NUSA_EXTRA_SYMBOLS` to a JSON object such as `{"SMDR":"Samudera Indonesia Tbk."}`. Up to ten extra IDX symbols can supplement the initial ten. Verify Yahoo availability before adding symbols.
2. Once the workflow is on the default branch, enable Actions. Select **NusaSentiment Daily → Run workflow**. Wait for the publication verification. The schedule runs at 12:17 UTC (19:17 WIB), subject to GitHub delays. A public repository with prolonged inactivity may have scheduled runs disabled. Check Actions regularly.
3. Check the SQL Editor with `select published_at, octet_length(payload), revision from nusa.snapshot;`. There should be one row. Keep the project private until data rights are confirmed.

The first run downloads the fixed historical Kaggle and Mendeley datasets, public RSS, Yahoo daily prices and pinned IndoRoBERTa weights. Later runs restore prior headlines, scores and prices, fetch recent data and recompute forecasts. The 32 MiB cap applies to the compressed bundle. GitHub caches the public model. Cache loss causes a fresh download. No database export or raw archive is committed. A failed critical step leaves the previous release online. Partial feed failures are reported in the sidebar. If a new ticker has no usable data, remove it from the variable and retry.

## 3. Deploy

In Streamlit Community Cloud select **KsmaJatt/NusaSentiment**, branch **main**, entrypoint **cloud_app.py**, Python **3.11**. In Advanced settings paste the reader secret as TOML:

```toml
SUPABASE_READER_DSN = "postgresql://nusa_reader.PROJECT_REF:READER_PASSWORD@POOLER_HOST:5432/postgres"
```

Use the root requirements.txt. The cloud reader does not load PyTorch. Test the summary, news links, both models in Lab Riset and a private browser session. Changes to a visitor's watchlist are session-only. Search also supports on-demand Yahoo Finance tickers and Google News RSS with lexical sentiment. The session watchlist never writes to Supabase. The cloud app checks for a new revision every five minutes while open, reuses the bundle across users and can redownload after sleep. A cold start needs a working database. Verify the last update timestamp and check the next scheduled run.

For a local preview set the reader secret in the ignored .streamlit/secrets.toml and run `python -m streamlit run cloud_app.py`. Use `app.py` for the original local SQLite version. Windows scheduling stays independent. Disabling the GitHub Actions workflow stops future cloud refreshes. Revoke database logins with `alter role nusa_reader nologin;` and `alter role nusa_writer nologin;` if retiring the deployment.

References: [Supabase connections](https://supabase.com/docs/guides/database/connecting-to-postgres), [pricing](https://supabase.com/pricing), [Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management), [GitHub schedules](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onschedule).
