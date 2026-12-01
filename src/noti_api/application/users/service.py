from uuid import UUID
from noti_api.application.users.inputs import NewUserData, RegisterUserInput
from noti_api.application.users.errors import EmailAlreadyExistsError, UsernameAlreadyExistsError, InvalidCredentialsError, InvalidTokenError, UserNotFoundError, InactiveUserError, PhoneNumberAlreadyExistsError
from noti_api.application.users.inputs import UpdateUserInput
from noti_api.application.users.results import PublicUserResult, PrivateUserResult
from collections.abc import Callable
from noti_api.application.unit_of_work import UnitOfWork
from noti_api.application.security.password_hasher import PasswordHasher
from noti_api.application.security.token_issuer import TokenIssuer
from noti_api.application.security.token_verifier import TokenVerifier

class UserService:
    def __init__(
            self,
            uow_factory: Callable[[], UnitOfWork],
            password_hasher: PasswordHasher,
            token_issuer: TokenIssuer,
            token_verifier: TokenVerifier,
    ) -> None:
        self.uow_factory = uow_factory
        self.password_hasher = password_hasher
        self.token_issuer = token_issuer
        self.token_verifier = token_verifier

    async def get_user(
            self,
            user_id: UUID
    ) -> PublicUserResult | None:
        async with self.uow_factory() as work:
            return await work.users.get_user(user_id=user_id)

    async def update_user(
            self,
            user_id: UUID,
            user_update: UpdateUserInput

    ) -> PrivateUserResult | None:
        async with self.uow_factory() as work:
            if await work.users.get_private_by_id(user_id) is None:
                return None

            if user_update.username is not None:
                if await work.users.username_exists(
                    user_update.username,
                    exclude_user_id=user_id,
                ):
                    raise UsernameAlreadyExistsError()

            if user_update.phone_number is not None:
                if await work.users.phone_number_exists(
                    user_update.phone_number,
                    exclude_user_id=user_id,
                ):
                    raise PhoneNumberAlreadyExistsError()

            user = await work.users.update_user(user_id=user_id,user_update=user_update)
            if user is not None:
                await work.commit()
            return user

    async def deactivate_user(
            self,
            user_id: UUID,

    ) -> bool:
        async with self.uow_factory() as work:
            success = await work.users.deactivate_user(user_id=user_id)
            if success:
                await work.commit()
            return success

    async def register_user(
            self,
            data: RegisterUserInput,
    ) -> PrivateUserResult:
        async with self.uow_factory() as work:
            if await work.users.username_exists(data.username):
                raise UsernameAlreadyExistsError()

            email = data.email.lower()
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
