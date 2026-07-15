import pytest

from storage.db import connect_db
from storage.exceptions import NotFoundError
from storage.sample_repository import SampleRepository


@pytest.fixture
def repo(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    yield SampleRepository(conn)
    conn.close()


def test_create_and_get_by_id(repo):
    created = repo.create("S1", "Widget", 10, 0.9)
    assert created.sample_id == "S1"
    assert created.stock_quantity == 0

    fetched = repo.get_by_id("S1")
    assert fetched == created


def test_get_by_id_missing_raises_not_found(repo):
    with pytest.raises(NotFoundError):
        repo.get_by_id("does-not-exist")


def test_exists(repo):
    assert repo.exists("S1") is False
    repo.create("S1", "Widget", 10, 0.9)
    assert repo.exists("S1") is True


def test_list_all(repo):
    repo.create("S1", "Widget", 10, 0.9)
    repo.create("S2", "Gadget", 20, 0.8)
    samples = repo.list_all()
    assert [s.sample_id for s in samples] == ["S1", "S2"]


def test_increment_and_decrement_stock(repo):
    repo.create("S1", "Widget", 10, 0.9)
    repo.increment_stock("S1", 5)
    assert repo.get_by_id("S1").stock_quantity == 5
    repo.decrement_stock("S1", 2)
    assert repo.get_by_id("S1").stock_quantity == 3
