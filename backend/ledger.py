"""Business rules isolated from HTTP and presentation."""
from collections import defaultdict
from datetime import date
from statistics import median
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Transaction, MerchantRule, Budget, ImportRun
import csv
import io
import json
import re

CATEGORIES = ["Food & dining", "Transport", "Shopping", "Groceries", "Utilities", "Education", "Health", "Entertainment", "Other", "Uncategorised"]
KEYWORDS = {
    "Food & dining": ("cafe", "restaurant", "swiggy", "zomato", "pizza", "coffee", "canteen"),
    "Transport": ("metro", "uber", "ola", "fuel", "railway", "rapido"),
    "Shopping": ("amazon", "flipkart", "mall", "clothing"),
    "Groceries": ("grocery", "grocers", "dmart", "bigbasket", "supermarket"),
    "Utilities": ("electricity", "internet", "jio", "airtel", "water bill"),
    "Education": ("coursera", "udemy", "bookstore", "college"),
    "Health": ("pharmacy", "hospital", "clinic"),
    "Entertainment": ("pvr", "cinema", "netflix", "spotify"),
}
REQUIRED = {"id", "date", "merchant", "type", "amount_paise", "original_id"}
MAX_AMOUNT = 10**12

def merchant_key(value):
    return " ".join(value.casefold().split())

def classify(merchant, rules):
    key = merchant_key(merchant)
    if key in rules:
        return rules[key], "Saved rule"
    words = set(re.findall(r"\w+", key))
    for category, keywords in KEYWORDS.items():
        if any(k in words or (" " in k and k in key) for k in keywords):
            return category, "Keyword"
    from .intelligence import predict
    label,score=predict(merchant)
    return label, "Review" if label=="Uncategorised" else f"ML score {score:.0%}"

def category_for(merchant, rules):
    return classify(merchant,rules)[0]

def source_signature(row):
    return (row.date, row.merchant, row.type, row.amount_paise, row.original_id)

def parse_row(row):
    if None in row or any(row.get(k) is None for k in REQUIRED):
        raise ValueError("Wrong number of CSV columns")
    values = {k: row[k].strip() for k in REQUIRED}
    if not 1 <= len(values["id"]) <= 128:
        raise ValueError("Transaction ID is required (max 128 characters)")
    if not 1 <= len(values["merchant"]) <= 160:
        raise ValueError("Merchant is required (max 160 characters)")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", values["date"]):
        raise ValueError("Date must be YYYY-MM-DD")
    day = date.fromisoformat(values["date"])
    if values["type"] not in ("debit", "refund"):
        raise ValueError("Type must be debit or refund")
    if not re.fullmatch(r"[0-9]+", values["amount_paise"]) or len(values["amount_paise"]) > 13:
        raise ValueError("Amount must be positive integer paise")
    amount = int(values["amount_paise"])
    if not 0 < amount <= MAX_AMOUNT:
        raise ValueError("Amount outside supported range")
    original_id = values["original_id"] or None
    if original_id and len(original_id) > 128:
        raise ValueError("Original ID too long")
    if values["type"] == "debit" and original_id:
        raise ValueError("Debit must not have an original ID")
    return Transaction(id=values["id"], date=day, merchant=values["merchant"],
                       merchant_key=merchant_key(values["merchant"]), type=values["type"],
                       amount_paise=amount, original_id=original_id)

def import_csv(session: Session, text: str, filename="transactions.csv"):
    reader = csv.DictReader(io.StringIO(text), strict=True)
    if reader.fieldnames is None or len(reader.fieldnames) != len(REQUIRED) or set(reader.fieldnames) != REQUIRED:
        raise ValueError("CSV header must contain exactly: id,date,merchant,type,amount_paise,original_id")
    existing = {t.id: t for t in session.scalars(select(Transaction).where(Transaction.owner == session.info["uid"]))}
    rules = {r.merchant_key: r.category for r in session.scalars(select(MerchantRule).where(MerchantRule.owner == session.info["uid"]))}
    report = {"inserted": 0, "duplicates": 0, "conflicts": 0, "invalid": 0, "issues": []}
    for row in reader:
        line = reader.line_num
        if line > 10002:
            raise ValueError("Maximum 10,000 records per upload")
        try:
            candidate = parse_row(row)
        except (ValueError, OverflowError) as exc:
            report["invalid"] += 1
            report["issues"].append({"line": line, "id": str(row.get("id", ""))[:128], "reason": str(exc)})
            continue
        previous = existing.get(candidate.id)
        if previous:
            if source_signature(previous) == source_signature(candidate):
                report["duplicates"] += 1
            else:
                report["conflicts"] += 1
                report["issues"].append({"line": line, "id": candidate.id, "reason": "ID exists with different source fields; first record retained"})
            continue
        candidate.category = category_for(candidate.merchant, rules)
        candidate.owner = session.info["uid"]
        session.add(candidate)
        existing[candidate.id] = candidate
        report["inserted"] += 1
    session.flush()
    session.add(ImportRun(owner=session.info["uid"], filename=filename[:255], report=json.dumps(report)))
    return report

