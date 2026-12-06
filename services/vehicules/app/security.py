
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


SECRET = os.environ["JWT_SECRET"]

if len(SECRET) < 32:
    raise RuntimeError("JWT_SECRET doit contenir au moins 32 caractères")

bearer = HTTPBearer(auto_error=False)


def utilisateur_courant(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    if creds is None:
        raise HTTPException(
            status_code=401,
            detail="Jeton requis",
        )

    try:
        return jwt.decode(
            creds.credentials,
            SECRET,
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Jeton expiré",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Jeton invalide",
        )


def exiger_role(role: str):
    def _verifier(
        user: dict = Depends(utilisateur_courant),
    ) -> dict:
        if user.get("role") != role:
            raise HTTPException(
                status_code=403,
                detail="Accès interdit",
            )

        return user

    return _verifier
