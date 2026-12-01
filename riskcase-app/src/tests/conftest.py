# src/tests/conftest.py
import pytest

from src.lib.data_store import load_all


@pytest.fixture(scope="session")
def store():
    return load_all("data")
