import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

ClientType = Literal["web", "mobile"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    # Accepts an email address OR a directory username (field name kept for
    # contract stability — renaming breaks the generated hooks).
    email: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=128)
    client: ClientType = "web"


class RefreshRequest(BaseModel):
    # Web sends nothing (cookie); mobile sends the token in the body.
    refresh_token: str | None = None
    client: ClientType = "web"


class TokenPair(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 — OAuth2 token kind, not a secret
    # Present only for mobile clients — web gets the refresh token as an HttpOnly cookie.
    refresh_token: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_agent: str
    ip_address: str
    created_at: datetime
    last_used_at: datetime | None
    expires_at: datetime
    is_current: bool = False
