# SpendLens

A full-stack expense dashboard that explains its totals. Review a bank-style statement, resolve duplicate transactions and trace a spending insight back to its payment.

![SpendLens Insights with fictional data](docs/insights.png)

## Run locally

With Docker Compose, run `docker compose up --build` and open http://127.0.0.1:8000. Compose uses PostgreSQL 16 with example local credentials. Never reuse these credentials in a hosted service.

On Windows with Python 3.12 and Node.js 22 installed, run `run-windows.bat`. The first run installs dependencies and builds React. For the equivalent manual setup on Linux or macOS, use the following commands from the repository root.

```sh
(cd frontend && npm ci && npm run build)
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Try the demo

1. Create a local account with a unique test password of 12–128 characters. Use fictional data only.
2. Select **Import statement** and open `data/bank.pdf`. Eight rows are eligible. A salary credit and duplicate are excluded. Confirm the selection to see ₹2,032.50 net spending.
3. Upload `data/bank.csv` to demonstrate duplicate detection across file formats. No additional records should be eligible.
4. Import `data/ml-demo.csv`, select **Insights → June 2026**, and enter “Spending on food”. Follow the ₹8,750 result to the underlying debit.

![Statement preview](docs/review.png)

## How it works

| Layer | Implementation |
| --- | --- |
| Interface | React, Vite, Tailwind CSS and responsive charts |
| API | FastAPI, account-scoped SQLAlchemy sessions, Argon2id passwords and revocable JWT sessions |
| Ledger | Integer paise, composite owner and transaction keys, replay checks and linked refunds |
| Storage | Local SQLite or PostgreSQL via psycopg |
| Analytics | TF-IDF and logistic regression, Isolation Forest, weighted three-month forecast |

The preview parses UTF-8 CSV or text PDFs with one ruled table per page. Review extracted records before confirming. Credits require an original reference to qualify as refunds. Scanned or encrypted PDFs are unsupported.

The classifier trains locally on 288 fictional labels. In a [24-example synthetic check](docs/evaluation.txt), it classified 16 correctly and deferred eight. Real-world accuracy is unknown. Saved merchant rules take priority. Monthly estimates depend on statement coverage. Anomaly flags and recurring charges are suggestions for review. Questions use limited English templates.

## Verification

Run `python -m pytest -q` in the development environment. The PostgreSQL test runs only when TEST_POSTGRES_URL points to a disposable database using the postgresql+psycopg driver. It writes test accounts. Run `python -m backend.evaluate` for the classifier challenge. See [technical walkthrough](docs/INTERVIEW.md).

## Deployment

The [verification workflow](.github/workflows/verify.yml) runs Python tests with PostgreSQL and checks a Docker build. The [Render blueprint](render.yaml) is an optional deployment template. Review resource availability, costs and retention before provisioning. It uses a managed database URL, a generated session secret and HTTPS cookies. The container reads PORT. Use /api/health for startup checks.

This is a portfolio demo. Keep the service private or restrict access during testing. The app has open registration, no email recovery, in-memory rate limiting and no production migration or backup automation. Use only fictional statements. Keep secrets and databases outside Git. The default local signing key changes at restart.
