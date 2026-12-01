import uuid

from sqlalchemy import Boolean, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from noti_api.core.security import hash_password, verify_password
from noti_api.database.base import Base
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from noti_api.models.notification import Notification


class User(Base):
    __tablename__ = "user"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid7)
    username: Mapped[str] = mapped_column(String(100), unique=True)
    first_name: Mapped[str] = mapped_column(String(255))
    last_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    _password_hash: Mapped[str] = mapped_column("password_hash",String(255))
    phone_number: Mapped[str] = mapped_column(String(255), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean)
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="created_by",
        cascade="all, delete-orphan"
    )

    @property
    def password_hash(self) -> str:
        return self._password_hash

    def set_password(self, plain_password: str) -> None:
        self._password_hash = hash_password(plain_password)

    def verify_password(self, plain_password: str) -> bool:
        return verify_password(plain_password, self._password_hash)

    def deactivate(self) -> None:
        if not self.is_active:
            raise ValueError("User is already deactivated")
        self.is_active = False