import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.core.phone import normalise_phone
from app.models.user import Role

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Phone = Annotated[str, Field(max_length=32), AfterValidator(normalise_phone)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class RegisterIn(BaseModel):
    """Public sign-up always creates a business owner. A role sent here is rejected."""

    model_config = ConfigDict(extra="forbid")

    name: Name
    email: Email
    phone: Phone
    password: str = Field(min_length=10, max_length=128)


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=100)
    password: str = Field(min_length=10, max_length=128)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    phone: str
    role: Role