def ledger_rows(session):
    transactions = list(session.scalars(select(Transaction).where(Transaction.owner == session.info["uid"]).order_by(Transaction.date, Transaction.id)))
    by_id = {t.id: t for t in transactions}
    refunded = defaultdict(int)
    rows = []
    for t in transactions:
        category = t.category
        reason = None
        if t.type == "refund":
            original = by_id.get(t.original_id)
            if not original or original.type != "debit":
                reason = "Original debit missing"
            elif t.date < original.date:
                reason = "Refund predates original"
            elif refunded[original.id] + t.amount_paise > original.amount_paise:
                reason = "Refund exceeds remaining original amount"
            else:
                refunded[original.id] += t.amount_paise
                category = original.category
        rows.append({"id": t.id, "date": t.date.isoformat(), "merchant": t.merchant,
                     "type": t.type, "amount_paise": t.amount_paise, "original_id": t.original_id,
                     "category": category, "status": "review" if reason else "reconciled" if t.type == "refund" else "recorded",
                     "review_reason": reason})
    return rows

def spending_summary(rows, month=None, budgets=None):
    selected = [r for r in rows if not month or r["date"].startswith(month)]
    groups = defaultdict(lambda: {"gross": 0, "refunds": 0, "net": 0})
    series = defaultdict(lambda: {"gross": 0, "refunds": 0})
    for r in selected:
        if r["status"] == "review":
            continue
        c, d = groups[r["category"]], series[r["date"]]
        field = "gross" if r["type"] == "debit" else "refunds"
        c[field] += r["amount_paise"]
        d[field] += r["amount_paise"]
    for c in groups.values():
        c["net"] = c["gross"] - c["refunds"]
    gross = sum(c["gross"] for c in groups.values())
    refunds = sum(c["refunds"] for c in groups.values())
    debit_rows = [r for r in rows if r["type"] == "debit"]
    amounts = defaultdict(list)
    for r in debit_rows:
        amounts[r["category"]].append(r["amount_paise"])
    insights = []
    for r in selected:
        if r["type"] != "debit":
            continue
        # Compare with other transactions in the category, not with itself or future payments.
        peers = [p["amount_paise"] for p in debit_rows if p["category"] == r["category"] and p["date"] <= r["date"] and p["id"] != r["id"]]
        if len(peers) >= 3:
            typical = int(median(peers))
            if r["amount_paise"] >= 2.5 * typical and r["amount_paise"] - typical >= 20000:
                insights.append({"id": r["id"], "merchant": r["merchant"], "amount_paise": r["amount_paise"], "reason": f"Above 2.5× the category's peer median (₹{typical/100:,.2f})"})
    budget_rows = []
    if month:
        for category, limit in (budgets or {}).items():
            used = max(0, groups.get(category, {}).get("net", 0))
            budget_rows.append({"category": category, "limit": limit, "used": used, "status": "over" if used > limit else "near" if used >= .8 * limit else "on track"})
    return {"gross": gross, "refunds": refunds, "net": gross-refunds, "count": len(selected),
            "review_count": sum(r["status"] == "review" for r in selected),
            "categories": sorted([{"category": name, **c} for name, c in groups.items()], key=lambda c: -c["gross"]),
            "daily": [{"date": day, **values} for day, values in sorted(series.items())],
            "insights": insights, "budgets": budget_rows, "transactions": selected}

def set_category(session, transaction_id, category, remember=False):
    t = session.get(Transaction, (session.info["uid"], transaction_id))
    if not t:
        raise LookupError("Transaction not found")
    if t.type != "debit":
        raise ValueError("Edit the original debit to change a refund's category")
    t.category = category
    if remember:
        rule = session.get(MerchantRule, (session.info["uid"], t.merchant_key))
        if rule:
            rule.category = category
        else:
            session.add(MerchantRule(owner=session.info["uid"], merchant_key=t.merchant_key, category=category))
    session.flush()
