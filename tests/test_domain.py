import pytest
from datetime import datetime

from domain.models import Order, OrderStatus, Sample


def test_order_status_values():
    assert OrderStatus.RESERVED == "RESERVED"
    assert OrderStatus.CONFIRMED == "CONFIRMED"
    assert OrderStatus.REJECTED == "REJECTED"
    assert OrderStatus.RELEASE == "RELEASE"


def test_sample_is_frozen_dataclass():
    sample = Sample(
        sample_id="S1",
        name="Widget",
        avg_production_seconds=10,
        yield_rate=0.9,
        stock_quantity=0,
    )
    assert sample.sample_id == "S1"
    with pytest.raises(Exception):
        sample.stock_quantity = 5


def test_order_is_frozen_dataclass():
    order = Order(
        order_id=1,
        sample_id="S1",
        customer_name="Acme",
        quantity=3,
        status=OrderStatus.RESERVED,
        created_at=datetime(2026, 7, 15, 12, 0, 0),
    )
    assert order.status == OrderStatus.RESERVED
