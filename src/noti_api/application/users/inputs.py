from dataclasses import dataclass, field


@dataclass
class UpdateUserInput:
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    phone_number: str | None = None


@dataclass
class RegisterUserInput:
    username: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    password: str = field(repr=False)
    is_active: bool = True


@dataclass
class NewUserData:
    username: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    password_hash: str = field(repr=False)
    is_active: bool = True
