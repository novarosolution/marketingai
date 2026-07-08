from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field

from app.models.common import MongoModel, ObjectIdStr, utc_now

UserRole = Literal["founder", "manager", "member", "client"]


class UserBase(MongoModel):
    name: str
    email: EmailStr
    role: UserRole
    team_id: ObjectIdStr = Field(alias="teamId")


class UserCreate(UserBase):
    password: str


class UserUpdate(MongoModel):
    name: str | None = None
    email: EmailStr | None = None
    role: UserRole | None = None
    password: str | None = None


class UserRead(UserBase):
    id: ObjectIdStr = Field(alias="_id")
    created_at: datetime = Field(alias="createdAt", default_factory=utc_now)
    client_id: str | None = Field(default=None, alias="clientId")
    user_type: str = Field(default="agency", alias="userType")


class UserInDB(UserRead):
    password_hash: str = Field(alias="passwordHash")
