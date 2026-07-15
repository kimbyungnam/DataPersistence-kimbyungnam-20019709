import sys
import threading
from pathlib import Path

from services.exceptions import DomainError
from services.order_service import OrderService
from services.sample_service import SampleService
from storage.db import connect_db
from storage.exceptions import NotFoundError
from storage.order_repository import OrderRepository
from storage.sample_repository import SampleRepository


def build_services(conn, lock):
    sample_repo = SampleRepository(conn)
    order_repo = OrderRepository(conn)
    return (
        SampleService(sample_repo),
        OrderService(order_repo, sample_repo, lock),
        sample_repo,
        order_repo,
    )


def scenario_happy_path(sample_service, order_service, sample_repo):
    print("[1] happy path")
    sample_service.register("S1", "Widget", 10, 0.9)
    sample_repo.increment_stock("S1", 10)
    sample_repo.conn.commit()
    order = order_service.create_order("S1", "Acme", 3)
    print(f"  created order {order.order_id} status={order.status}")
    approved = order_service.approve(order.order_id)
    print(f"  approved order {approved.order_id} status={approved.status}")
    released = order_service.release(approved.order_id)
    print(f"  released order {released.order_id} status={released.status}")


def scenario_not_found(order_service):
    print("[2] NotFoundError scenario")
    try:
        order_service.approve(99999)
    except NotFoundError as exc:
        print(f"  caught NotFoundError: {exc}")


def scenario_domain_error(sample_service, order_service, sample_repo):
    print("[3] DomainError scenario")
    sample_service.register("S2", "Gadget", 10, 0.9)
    sample_repo.increment_stock("S2", 10)
    sample_repo.conn.commit()
    order = order_service.create_order("S2", "Beta", 5)
    order_service.reject(order.order_id)
    try:
        order_service.approve(order.order_id)
    except DomainError as exc:
        print(f"  caught DomainError: {exc}")


def scenario_rollback(sample_service, order_service, sample_repo, order_repo):
    print("[4] rollback scenario")
    sample_service.register("S3", "Gizmo", 10, 0.9)
    sample_repo.increment_stock("S3", 5)
    sample_repo.conn.commit()
    order = order_service.create_order("S3", "Gamma", 3)
    order_service.approve(order.order_id)

    original_update_status = order_repo.update_status

    def failing_update_status(order_id, status):
        raise RuntimeError("simulated failure during release")

    order_repo.update_status = failing_update_status
    try:
        order_service.release(order.order_id)
    except RuntimeError as exc:
        print(f"  caught RuntimeError: {exc}")
    finally:
        order_repo.update_status = original_update_status

    stock = sample_repo.get_by_id("S3").stock_quantity
    print(f"  stock unchanged after rollback: stock={stock}")


def scenario_concurrent_approve(db_path, lock):
    print("[5] concurrent approve scenario")
    setup_conn = connect_db(db_path)
    setup_sample_repo = SampleRepository(setup_conn)
    setup_sample_repo.create("S4", "Concurrent", 10, 0.9)
    setup_sample_repo.increment_stock("S4", 5)
    setup_conn.commit()
    setup_order_repo = OrderRepository(setup_conn)
    order1 = setup_order_repo.create("S4", "Delta", 5)
    order2 = setup_order_repo.create("S4", "Epsilon", 5)
    setup_conn.commit()
    setup_conn.close()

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

    confirmed = sum(1 for v in results.values() if v == "confirmed")
    rejected = sum(1 for v in results.values() if v == "rejected")
    print(f"  confirmed={confirmed} rejected={rejected}")


def main(db_path: Path):
    lock = threading.Lock()
    conn = connect_db(db_path)
    sample_service, order_service, sample_repo, order_repo = build_services(conn, lock)

    scenario_happy_path(sample_service, order_service, sample_repo)
    scenario_not_found(order_service)
    scenario_domain_error(sample_service, order_service, sample_repo)
    scenario_rollback(sample_service, order_service, sample_repo, order_repo)
    conn.close()

    scenario_concurrent_approve(db_path, lock)


if __name__ == "__main__":
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo.db")
    main(db_path)
