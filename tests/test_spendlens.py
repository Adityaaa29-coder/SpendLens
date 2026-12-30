from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app

ROOT = Path(__file__).resolve().parents[1]
HEADER = "id,date,merchant,type,amount_paise,original_id\n"
SAMPLE = (ROOT / "data" / "exercise.csv").read_text()

@pytest.fixture
def client():
    with TestClient(create_app("sqlite://")) as c:
        c.headers["X-SpendLens"]="1"
        assert c.post("/api/auth/signup",json={"name":"Tester","email":"a@example.com","password":"long-test-password"}).status_code==201
        yield c

def upload(c, rows):
    response = c.post("/api/import", files={"file": ("test.csv", rows.encode(), "text/csv")})
    assert response.status_code == 200, response.text
    return response.json()

def summary(c, month=None):
    r = c.get("/api/summary", params={"month": month} if month else {})
    assert r.status_code == 200, r.text
    return r.json()

def test_duplicate_vs_distinct_payment(client):
    report = upload(client, SAMPLE)
    assert report["inserted"] == 4
    assert report["duplicates"] == 1
    rows = summary(client)["transactions"]
    assert {r["id"] for r in rows} == {"T1", "T2", "T3", "T4"}
    assert sum(r["merchant"] == "Metro" for r in rows) == 2

def test_acceptance_totals_and_idempotency(client):
    upload(client, SAMPLE)
    before = summary(client)
    assert (before["gross"], before["refunds"], before["net"]) == (57000, 15000, 42000)
    report = upload(client, SAMPLE)
    assert report["duplicates"] == 5 and report["inserted"] == 0
    assert summary(client) == before

def test_conflicting_id_retains_original(client):
    upload(client, SAMPLE)
    report = upload(client, HEADER+"T1,2027-01-04,Cafe,debit,90000,\n")
    assert report["conflicts"] == 1
    assert report["issues"][0]["id"] == "T1"
    assert summary(client)["gross"] == 57000

def test_invalid_amount_not_imported(client):
    report = upload(client, HEADER+"X,2027-01-04,Cafe,debit,4.5,\nY,2027-01-04,Cafe,debit,-3,\nZ,2027-01-04,Cafe,debit,5,\n")
    assert report["inserted"] == 1 and report["invalid"] == 2
    assert summary(client)["gross"] == 5

def test_missing_refund_reconciles_when_original_arrives(client):
    upload(client, HEADER+"R1,2027-01-05,Cafe,refund,15000,T1\n")
    assert summary(client)["refunds"] == 0
    assert summary(client)["review_count"] == 1
    upload(client, HEADER+"T1,2027-01-04,Cafe,debit,45000,\n")
    after = summary(client)
    assert after["refunds"] == 15000 and after["review_count"] == 0

def test_multiple_refunds_cannot_exceed_original(client):
    upload(client, HEADER+"T1,2027-01-04,Cafe,debit,45000,\nR1,2027-01-05,Cafe,refund,30000,T1\nR2,2027-01-06,Cafe,refund,20000,T1\n")
    result = summary(client)
    assert result["refunds"] == 30000 and result["review_count"] == 1
    assert next(t for t in result["transactions"] if t["id"]=="R2")["review_reason"]

def test_category_correction_propagates_to_refund_and_next_import(client):
    upload(client,SAMPLE)
    r=client.patch("/api/transactions/T1/category",json={"category":"Other","remember":True})
    assert r.status_code==200, r.text
    upload(client,HEADER+"T5,2027-01-06,CAFE,debit,10000,\n")
    rows={r["id"]:r for r in summary(client)["transactions"]}
    assert all(rows[key]["category"]=="Other" for key in ("T1","T2","T5"))
    assert upload(client,SAMPLE)["duplicates"]==5

def test_budget_usage_and_month_filter(client):
    upload(client,SAMPLE)
    assert client.put("/api/budgets/Food%20%26%20dining",json={"amount_paise":25000}).status_code==200
    data=summary(client,"2027-01")
    assert data["budgets"][0]["used"]==30000
    assert data["budgets"][0]["status"]=="over"
    assert summary(client,"2027-02")["gross"]==0
    assert client.delete("/api/budgets/Food%20%26%20dining").status_code==200
    assert summary(client,"2027-01")["budgets"]==[]

def test_bad_csv_returns_error(client):
    r=client.post("/api/import",files={"file":("bad.csv",b"amount,date\n10,2027-01-01","text/csv")})
    assert r.status_code==400
    assert summary(client)["count"]==0

def test_refund_in_separate_month_uses_original_category(client):
    upload(client,HEADER+"T1,2027-01-31,Cafe,debit,30000,\nR1,2027-02-01,Other,refund,10000,T1\n")
    feb=summary(client,"2027-02")
    assert feb["gross"]==0 and feb["net"]==-10000
    assert feb["categories"][0]["category"]=="Food & dining"
    assert feb["categories"][0]["refunds"]==10000

