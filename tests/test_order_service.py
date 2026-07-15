import threading

import pytest

from domain.models import OrderStatus
from services.exceptions import DomainError
from services.order_service import OrderService
from storage.db import connect_db
from storage.exceptions import NotFoundError
from storage.order_repository import OrderRepository
from storage.sample_repository import SampleRepository


@pytest.fixture
def setup(tmp_path):
    db_path = tmp_path / "test.db"
    conn = connect_db(db_path)
    sample_repo = SampleRepository(conn)
    order_repo = OrderRepository(conn)
    lock = threading.Lock()
    service = OrderService(order_repo, sample_repo, lock)
    sample_repo.create("S1", "Widget", 10, 0.9)
    sample_repo.increment_stock("S1", 5)
    conn.commit()
    yield sample_repo, order_repo, service
    conn.close()


def test_create_order_success(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    assert order.status == OrderStatus.RESERVED


def test_create_order_rejects_non_positive_quantity(setup):
    _, _, service = setup
    with pytest.raises(DomainError):
        service.create_order("S1", "Acme", 0)


def test_create_order_rejects_missing_sample(setup):
    _, _, service = setup
    with pytest.raises(DomainError):
        service.create_order("does-not-exist", "Acme", 1)


def test_approve_confirms_when_stock_available(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    approved = service.approve(order.order_id)
    assert approved.status == OrderStatus.CONFIRMED


def test_approve_rejects_when_stock_insufficient(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 10)
    with pytest.raises(DomainError):
        service.approve(order.order_id)


def test_approve_rejects_non_reserved_order(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    service.reject(order.order_id)
    with pytest.raises(DomainError):
        service.approve(order.order_id)


def test_reject_transitions_reserved_to_rejected(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    rejected = service.reject(order.order_id)
    assert rejected.status == OrderStatus.REJECTED


def test_release_decrements_stock_and_transitions_status(setup):
    sample_repo, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    service.approve(order.order_id)
    released = service.release(order.order_id)
    assert released.status == OrderStatus.RELEASE
    assert sample_repo.get_by_id("S1").stock_quantity == 2


def test_release_rejects_non_confirmed_order(setup):
    _, _, service = setup
    order = service.create_order("S1", "Acme", 3)
    with pytest.raises(DomainError):
        service.release(order.order_id)


def test_approve_missing_order_propagates_not_found_error(setup):
    _, _, service = setup
    with pytest.raises(NotFoundError):
        service.approve(9999)


def test_release_rolls_back_when_second_repo_call_fails(setup, monkeypatch):
    sample_repo, order_repo, service = setup
    order = service.create_order("S1", "Acme", 3)
    service.approve(order.order_id)

    def boom(order_id, status):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(order_repo, "update_status", boom)

    with pytest.raises(RuntimeError):
        service.release(order.order_id)

    # decrement_stock은 실행됐지만 update_status 실패로 rollback되어
    # 재고와 상태 모두 release 이전 그대로여야 한다.
    assert sample_repo.get_by_id("S1").stock_quantity == 5
    assert order_repo.get_by_id(order.order_id).status == OrderStatus.CONFIRMED


def test_concurrent_approve_does_not_double_confirm(tmp_path):
    db_path = tmp_path / "concurrent.db"
    setup_conn = connect_db(db_path)
    setup_sample_repo = SampleRepository(setup_conn)
    setup_sample_repo.create("S1", "Widget", 10, 0.9)
    setup_sample_repo.increment_stock("S1", 5)
    setup_conn.commit()
    order_repo_setup = OrderRepository(setup_conn)
    order1 = order_repo_setup.create("S1", "Acme", 5)
    order2 = order_repo_setup.create("S1", "Beta", 5)
    setup_conn.commit()
    setup_conn.close()

    lock = threading.Lock()
    results = {}

    def approve_in_own_thread(order_id, key):
        conn = connect_db(db_path)
        service = OrderService(OrderRepository(conn), SampleRepository(conn), lock)
        try:
            service.approve(order_id)
            results[key] = "confirmed"
        except DomainError:
            results[key] = "rejected"
        finally:
            conn.close()

    t1 = threading.Thread(target=approve_in_own_thread, args=(order1.order_id, "t1"))
    t2 = threading.Thread(target=approve_in_own_thread, args=(order2.order_id, "t2"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    outcomes = sorted(results.values())
    assert outcomes == ["confirmed", "rejected"]

    verify_conn = connect_db(db_path)
    final_stock = SampleRepository(verify_conn).get_by_id("S1").stock_quantity
    verify_conn.close()
    assert final_stock == 5  # confirm은 재고를 바꾸지 않음 (release에서만 차감)
