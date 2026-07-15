from domain.models import Sample
from services.exceptions import DomainError
from storage.sample_repository import SampleRepository


class SampleService:
    def __init__(self, sample_repo: SampleRepository):
        self._sample_repo = sample_repo

    def register(
        self,
        sample_id: str,
        name: str,
        avg_production_seconds: int,
        yield_rate: float,
    ) -> Sample:
        if avg_production_seconds <= 0:
            raise DomainError("avg_production_seconds must be > 0")
        if not (0 < yield_rate <= 1):
            raise DomainError("yield_rate must be within (0, 1]")
        if self._sample_repo.exists(sample_id):
            raise DomainError(f"sample_id={sample_id!r} already exists")

        sample = self._sample_repo.create(sample_id, name, avg_production_seconds, yield_rate)
        self._sample_repo.conn.commit()
        return sample
