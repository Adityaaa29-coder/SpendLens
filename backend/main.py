from contextlib import asynccontextmanager
from pathlib import Path
from datetime import date
import csv
import json
import os
import re
from .statements import preview, export_selected, recurring
from fastapi import Form, FastAPI, File, UploadFile, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker, Session
from .auth import install_auth
from .models import Base, Transaction, Budget, ImportRun
from .ledger import CATEGORIES, import_csv, ledger_rows, spending_summary, set_category, MAX_AMOUNT

ROOT = Path(__file__).resolve().parents[1]
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "data" / "spendlens.db"))
if DATABASE_URL.startswith(("postgres://","postgresql://")):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL.split("://",1)[1]

def create_app(database_url=DATABASE_URL):
    sqlite = database_url.startswith("sqlite")
    opts = {"connect_args": {"check_same_thread": False}} if sqlite else {}
    if database_url in ("sqlite://", "sqlite:///:memory:"):
        from sqlalchemy.pool import StaticPool
        opts["poolclass"] = StaticPool
    engine = create_engine(database_url, **opts)
    SessionLocal = sessionmaker(bind=engine)
    @asynccontextmanager
    async def lifespan(app):
        Base.metadata.create_all(engine)
        yield
        engine.dispose()
    app = FastAPI(title="SpendLens API", version="4.0.0", lifespan=lifespan)
    identity = install_auth(app, SessionLocal)
    def db(uid: int = Depends(identity)):
        with SessionLocal() as session:
            session.info["uid"] = uid
            yield session

    def save_import(session, content, filename):
        try:
            # Serialize concurrent imports so uniqueness/conflict decisions are atomic.
            if sqlite:
                session.execute(text("BEGIN IMMEDIATE"))
            else:
                session.execute(text("LOCK TABLE v2_transactions IN SHARE ROW EXCLUSIVE MODE"))
            report = import_csv(session, content, filename)
            session.commit()
            return report
        except (ValueError, csv.Error) as e:
            session.rollback()
            raise HTTPException(400, str(e))
        except (IntegrityError, OperationalError):
            session.rollback()
            raise HTTPException(409, "Import was not saved. Retry the upload.")

    @app.get("/api/health")
    def health():
        return {"status":"ok"}

    @app.get("/api/summary")
    def summary(month: str | None = None, session: Session = Depends(db)):
        if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise HTTPException(400, "Use YYYY-MM for month.")
        rows = ledger_rows(session)
        budgets = {b.category: b.amount_paise for b in session.scalars(select(Budget).where(Budget.owner == session.info["uid"]))}
        return {"recurring":recurring(rows,month), **spending_summary(rows, month, budgets), "months": sorted({r["date"][:7] for r in rows}, reverse=True), "category_options": CATEGORIES}

    @app.get("/api/insights")
    def insights(month: str | None = None, question: str | None = None, session: Session = Depends(db)):
        from .intelligence import analyze, ask
        if month and (not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month) or month.startswith("0000")):
            raise HTTPException(400, "Use YYYY-MM for month.")
        rows=ledger_rows(session)
        if question is None:
            return analyze(rows,month)
        try:
            return ask(rows,question,month)
        except ValueError as exc:
            raise HTTPException(400,str(exc))

    @app.get("/api/ml-demo")
    def ml_sample():
        return FileResponse(ROOT/"data"/"ml-demo.csv",filename="ml-demo.csv")

    @app.post("/api/statements/{action}")
    def statements(action: str, file: UploadFile = File(...), selected: str = Form("[]"), session: Session = Depends(db)):
        if action not in ("preview","confirm"):
            raise HTTPException(404,"Unknown action")
        payload=file.file.read(2_000_001)
        if len(payload)>2_000_000:
            raise HTTPException(413,"Maximum statement size is 2 MB.")
        filename=file.filename or "statement.csv"
        try:
            rows=preview(session,payload,filename)
            if action=="preview":
                return {"rows":rows}
            indices=json.loads(selected)
            if not isinstance(indices,list) or not all(type(i) is int for i in indices):
                raise ValueError("Invalid selection")
            normalized=export_selected(rows,set(indices))
            session.rollback()
            return save_import(session,normalized,filename)
        except (ValueError,csv.Error) as exc:
            raise HTTPException(400,str(exc))

    @app.post("/api/import")
    async def upload(file: UploadFile = File(...), session: Session = Depends(db)):
        payload = await file.read(2_000_001)
        if len(payload) > 2_000_000:
            raise HTTPException(413, "CSV exceeds 2 MB")
        try:
            content = payload.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(400, "Use a UTF-8 CSV")
        return save_import(session, content, file.filename or "upload.csv")

    @app.post("/api/demo")
    def demo(session: Session = Depends(db)):
        return save_import(session, (ROOT / "data" / "demo.csv").read_text(), "demo.csv")

    @app.get("/api/imports")
    def imports(session: Session = Depends(db)):
        return [{"id": i.id, "filename": i.filename, "created_at": i.created_at.isoformat(), **json.loads(i.report)}
                for i in session.scalars(select(ImportRun).where(ImportRun.owner == session.info["uid"]).order_by(ImportRun.id.desc()).limit(20))]

    class CategoryInput(BaseModel):
        category: str
        remember: bool = False

    @app.patch("/api/transactions/{transaction_id:path}/category")
    def update_category(transaction_id: str, payload: CategoryInput, session: Session = Depends(db)):
        if payload.category not in CATEGORIES:
            raise HTTPException(400, "Unknown category")
        try:
            set_category(session, transaction_id, payload.category, payload.remember)
            session.commit()
        except LookupError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    class BudgetInput(BaseModel):
        amount_paise: int = Field(gt=0, le=MAX_AMOUNT, strict=True)

    @app.put("/api/budgets/{category:path}")
    def save_budget(category: str, payload: BudgetInput, session: Session = Depends(db)):
        if category not in CATEGORIES:
            raise HTTPException(400, "Unknown category")
        b = session.get(Budget, (session.info["uid"], category))
        if b:
            b.amount_paise = payload.amount_paise
        else:
            session.add(Budget(owner=session.info["uid"], category=category, amount_paise=payload.amount_paise))
        session.commit()
        return {"ok":True}

    @app.delete("/api/budgets/{category:path}")
    def delete_budget(category: str, session: Session = Depends(db)):
        b = session.get(Budget, (session.info["uid"], category))
        if b:
            session.delete(b)
            session.commit()
        return {"ok":True}

    @app.get("/api/sample")
    def sample():
        return FileResponse(ROOT / "data" / "exercise.csv", media_type="text/csv", filename="spendlens-sample.csv")

    dist = ROOT / "frontend" / "dist"
    if (dist / "assets").is_dir() and (dist / "index.html").is_file():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(dist / "index.html")
    else:
        @app.get("/", include_in_schema=False)
        def index():
            return {"message":"Build frontend with npm install && npm run build, or run Vite separately.", "api_docs":"/docs"}
    return app

app = create_app()
