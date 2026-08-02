from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import LoginRequest, QuotaOut, SignupRequest, TokenResponse, UserOut
from app.security import create_access_token, hash_password, verify_password
from app.services.quota import quota_snapshot
from app.services.signup_guard import (
    check_invite_code,
    check_signup_rate,
    client_ip,
    record_signup_attempt,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    check_invite_code(payload.invite_code)
    check_signup_rate(db, ip)

    email = payload.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That email is already registered")

    record_signup_attempt(db, ip)
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/quota", response_model=QuotaOut)
def quota(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return quota_snapshot(db, user.id)
