from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.models.common import MongoModel
from app.models.user import UserRead, UserRole

TokenType = Literal["bearer"]


class RegisterRequest(MongoModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = "member"
    team_id: str | None = Field(default=None, alias="teamId")


class LoginRequest(MongoModel):
    email: EmailStr
    password: str


class TokenResponse(MongoModel):
    access_token: str = Field(alias="accessToken")
    refresh_token: str = Field(alias="refreshToken")
    token_type: TokenType = Field(default="bearer", alias="tokenType")
    user: UserRead


class RefreshRequest(MongoModel):
    refresh_token: str | None = Field(default=None, alias="refreshToken")


class MeResponse(MongoModel):
    user: UserRead
