import pytest

from services.exceptions import DomainError
from services.sample_service import SampleService
from storage.db import connect_db
from storage.sample_repository import SampleRepository


@pytest.fixture
def service(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    yield SampleService(SampleRepository(conn))
    conn.close()


def test_register_success(service):
    sample = service.register("S1", "Widget", 10, 0.9)
    assert sample.sample_id == "S1"
    assert sample.stock_quantity == 0


def test_register_persists_across_reads(service):
    service.register("S1", "Widget", 10, 0.9)
    samples = service._sample_repo.list_all()
    assert [s.sample_id for s in samples] == ["S1"]


def test_register_rejects_non_positive_avg_production_seconds(service):
    with pytest.raises(DomainError):
        service.register("S1", "Widget", 0, 0.9)


def test_register_rejects_yield_rate_out_of_range(service):
    with pytest.raises(DomainError):
        service.register("S1", "Widget", 10, 0)
    with pytest.raises(DomainError):
        service.register("S2", "Widget", 10, 1.5)


def test_register_rejects_duplicate_sample_id(service):
    service.register("S1", "Widget", 10, 0.9)
    with pytest.raises(DomainError):
        service.register("S1", "Widget2", 20, 0.8)
