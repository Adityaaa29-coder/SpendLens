import sqlite3
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.migrate import migrate
from backend.auth import COOKIE

A=dict(name="First", email="first@example.com",password="test-password-123")
B=dict(A,name="Second",email="second@example.com")
@pytest.fixture
def client(tmp_path):
    with TestClient(create_app("sqlite:///"+str(tmp_path/"new.db"))) as c:
        c.headers["X-SpendLens"]="1"
        yield c

def signup(c,details=A):
    r=c.post("/api/auth/signup",json=details)
    assert r.status_code==201
    assert "httponly" in r.headers["set-cookie"].lower()
    return r.json()

def test_guest_denied(client):
    assert client.get("/api/summary").status_code==401
    assert client.get("/api/imports").status_code==401
    assert client.post("/api/demo").status_code==401
    assert client.post("/api/auth/signup",json=dict(A,password="short")).status_code==422
    del client.headers["X-SpendLens"]
    assert client.post("/api/auth/signup",json=A).status_code==403

def test_logout_and_signin(client):
    signup(client)
    token=client.cookies[COOKIE]
    assert client.post("/api/auth/signup",json=dict(A,email=A["email"].upper())).status_code==409
    assert client.post("/api/auth/logout").is_success
    assert client.get("/api/auth/me",headers={"cookie":COOKIE+"="+token}).status_code==401
    assert client.post("/api/auth/login",json=dict(A,password="wrong")).status_code==401
    assert client.post("/api/auth/login",json=A).is_success
    assert client.get("/api/auth/me").json()["name"]=="First"

def test_separate_ledgers(client):
    signup(client)
    client.post("/api/demo")
    client.put("/api/budgets/Other",json={"amount_paise":100})
    client.patch("/api/transactions/D002/category",json={"category":"Other","remember":True})
    client.post("/api/auth/logout")
    signup(client,B)
    assert client.get("/api/imports").json()==[]
    data=client.get("/api/summary?month=2027-01").json()
    assert data["count"]==0 and not data["budgets"]
    assert client.patch("/api/transactions/D002/category",json={"category":"Shopping"}).status_code==404
    assert client.post("/api/demo",headers={"X-Account":"1"}).status_code==401
    assert client.post("/api/demo").json()["inserted"]==24
    rows=client.get("/api/summary").json()["transactions"]
    assert next(r for r in rows if r["id"]=="D002")["category"]=="Food & dining"
    client.post("/api/auth/logout")
    client.post("/api/auth/login",json=A)
    data=client.get("/api/summary?month=2027-01").json()
    assert data["budgets"][0]["limit"]==100
    assert next(r for r in data["transactions"] if r["id"]=="D002")["category"]=="Other"

def test_migration(client,tmp_path):
    signup(client)
    path=tmp_path/"old.db"
    old=sqlite3.connect(path)
    old.executescript("""
    CREATE TABLE transactions(id,date,merchant,merchant_key,type,amount_paise,original_id,category);
    INSERT INTO transactions VALUES ('T1','2027-01-04','Cafe','cafe','debit',45000,NULL,'Other');
    CREATE TABLE merchant_rules(merchant_key,category);
    INSERT INTO merchant_rules VALUES ('cafe','Other');
    CREATE TABLE budgets(category,amount_paise);
    INSERT INTO budgets VALUES ('Other',12000);
    CREATE TABLE import_runs(filename,created_at,report);
    INSERT INTO import_runs VALUES ('old.csv','2027-01-04 10:00:00','{}');
    """)
    old.close()
    original=path.read_bytes()
    args=path,tmp_path/"new.db",A["email"],A["password"]
    assert sum(migrate(*args).values())==4
    assert client.get("/api/summary").json()["gross"]==45000
    assert client.get("/api/imports").json()[0]["filename"]=="old.csv"
    with pytest.raises(ValueError):
        migrate(*args)
    assert original==path.read_bytes()
