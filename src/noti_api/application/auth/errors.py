class InvalidCredentialsError(Exception):
    pass


class InvalidTokenError(Exception):
    pass


class InactiveUserError(Exception):
    pass


class WeakPasswordError(Exception):
    pass
