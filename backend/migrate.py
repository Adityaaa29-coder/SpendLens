"""Explicit, read-only import from a v1 SQLite file to a new empty account."""
from pathlib import Path
from getpass import getpass
import sqlite3
import sys
from .auth import hasher

TABLES = {
    "transactions": "id,date,merchant,merchant_key,type,amount_paise,original_id,category",
    "merchant_rules": "merchant_key,category",
    "budgets": "category,amount_paise",
    "import_runs": "filename,created_at,report",
}

def migrate(source, target, email, password):
    source, target = Path(source).resolve(strict=True), Path(target).resolve(strict=True)
    if source.samefile(target):
        raise ValueError("Choose a separate v1 file.")
    old = sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)
    new = sqlite3.connect(target.as_uri()+"?mode=rw",uri=True)
    try:
        with new:
            new.execute("BEGIN IMMEDIATE")
            user = new.execute("SELECT id,password_hash FROM accounts WHERE email=?", (email.lower().strip(),)).fetchone()
            if not user or not hasher.verify(user[1],password):
                raise ValueError("Account verification failed")
            old.execute("BEGIN")
            counts={}
            for table, columns in TABLES.items():
                if new.execute(f"SELECT 1 FROM v2_{table} WHERE owner=?", (user[0],)).fetchone():
                    raise ValueError("Use an empty account. No changes saved.")
                rows=old.execute(f"SELECT {columns} FROM {table}")
                marks=",".join("?" for _ in columns.split(","))
                counts[table]=new.executemany(f"INSERT INTO v2_{table} (owner,{columns}) VALUES (?,{marks})",
                                              ((user[0],*row) for row in rows)).rowcount
            return counts
    finally:
        old.close()
        new.close()

if __name__=="__main__":
    try:
        print(migrate(input("Path to old spendlens.db: ").strip().strip('"'),
                      Path(__file__).resolve().parents[1]/"data"/"spendlens.db",
                      input("Destination account email: "),getpass("Destination password: ")))
    except Exception as e:
        sys.exit(f"Migration stopped: {e}")
