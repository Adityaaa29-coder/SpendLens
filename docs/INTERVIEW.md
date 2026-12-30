# SpendLens — interview walkthrough

## 60-second project pitch
SpendLens is a full-stack expense analytics application that focuses on correctness and explainability, rather than just visualising CSV rows. I built a React interface backed by FastAPI and SQLAlchemy. The import pipeline validates each record, uses stable transaction IDs to deduplicate repeated imports, flags conflicting IDs, and preserves genuine equal payments. Refunds are matched to original debits and excluded from computed spending until their references are valid. Users can trace each aggregate down to its transactions, correct categories, and set monthly budget limits. I tested the financial invariants with a fictional data set and automated API tests.

Understand and run the project before presenting this pitch. Describe your own contributions honestly; this first version was generated with AI assistance.

## Code reading order
1. `data/exercise.csv` and `tests/test_spendlens.py`: contract and expected behaviour.
2. `backend/models.py`: identity and persistence.
3. `backend/ledger.py`: import, reconciliation, category assignment and aggregations.
4. `backend/main.py`: API routes, sessions, transaction boundaries and validation.
5. `frontend/src/main.jsx`: state, filters, API calls, chart views and edit forms.
6. `frontend/src/styles.css`: responsive presentation.

## Questions you should be able to answer
- Why is merchant + amount + date not a reliable unique key? Two real payments may share those fields.
- What's the difference between duplicate and conflicting input? The first has identical source fields and matching ID; the second has matching ID but changed source fields. We never silently overwrite conflicts.
- What is idempotency? The same file can be imported repeatedly without adding duplicate ledger rows. An audit entry still records each import attempt.
- Why use a database primary key if Python already has a dictionary? The DB enforces the invariant even when multiple requests execute concurrently. The dictionary makes a batch comparison efficient, and the import lock coordinates concurrent imports.
- How are refunds reconciled? Build a dictionary of original debit IDs and track cumulatively accepted refunds, with date and total checks. Pending refunds can resolve when their originals arrive.
- Why integer paise? Decimal money should not accumulate binary-float rounding error. Conversion to rupees is presentation only.
- How do you ensure a category update doesn't create a duplicate conflict? The importer compares original source fields, not mutable derived category.
- Which test prevents double-counting the Metro transactions? The acceptance test asserts both distinct IDs survive despite equal date, merchant and amount, plus an exact total and replay check.
- How would this scale? Batch lookups by ID, indexed SQL aggregates, pagination and separate background processing for large files. Replace in-memory ledger scans with database queries and a proper reconciliation workflow. IDs are scoped per account. An additional source ID would support multiple banks.
- What makes the outlier logic explainable? It compares a transaction against the median of at least three peer transactions in the same category, requiring a ratio and an absolute difference. It reports a rule, not a fraud probability. This straightforward method is not machine learning.
- What would production deployment require? Independent security review, email verification, password recovery, migrations, encrypted communication, secrets management, rate limiting, audit policies, backups, PostgreSQL integration tests and monitoring.

## Suggested resume bullets (adapt only after you understand and verify the project)
- Developed an expense analytics platform using React, FastAPI and SQLAlchemy, with CSV ingestion, transaction-level drill-down and persistent category budgets.
- Implemented idempotent transaction imports using unique transaction identifiers, conflicting-record reporting, and refund reconciliation using integer monetary values.
- Validated transaction correctness with automated tests for duplicate detection, equal-value payments, refund limits, category corrections and month-specific spending.


## Authentication interview exercise
Create two fictional accounts. Import the same demo for each. Both should show 24 records. Change a category and budget in only one account, then switch accounts. Explain how the server verifies the JWT, checks its session ID against the logins table and passes a trusted owner ID into the ledger. Show the composite transaction primary key and the owner filters. Demonstrate that logout invalidates a previously issued token using tests/test_auth.py.

## Statement processing
Trace one payment through backend/statements.py, frontend/src/Review.jsx, then backend/ledger.py. Explain how reference IDs preserve separate same-amount purchases while preventing replay across PDF and CSV. Show how excluding unlinked credits protects net spending from salary deposits. Discuss why a debit-only spending view can still overstate expense totals for transfers. Demonstrate the exact three-payment rule and discuss missed subscriptions with variable amounts. Explain why the preview is read-only and the API repeats validation at confirmation.

## v4 interview walkthrough

Start with the import preview. Merchant corrections are scoped to an account and override keywords. When both miss, a character TF-IDF logistic regression model assigns one of eight categories. Show the ML score beside a suggested category. Scores are raw model outputs with a chosen 0.52 cutoff. Low scores defer to Uncategorised. The model trains lazily from 288 synthetic labels in data/training.csv and stays in process memory. User data is never added to this shared classifier. Existing transactions keep their stored categories.

The separate challenge set contains 24 handcrafted descriptions with overlapping vocabulary. On the test build, 16 were assigned correctly and 8 deferred. This measures toy-case coverage only. Validate on consented, independently labeled data split by merchant before making general accuracy claims. Test new abbreviations, transfers and merchants with multiple business lines.

On Insights, pandas groups gross debits by month and category. A three-month weighted moving average gives successive months weights 1, 2, 3. Missing months suppress the estimate. Incomplete months and exceptional payments can distort it. Use rolling backtests against a simple last-month baseline before relying on predictions. End dates follow the selected month or latest debit month, including fictional dates.

Isolation Forest fits on the current user's debits through the selected month, with at least 20 samples. Features are log amount and log ratio to category median. A negative decision score and an amount at least 1.5 times the category median are required. Only the five most unusual qualifying payments appear. This is an exploratory in-sample screen. It does not establish fraud. The older Overview still uses its separate 2.5x rule.

Ask SpendLens uses deterministic phrase matching, exact merchant names and category aliases. The API aggregates the authenticated ledger. Unsupported questions return guidance. The UI shows up to five matching examples and searches transaction IDs when clicked. No hosted model, paid API or generative text is involved.
