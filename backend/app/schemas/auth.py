from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=254)
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.lower()
        if len(normalized.encode("utf-16-le")) > 508:
            raise ValueError("email is too long")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_password_unicode(cls, value: SecretStr) -> SecretStr:
        try:
            value.get_secret_value().encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("invalid Unicode in password") from error
        return value


class RegisterRequest(LoginRequest):
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("display_name", mode="before")
    @classmethod
    def trim_display_name(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            try:
                encoded = value.encode("utf-16-le")
            except UnicodeEncodeError as error:
                raise ValueError("invalid Unicode in display name") from error
            if len(encoded) > 160:
                raise ValueError("display name is too long")
        return value


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: Literal["user", "admin"]
    created_at: AwareDatetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class ErrorDetails(BaseModel):
    code: str
    message: str
    fields: dict[str, str] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetails
