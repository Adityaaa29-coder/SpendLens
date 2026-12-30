"""Database schema. Store money in integer paise, never binary floats."""
from sqlalchemy import String, Integer, BigInteger, Text, Date, DateTime, ForeignKey, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

class Transaction(Base):
    __tablename__ = "v2_transactions"
    owner: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, primary_key=True)
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    date: Mapped[object] = mapped_column(Date, index=True)
    merchant: Mapped[str] = mapped_column(String(160))
    merchant_key: Mapped[str] = mapped_column(String(160), index=True)
    type: Mapped[str] = mapped_column(String(10))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    original_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(40), default="Uncategorised")

class MerchantRule(Base):
    __tablename__ = "v2_merchant_rules"
    owner: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, primary_key=True)
    merchant_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    category: Mapped[str] = mapped_column(String(40))

class Budget(Base):
    __tablename__ = "v2_budgets"
    owner: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, primary_key=True)
    category: Mapped[str] = mapped_column(String(40), primary_key=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger)

class ImportRun(Base):
    __tablename__ = "v2_import_runs"
    owner: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True, primary_key=False)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[object] = mapped_column(DateTime, server_default=func.now())
    report: Mapped[str] = mapped_column(Text)

class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    password_hash: Mapped[str] = mapped_column(Text)

class Login(Base):
    __tablename__ = "logins"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    expires: Mapped[int] = mapped_column(BigInteger)
