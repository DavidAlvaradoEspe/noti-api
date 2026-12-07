from pwdlib import PasswordHash


class PwdlibPasswordHasher:
    _hasher = PasswordHash.recommended()
    _dummy_hash = _hasher.hash("dummy login verification")

    def verify_dummy(self, plain_password: str) -> None:
        self._hasher.verify(plain_password, self._dummy_hash)

    def hash(self, plain_password: str) -> str:
        return self._hasher.hash(plain_password)

    def verify(
        self,
        plain_password: str,
        hashed_password: str,
    ) -> bool:
        return self._hasher.verify(
            plain_password,
            hashed_password,
        )
