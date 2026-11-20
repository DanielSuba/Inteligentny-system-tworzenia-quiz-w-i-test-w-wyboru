import pytest
from pydantic import ValidationError

from app.config import Settings

GOOD = "x" * 40
MASTER = "a2V5LWtsdWN6LWdsb3duZS0zMi1iYWp0eS1kby10ZXN0dQ=="


# w prod aplikacja nie startuje z domyslnym albo krotkim SECRET_KEY ani bez MASTER_KEY
@pytest.mark.parametrize(
    "secret,master",
    [("zmien-mnie", MASTER), ("krotki", MASTER), (GOOD, "")],
)
def test_prod_refuses_bad_secrets(secret, master):
    with pytest.raises(ValidationError, match="APP_ENV=prod"):
        Settings(app_env="prod", secret_key=secret, master_key=master, _env_file=None)


def test_prod_with_good_secrets_starts():
    s = Settings(app_env="prod", secret_key=GOOD, master_key=MASTER, _env_file=None)
    assert s.isProd and s.secretProblems() == []


def test_dev_only_warns(caplog):
    s = Settings(app_env="dev", secret_key="zmien-mnie", master_key="", _env_file=None)
    assert len(s.secretProblems()) == 2
    assert "w prod aplikacja nie wystartuje" in caplog.text
