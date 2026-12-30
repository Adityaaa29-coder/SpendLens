"""Normalize bank exports, then reconcile against the authenticated ledger."""
import csv
import io
import re
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from sqlalchemy import select
from .ledger import REQUIRED, parse_row, source_signature, classify, merchant_key
from .models import MerchantRule, Transaction

FIELDS = ["id","date","merchant","type","amount_paise","original_id"]
ALIASES = {
    "date": ["date","transactiondate","txndate","postingdate"],
    "merchant": ["merchant","description","narration","particulars","transactionremarks","remarks"],
    "id": ["id","reference","refno","referenceno","referencenumber","transactionid","txnid","utr","chqrefno","refnochqno"],
    "debit": ["withdrawal","withdrawalamt","withdrawalamount","debit","debitamount","debitinr","debitamt"],
    "credit": ["deposit","depositamt","depositamount","credit","creditamount","creditinr","creditamt"],
    "amount": ["amount","amountinr","transactionamount"],
    "direction": ["drcr","crdr","type","transactiontype","debitcredit"],
    "original_id": ["originalid","originalreference"],
}

def columns(row):
    labels = [re.sub('[^a-z0-9]', '', (v or '').lower()) for v in row]
    if len(row)==6 and set(row)==REQUIRED:
        return dict(zip(row,range(6)))
    mapping={}
    for name, aliases in ALIASES.items():
        found=[i for i,x in enumerate(labels) if x in aliases]
        if len(found)==1:
            mapping[name]=found[0]
    if {'id','merchant','date'}<=mapping.keys() and ({'debit','credit'}<=mapping.keys() or {'amount','direction'}<=mapping.keys()):
        return mapping

def tables(payload, filename):
    if filename.lower().endswith('.csv'):
        text=payload.decode('utf-8-sig')
        sep=max([',',';','\t'],key=lambda c:max((line.count(c) for line in text.splitlines()[:30]),default=0))
        rows=list(csv.reader(io.StringIO(text),delimiter=sep,strict=True))
        for i,row in enumerate(rows[:30]):
            header=columns([v.strip() for v in row])
            if header:
                yield header, len(row), [(str(j),r) for j,r in enumerate(rows[i+1:],i+2)]
                return
        raise ValueError("Unknown columns. Include date, description, reference and debit/credit columns.")
    if not filename.lower().endswith('.pdf'):
        raise ValueError("Choose a UTF-8 CSV or a text PDF.")
    import pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(payload)) as pdf:
            if not 1<=len(pdf.pages)<=20:
                raise ValueError("PDF must have 1–20 pages.")
            for page_no,page in enumerate(pdf.pages,1):
                matches=[]
                for table in page.extract_tables():
                    for i,row in enumerate(table[:5]):
                        header=columns(row)
                        if header:
                            matches.append((header,len(row),[(f"p{page_no} · {j}",r) for j,r in enumerate(table[i+1:],i+2)]))
                            break
                if len(matches)!=1:
                    raise ValueError(f"Page {page_no} needs one supported ruled table with headers. Try CSV instead.")
                yield matches[0]
    except Exception as exc:
        if isinstance(exc,ValueError) and str(exc).startswith(("Page ","PDF must")):
            raise
        raise ValueError("Cannot read this PDF. Use an unlocked text PDF with a ruled table or export CSV.") from exc

def paise(raw):
    s=re.sub(r'^(?:₹|INR|Rs\.?)\s*','',raw,flags=re.I)
    if s in ('','-','—'):
        return 0
    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]{1,2})?',s) or len(s)>24:
        raise ValueError("Check rupee amount")
    return int(Decimal(s.replace(',',''))*100)

