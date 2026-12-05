"""Authentication dependencies based on Supabase Auth access tokens."""

import logging
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..config.database import db

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


async def optional_authenticated_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[str]:
    if credentials is None:
        return None
    try:
        return await db.authenticate_access_token(credentials.credentials)
    except Exception as exc:
        logger.info("Rejected invalid Supabase access token (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def authenticated_user(
    user_id: Optional[str] = Depends(optional_authenticated_user),
) -> str:
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to manage tools.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id
