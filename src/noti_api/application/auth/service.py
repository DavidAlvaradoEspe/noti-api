from collections.abc import Callable
from uuid import UUID

from noti_api.application.auth.errors import (
    CompromisedPasswordError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidTokenError,
)
from noti_api.application.auth.inputs import RegisterUserInput
from noti_api.application.auth.password_policy import validate_password_policy
from noti_api.application.security.compromised_password_checker import (
    CompromisedPasswordChecker,
)
from noti_api.application.security.password_hasher import PasswordHasher
from noti_api.application.security.token_issuer import TokenIssuer
from noti_api.application.security.token_verifier import TokenVerifier
from noti_api.application.unit_of_work import UnitOfWork
from noti_api.application.users.errors import (
    EmailAlreadyExistsError,
    PhoneNumberAlreadyExistsError,
    UsernameAlreadyExistsError,
    UserNotFoundError,
)
from noti_api.application.users.inputs import NewUserData
from noti_api.application.users.results import PrivateUserResult


class AuthService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        password_hasher: PasswordHasher,
        token_issuer: TokenIssuer,
        token_verifier: TokenVerifier,
        password_checker: CompromisedPasswordChecker,
    ) -> None:
        self.uow_factory = uow_factory
        self.password_hasher = password_hasher
        self.token_issuer = token_issuer
        self.token_verifier = token_verifier
        self.password_checker = password_checker

    async def register_user(
        self,
        data: RegisterUserInput,
    ) -> PrivateUserResult:
        email = data.email.lower()
        validate_password_policy(
            data.password,
            username=data.username,
            email=email,
        )
        if await self.password_checker.is_compromised(data.password):
            raise CompromisedPasswordError()

        async with self.uow_factory() as work:
            if await work.users.username_exists(data.username):
                raise UsernameAlreadyExistsError()

            if await work.users.email_exists(email):
                raise EmailAlreadyExistsError()

            if await work.users.phone_number_exists(data.phone_number):
                raise PhoneNumberAlreadyExistsError()

            hashed_password = self.password_hasher.hash(data.password)

            new_user = NewUserData(
                username=data.username,
                first_name=data.first_name,
                last_name=data.last_name,
                email=email,
                phone_number=data.phone_number,
                password_hash=hashed_password,
                is_active=data.is_active,
            )

            result = await work.users.create_user(new_user)
            await work.commit()
            return result

    async def authenticate_user(
        self,
        email: str,
        password: str,
    ) -> UUID:
        async with self.uow_factory() as work:
            credentials = await work.users.get_credentials_by_email(
                email=email,
            )

            if credentials is None:
                raise InvalidCredentialsError()

            valid = self.password_hasher.verify(
                plain_password=password,
                hashed_password=credentials.password_hash,
            )
            if not valid:
                raise InvalidCredentialsError()

            if not credentials.is_active:
                raise InactiveUserError()

            return credentials.id

    async def login(
        self,
        email: str,
        password: str,
    ) -> str:
        user_id = await self.authenticate_user(
            email=email,
            password=password,
        )
        return self.token_issuer.issue(user_id)

    async def get_user_from_token(
        self,
        token: str,
    ) -> PrivateUserResult:
        user_id = self.token_verifier.verify(token)
        if user_id is None:
            raise InvalidTokenError()

        async with self.uow_factory() as work:
            user = await work.users.get_private_by_id(user_id)

            if user is None:
                raise UserNotFoundError()

            if not user.is_active:
                raise InactiveUserError()

            return user
