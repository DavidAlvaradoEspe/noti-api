from uuid import UUID

import jwt
from pydantic import BaseModel, ValidationError


class _TokenPayload(BaseModel):
    sub: str
    exp: int


class JwtTokenVerifier:
    def __init__(
        self,
        secret_key: str,
        algorithm: str,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm

    def verify(self, token: str) -> UUID | None:
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "sub"]},
            )
            token_data = _TokenPayload.model_validate(payload)
            return UUID(token_data.sub)
        except (
            jwt.InvalidTokenError,
            ValidationError,
            ValueError,
            TypeError,
        ):
            return None