def test_demo_repeat_and_review(client):
    a=client.post("/api/demo").json()
    assert a["inserted"]==24 and a["duplicates"]==1
    b=client.post("/api/demo").json()
    assert b["inserted"]==0 and b["duplicates"]==25
    data=summary(client)
    assert data["review_count"]==1 and data["insights"]
    assert len(client.get("/api/imports").json())==2

def statement(client,filename,indices=None,blob=None):
    import json
    return client.post('/api/statements/'+('preview' if indices is None else 'confirm'),
        files={'file':(filename,blob or (ROOT/'data'/filename).read_bytes())},
        data={'selected':json.dumps(indices or [])})

@pytest.mark.parametrize('name',['bank.csv','bank.pdf'])
def test_statement_review(client,name):
    rows=statement(client,name).json()['rows']
    assert len(rows)==10 and rows[2]['status']=='Excluded' and rows[5]['status']=='Duplicate'
    assert summary(client)['count']==0 and client.get('/api/imports').json()==[]
    ready=[r['index'] for r in rows if r['status']=='Ready']
    assert len(ready)==8
    assert statement(client,name,ready).json()['inserted']==8
    data=summary(client)
    assert data['gross']==218250 and data['refunds']==15000 and data['net']==203250
    assert data['recurring'][0]['ids']==['B01','B04','B07']
    assert not summary(client,'2027-02')['recurring']
    assert statement(client,name,ready).status_code==400
    assert summary(client)['count']==8

def test_subset_and_cross_format(client):
    assert statement(client,'bank.pdf',[0,1]).json()['inserted']==2
    rows=statement(client,'bank.csv').json()['rows']
    assert rows[0]['status']==rows[1]['status']=='Duplicate'
    assert rows[3]['status']=='Ready'
    assert not summary(client)['recurring']

def test_directions_invalid_and_conflict(client):
    raw=b'Txn Date,Particulars,UTR,Amount,Dr/Cr\n01-02-2027,Cafe,R1,01.50,DR\n02-02-2027,Cafe,R1,3,DR\n05-02-2027,Salary,R2,4500,CR\n01-03-2027,Metro,R3,1.234,DR\n'
    rows=statement(client,'test.csv',blob=raw).json()['rows']
    assert [r['status'] for r in rows]==['Ready','Conflict','Excluded','Invalid']
    assert rows[0]['amount_paise']==150
    assert statement(client,'test.csv',[2],raw).status_code==400
    assert statement(client,'test.pdf',blob=b'not pdf').status_code==400

def test_canonical_preview(client):
    rows=statement(client,'exercise.csv').json()['rows']
    assert statement(client,'exercise.csv',[r['index'] for r in rows if r['status']=='Ready']).is_success
    assert summary(client)['net']==42000

def test_recurring_with_existing_demo(client):
    assert client.post('/api/demo').is_success
    assert statement(client,'bank.pdf',[0,1,3,4,6,7,8,9]).is_success
    data = summary(client)
    assert data['count']==32
    assert data['net']==1613950
    assert data['recurring'][0]['ids']==['B01','B04','B07']
    assert summary(client,'2027-03')['recurring']==data['recurring']

def test_classification():
    from backend.ledger import classify
    assert classify("Sunrise Bakery",{})[0]=="Food & dining"
    assert classify("Sunrise Bakery",{})[1].startswith("ML")
    assert classify("Sunrise Bakery",{"sunrise bakery":"Other"})==("Other","Saved rule")
    assert classify("XYZ",{})[0]=="Uncategorised"

def test_ml_account(client):
    data=client.get('/api/insights').json()
    assert not data['forecast'] and not data['outliers']
    preview=statement(client,'ml-demo.csv').json()['rows']
    assert preview[0]['source'].startswith('ML')
    assert statement(client,'ml-demo.csv',list(range(48))).is_success
    data=client.get('/api/insights').json()
    assert data['forecast']['month']=='2026-07'
    assert data['forecast']['amount']==(sum(p['amount']*i for i,p in enumerate(data['series'][-3:],1))+3)//6
    assert 'ML60' in [x['id'] for x in data['outliers']]
    assert client.get('/api/insights?month=2026-02').json()['forecast'] is None
    assert client.get('/api/insights?month=2026-08').json()['forecast'] is None
    def ask(q):
        return client.get('/api/insights',params=dict(question=q,month='2026-06'))
    assert ask('How much did I spend on food?').json()['amount']==875000
    assert ask('Spending at Sunrise Bakery').json()['count']==1
    assert ask('Largest payment').json()['matches'][0]['id']=='ML60'
    assert ask('Forecast next year').status_code==400
    client.post('/api/auth/logout')
    assert client.get('/api/insights').status_code==401
    client.post('/api/auth/signup',json={"name":"Second","email":"second@example.com","password":"long-test-password"})
    assert client.get('/api/insights').json()['count']==0
    assert ask('Gross spending').json()['count']==0

def test_query_refunds(client):
    upload(client,SAMPLE)
    assert client.get('/api/insights?question=net+spending').json()['amount']==42000
    assert client.get('/api/insights?question=total+refunds').json()['amount']==15000
