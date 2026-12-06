
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException
from passlib.context import CryptContext
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Utilisateur
from app.schemas import UtilisateurCreate, UtilisateurRead, Token


router = APIRouter(tags=["auth"])

pwd = CryptContext(schemes=["bcrypt"])

SECRET = os.environ["JWT_SECRET"]

if len(SECRET) < 32:
    raise RuntimeError("JWT_SECRET doit contenir au moins 32 caractères")


def creer_token(user: Utilisateur) -> str:
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=8),
    }

    return jwt.encode(payload, SECRET, algorithm="HS256")


@router.post("/register", response_model=UtilisateurRead, status_code=201)
async def register(data: UtilisateurCreate):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Utilisateur).where(Utilisateur.email == data.email)
        )

        if result.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Email déjà utilisé")

        utilisateur = Utilisateur(
            email=data.email,
            mot_de_passe_hache=pwd.hash(data.mot_de_passe),
            role="client",
        )

        session.add(utilisateur)
        await session.commit()
        await session.refresh(utilisateur)

        return utilisateur


@router.post("/token", response_model=Token)
async def connexion(data: UtilisateurCreate):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Utilisateur).where(Utilisateur.email == data.email)
        )

        utilisateur = result.scalar_one_or_none()

        if not utilisateur or not pwd.verify(
            data.mot_de_passe,
            utilisateur.mot_de_passe_hache,
        ):
            raise HTTPException(
                status_code=401,
                detail="Email ou mot de passe incorrect",
            )

        return Token(
            access_token=creer_token(utilisateur),
            token_type="bearer",
        )
