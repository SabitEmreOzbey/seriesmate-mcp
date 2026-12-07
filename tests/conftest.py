import pytest

from seriesmate_mcp.auth import AuthContext
from seriesmate_mcp.db import Catalog, init_seed
from seriesmate_mcp.prefs import Preferences
from seriesmate_mcp.tools import Tools


@pytest.fixture
def service(tmp_path):
    path = tmp_path / "seed.db"
    init_seed(path)
    return Tools(Catalog(path), Preferences(tmp_path / "prefs.db"))


@pytest.fixture
def user():
    return AuthContext("u_demo_1", frozenset({"read", "write"}))
