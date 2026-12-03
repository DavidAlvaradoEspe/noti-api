from dataclasses import dataclass, field


@dataclass
class RegisterUserInput:
    username: str
    first_name: str
    last_name: str
    email: str
    phone_number: str
    password: str = field(repr=False)
    is_active: bool = True
