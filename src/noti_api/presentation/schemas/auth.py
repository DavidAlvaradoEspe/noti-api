from pydantic import BaseModel, Field

from noti_api.application.auth.password_policy import MAX_PASSWORD_LENGTH


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PasswordCheckRequest(BaseModel):
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class PasswordCheckResponse(BaseModel):
    compromised: bool
