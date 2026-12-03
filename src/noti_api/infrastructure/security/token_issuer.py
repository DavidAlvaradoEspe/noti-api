from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt


class JwtTokenIssuer:
    def __init__(
        self,
        secret_key: str,
        algorithm: str,
        expire_minutes: int,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._expire_minutes = expire_minutes

    def issue(self, user_id: UUID) -> str:
        expires_at = datetime.now(UTC) + timedelta(
            minutes=self._expire_minutes,
        )

        return jwt.encode(
            {
                "sub": str(user_id),
                "exp": expires_at,
            },
            self._secret_key,
            algorithm=self._algorithm,
        )
