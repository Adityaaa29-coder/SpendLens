"""One server-revocable login per browser session."""
import os
import re
import secrets
import time
from collections import defaultdict, deque
from threading import Lock

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Request, Response, HTTPException, Depends
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from pydantic import BaseModel, Field
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from .models import Account, Login

COOKIE = "spendlens_session"
TTL = 8 * 3600
hasher = PasswordHasher()

class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

class Registration(Credentials):
    name: str = Field(max_length=60)
    password: str = Field(min_length=12, max_length=128)

def profile(user):
    return {"id": user.id, "name": user.name, "email": user.email}

def install_auth(app, sessions):
    key = os.getenv("SPENDLENS_SECRET") or secrets.token_urlsafe(48)
    if len(key.encode()) < 32:
        raise RuntimeError("Use a signing secret of at least 32 bytes.")
    dummy = hasher.hash(secrets.token_urlsafe(32))
    attempts = defaultdict(deque)
    lock = Lock()

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        if request.url.path.startswith("/api/auth/"):
            return JSONResponse({"detail":"Check the email, name and password length."},status_code=422)
        return await request_validation_exception_handler(request,exc)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            if request.method not in ("HEAD", "GET", "OPTIONS"):
                # Require a non-simple request. No cross-origin CORS grants.
                if request.headers.get("X-SpendLens") != "1" or request.headers.get("sec-fetch-site") == "cross-site":
                    return JSONResponse({"detail":"Missing same-origin request header"}, status_code=403)
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        return await call_next(request)

    def throttle(request: Request):
        with lock:
            q = attempts[request.client.host if request.client else "unknown"]
            now = time.monotonic()
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= 15:
                raise HTTPException(429, "Too many attempts. Try again in a minute.")
            q.append(now)

    def issue(db, user, response):
        now = int(time.time())
        sid = secrets.token_hex(24)
        db.execute(delete(Login).where(Login.expires <= now))
        db.add(Login(id=sid, owner=user.id, expires=now+TTL))
        token = jwt.encode({"sub":str(user.id),"jti":sid,"iat":now,"exp":now+TTL,
                            "iss":"spendlens","aud":"dashboard"},key,algorithm="HS256")
        result = profile(user)
        db.commit()
        response.set_cookie(COOKIE, token, httponly=True, samesite="strict",
                            secure=os.getenv("SPENDLENS_HTTPS")=="1", max_age=TTL, path="/api")
        return result

    def identity(request: Request):
        try:
            payload = jwt.decode(request.cookies.get(COOKIE,""),key,algorithms=["HS256"],
                issuer="spendlens",audience="dashboard",options={"require":["sub","exp","iat","jti"]})
        except jwt.InvalidTokenError:
            raise HTTPException(401,"Please sign in again.")
        with sessions() as db:
            login = db.get(Login,payload["jti"])
            if not login or str(login.owner)!=payload["sub"] or login.expires<=time.time():
                raise HTTPException(401,"Session expired. Please sign in.")
            if request.headers.get("X-Account", str(login.owner)) != str(login.owner):
                raise HTTPException(401, "Account changed. Refresh the page.")
            request.state.sid = login.id
            return login.owner

    @app.post("/api/auth/signup",dependencies=[Depends(throttle)],status_code=201)
    def signup(body:Registration,response:Response):
        email = body.email.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email) or not body.name.strip() or not body.password.strip():
            raise HTTPException(400,"Enter your name, a valid email and a password.")
        with sessions() as db:
            user = Account(email=email,name=body.name.strip(),password_hash=hasher.hash(body.password))
            db.add(user)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                raise HTTPException(409,"Email already registered. Sign in instead.")
            return issue(db,user,response)

    @app.post("/api/auth/login",dependencies=[Depends(throttle)])
    def login(body:Credentials,response:Response):
        with sessions() as db:
            user=db.scalar(select(Account).where(Account.email==body.email.strip().lower()))
            try:
                hasher.verify(user.password_hash if user else dummy,body.password)
            except VerificationError:
                raise HTTPException(401,"Incorrect email or password.")
            if not user:
                raise HTTPException(401,"Incorrect email or password.")
            return issue(db,user,response)

    @app.get("/api/auth/me")
    def me(uid:int=Depends(identity)):
        with sessions() as db:
            return profile(db.get(Account,uid))

    @app.post("/api/auth/logout")
    def logout(request:Request,response:Response,uid:int=Depends(identity)):
        with sessions() as db:
            db.execute(delete(Login).where(Login.id==request.state.sid,Login.owner==uid))
            db.commit()
        response.delete_cookie(COOKIE,path="/api")
        return {"ok":True}
    return identity
