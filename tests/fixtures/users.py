import pytest

from noti_api.application.users.inputs import NewUserData
from tests.factories.users import make_new_user_data


@pytest.fixture
def new_user_data() -> NewUserData:
    return make_new_user_data()