def bank_row(r):
    for fmt in ("%Y-%m-%d","%d/%m/%Y","%d-%m-%Y","%d %b %Y","%d-%b-%Y","%d/%m/%y"):
        try:
            day=datetime.strptime(r['date'],fmt).date().isoformat()
            break
        except ValueError:
            continue
    else:
        raise ValueError("Expected ISO or day-first date")
    if 'debit' in r and 'credit' in r:
        debit,credit=paise(r['debit']),paise(r['credit'])
        if bool(debit)==bool(credit):
            raise ValueError("Expected exactly one positive debit or credit")
    else:
        direction=r['direction'].lower().strip('.')
        if direction not in ('debit','dr','d','credit','cr','c','refund'):
            raise ValueError("Unknown transaction direction")
        amount=paise(r['amount'])
        debit,credit=(amount,0) if direction in ('debit','dr','d') else (0,amount)
    original=r.get('original_id','')
    return dict(id=r['id'],date=day,merchant=r['merchant'],type='debit' if debit else 'refund' if original else 'credit',
                amount_paise=debit or credit,original_id=original)

def preview(db,payload,filename):
    uid=db.info['uid']
    seen={t.id:t for t in db.scalars(select(Transaction).where(Transaction.owner==uid))}
    rules={r.merchant_key:r.category for r in db.scalars(select(MerchantRule).where(MerchantRule.owner==uid))}
    result=[]
    for mapping,width,lines in tables(payload,filename):
        for line,raw in lines:
            cells=[' '.join((x or '').split()) for x in raw]
            if not any(cells) or columns(cells):
                continue
            if len(result)>=2000:
                raise ValueError("Split the file into at most 2,000 rows per upload.")
            item={"line":line,"index":len(result),"status":"Invalid","reason":""}
            result.append(item)
            try:
                if len(cells)!=width:
                    raise ValueError("Column count mismatch")
                row={k:cells[v] for k,v in mapping.items()}
                if 'amount_paise' not in mapping:
                    row=bank_row(row)
                if row['type']=='credit':
                    item.update(row,status="Excluded",reason="Credit without original debit reference")
                    continue
                candidate=parse_row({k:str(v) for k,v in row.items()})
                item.update(row,amount_paise=candidate.amount_paise)
                previous=seen.get(candidate.id)
                if previous:
                    item['status']="Duplicate" if source_signature(previous)==source_signature(candidate) else "Conflict"
                    item['reason']="Already recorded" if item['status']=="Duplicate" else "ID has different details"
                    continue
                candidate.category,source=classify(candidate.merchant,rules)
                if candidate.type=="debit": item["source"]=source
                item.update(status="Ready",category=candidate.category if candidate.type=='debit' else "Linked on import")
                seen[candidate.id]=candidate
            except (ValueError,OverflowError) as exc:
                item['reason']=str(exc)[:120]
    if not result:
        raise ValueError("No statement rows found.")
    return result

def export_selected(rows,indices):
    selected=[r for r in rows if r['index'] in indices and r['status']=='Ready']
    if not selected or len(selected)!=len(indices):
        raise ValueError("Selection changed. Reopen the file to refresh the preview.")
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=FIELDS,extrasaction='ignore')
    writer.writeheader()
    writer.writerows(selected)
    return out.getvalue()


def recurring(rows, month):
    """Find the latest 3-month chain even if extra payments interrupt it."""
    groups = defaultdict(dict)
    for row in rows:
        if row["type"] != "debit" or (month and row["date"][:7] > month):
            continue
        key = (merchant_key(row["merchant"]), row["amount_paise"])
        day = datetime.fromisoformat(row["date"]).date()
        # Same-day repeats need only one representative for pattern detection.
        # The ledger still counts all distinct transaction IDs.
        groups[key].setdefault(day, row)

    matches = []
    for payments in groups.values():
        if len(payments) < 3:
            continue
        pairs = {}
        latest = None
        for day in sorted(payments):
            if day.year == 1 and day.month == 1:
                continue
            previous_month = day.replace(day=1) - timedelta(days=1)
            for gap in range(25, 36):
                if day.toordinal() <= gap:
                    break
                earlier = day - timedelta(days=gap)
                if earlier not in payments or earlier.month != previous_month.month:
                    continue
                pairs.setdefault(day, earlier)
                if earlier in pairs and (not month or day.isoformat()[:7] == month):
                    latest = (pairs[earlier], earlier, day)
                    break
        if latest:
            last = payments[latest[-1]]
            matches.append(dict(merchant=last["merchant"], amount_paise=last["amount_paise"],
                                dates=[payments[d]["date"] for d in latest],
                                ids=[payments[d]["id"] for d in latest]))
    return matches
