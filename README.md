# SpendLens

[![Verify SpendLens](https://github.com/Adityaaa29-coder/SpendLens/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Adityaaa29-coder/SpendLens/actions/workflows/verify.yml)

SpendLens turns CSV and PDF statements into a spending dashboard where you can trace each total back to the payments and refunds behind it.

**[Open the live demo](https://spendlens-zuyd.onrender.com/)** · [Try a sample statement](#try-a-sample-statement) · [Architecture](#architecture) · [Run locally](#run-locally)

The demo requires a test account. Use fictional data only. To explore without signing in, see the screenshots below.

![SpendLens dashboard showing spending totals and transactions for fictional data](docs/dashboard.png)

## Why two ₹60 Metro fares count twice

The sample statement contains two Metro fares on the same day. They have different references, B08 and B09, so both count. The ₹450 café payment appears twice with the same reference, B05. SpendLens counts it once and links a ₹150 refund to it, leaving ₹300 in café spending.

| Statement check | Expected result |
| --- | --- |
| Preview ten rows | Eight eligible entries, one duplicate and one salary credit |
| Confirm the eight entries in an empty account | ₹2,182.50 in payments minus ₹150 in refunds gives **₹2,032.50** |
| Import the same statement in another format | Zero new entries |

## Try a sample statement

1. [Open SpendLens](https://spendlens-zuyd.onrender.com/) and select **Create account**. Use a unique test password of 12–128 characters.
2. Download [bank.pdf](data/bank.pdf) from GitHub. Choose **Import statement**, review the rows and confirm the eligible entries.
3. Repeat with [bank.csv](data/bank.csv). Check that the original total stays unchanged.
4. For a separate example, import [ml-demo.csv](data/ml-demo.csv). Open **Insights**, select **June 2026** and ask “Spending on food”. Follow the ₹8,750 result to the original debit.

<details>
<summary>View the statement review screen</summary>

![Statement preview with row eligibility and review controls](docs/review.png)

</details>

<details>
<summary>View the Insights screen</summary>

![Insights showing a spending question and the underlying payment](docs/insights.png)

</details>

## Architecture

```mermaid
flowchart TD
    UI["React dashboard"] --> API["FastAPI · authenticated requests"]
    API -->|CSV or PDF| Preview["Statement preview"]
    Preview -->|Review rows| UI
    Preview -->|Confirmed selection| Ledger["Ledger · duplicate and refund checks"]
    Ledger -->|SQLAlchemy| DB[("PostgreSQL or SQLite")]
    DB -->|Account transactions| Insights["Spending totals and local models"]
    Insights -->|Results via API| UI
```

| Layer | Implementation |
| --- | --- |
| Interface | React, Vite, Tailwind CSS and responsive charts |
| API | FastAPI, account-scoped SQLAlchemy sessions, Argon2id passwords and revocable JWT sessions |
| Ledger | Integer paise, composite owner and transaction keys, replay checks and linked refunds |
| Storage | Local SQLite or PostgreSQL via psycopg |
| Analytics | TF-IDF and logistic regression, Isolation Forest, weighted three-month forecast |

The preview parses UTF-8 CSV or text PDFs with one ruled table per page. Review extracted records before confirming. Credits require an original reference to qualify as refunds. Scanned or encrypted PDFs are unsupported.

The classifier trains locally on 288 fictional labels. In a [24-example synthetic check](docs/evaluation.txt), it classified 16 correctly and deferred eight. Real-world accuracy is unknown. Saved merchant rules take priority. Monthly estimates depend on statement coverage. Anomaly flags and recurring charges are suggestions for review. Questions use limited English templates.

## Run locally

With Docker Compose, run `docker compose up --build` and open http://127.0.0.1:8000. Compose uses PostgreSQL 16 with example local credentials. Never reuse these credentials in a hosted service.

On Windows with Python 3.12 and Node.js 22 installed, run `run-windows.bat`. The first run installs dependencies and builds React. For the equivalent manual setup on Linux or macOS, use the following commands from the repository root.

```sh
(cd frontend && npm ci && npm run build)
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Tests and CI

The [GitHub Actions workflow](.github/workflows/verify.yml) runs pytest with PostgreSQL, builds a Docker image, starts the container and checks both `/api/health` and the React entry point.

```sh
python -m pytest -q
python -m backend.evaluate
```

The PostgreSQL test writes test accounts and runs only when `TEST_POSTGRES_URL` points to a disposable database using the `postgresql+psycopg` driver. The second command evaluates the classifier on fictional examples. See the [technical walkthrough](docs/INTERVIEW.md) for implementation details.

## Deployment and limits

The [Render blueprint](render.yaml) is an optional deployment template. Review resource availability, costs and retention before provisioning. It uses a managed database URL, a generated session secret and HTTPS cookies. The container reads PORT. Use /api/health for startup checks.

This is a portfolio demo. The app has open registration, no email recovery, in-memory rate limiting and no production migration or backup automation. Use only fictional statements. Keep secrets and databases outside Git. The default local signing key changes at restart.
