import threading

from domain.models import Order, OrderStatus
from services.exceptions import DomainError
from storage.order_repository import OrderRepository
from storage.sample_repository import SampleRepository


class OrderService:
    def __init__(
        self,
        order_repo: OrderRepository,
        sample_repo: SampleRepository,
        lock: threading.Lock,
    ):
        self._order_repo = order_repo
        self._sample_repo = sample_repo
        self._lock = lock
        assert order_repo.conn is sample_repo.conn, "OrderRepository and SampleRepository must share the same connection"

    def create_order(self, sample_id: str, customer_name: str, quantity: int) -> Order:
        if quantity <= 0:
            raise DomainError("quantity must be > 0")
        if not self._sample_repo.exists(sample_id):
            raise DomainError(f"sample_id={sample_id!r} does not exist")

        order = self._order_repo.create(sample_id, customer_name, quantity)
        self._order_repo.conn.commit()
        return order

    def approve(self, order_id: int) -> Order:
        with self._lock:
            try:
                order = self._order_repo.get_by_id(order_id)
                if order.status != OrderStatus.RESERVED:
                    raise DomainError(f"order {order_id} is not RESERVED")

                sample = self._sample_repo.get_by_id(order.sample_id)
                confirmed_sum = self._order_repo.sum_quantity_by_status(
                    sample.sample_id, OrderStatus.CONFIRMED
                )
                available = sample.stock_quantity - confirmed_sum
                if available < order.quantity:
                    raise DomainError(f"insufficient stock for sample {sample.sample_id}")

                self._order_repo.update_status(order_id, OrderStatus.CONFIRMED)
                self._order_repo.conn.commit()
                return self._order_repo.get_by_id(order_id)
            except Exception:
                self._order_repo.conn.rollback()
                raise

    def reject(self, order_id: int) -> Order:
        with self._lock:
            try:
                order = self._order_repo.get_by_id(order_id)
                if order.status != OrderStatus.RESERVED:
                    raise DomainError(f"order {order_id} is not RESERVED")

                self._order_repo.update_status(order_id, OrderStatus.REJECTED)
                self._order_repo.conn.commit()
                return self._order_repo.get_by_id(order_id)
            except Exception:
                self._order_repo.conn.rollback()
                raise

    def release(self, order_id: int) -> Order:
        with self._lock:
            try:
                order = self._order_repo.get_by_id(order_id)
                if order.status != OrderStatus.CONFIRMED:
                    raise DomainError(f"order {order_id} is not CONFIRMED")

                self._sample_repo.decrement_stock(order.sample_id, order.quantity)
                self._order_repo.update_status(order_id, OrderStatus.RELEASE)
                self._order_repo.conn.commit()
                return self._order_repo.get_by_id(order_id)
            except Exception:
                self._order_repo.conn.rollback()
                raise
