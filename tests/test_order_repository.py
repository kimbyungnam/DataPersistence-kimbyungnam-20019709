import pytest

from domain.models import OrderStatus
from storage.db import connect_db
from storage.exceptions import NotFoundError
from storage.order_repository import OrderRepository
from storage.sample_repository import SampleRepository


@pytest.fixture
def repos(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    sample_repo = SampleRepository(conn)
    order_repo = OrderRepository(conn)
    sample_repo.create("S1", "Widget", 10, 0.9)
    yield sample_repo, order_repo
    conn.close()


def test_create_and_get_by_id(repos):
    _, order_repo = repos
    created = order_repo.create("S1", "Acme", 3)
    assert created.sample_id == "S1"
    assert created.status == OrderStatus.RESERVED

    fetched = order_repo.get_by_id(created.order_id)
    assert fetched == created


def test_get_by_id_missing_raises_not_found(repos):
    _, order_repo = repos
    with pytest.raises(NotFoundError):
        order_repo.get_by_id(9999)


def test_list_by_status(repos):
    _, order_repo = repos
    order1 = order_repo.create("S1", "Acme", 3)
    order_repo.create("S1", "Beta", 5)
    order_repo.update_status(order1.order_id, OrderStatus.CONFIRMED)

    reserved = order_repo.list_by_status(OrderStatus.RESERVED)
    confirmed = order_repo.list_by_status(OrderStatus.CONFIRMED)
    assert [o.customer_name for o in reserved] == ["Beta"]
    assert [o.customer_name for o in confirmed] == ["Acme"]


def test_sum_quantity_by_status(repos):
    _, order_repo = repos
    order1 = order_repo.create("S1", "Acme", 3)
    order2 = order_repo.create("S1", "Beta", 5)
    order_repo.update_status(order1.order_id, OrderStatus.CONFIRMED)
    order_repo.update_status(order2.order_id, OrderStatus.CONFIRMED)

    total = order_repo.sum_quantity_by_status("S1", OrderStatus.CONFIRMED)
    assert total == 8


def test_sum_quantity_by_status_with_no_matches_is_zero(repos):
    _, order_repo = repos
    assert order_repo.sum_quantity_by_status("S1", OrderStatus.CONFIRMED) == 0
