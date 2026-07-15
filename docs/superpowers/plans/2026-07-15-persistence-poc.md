# 데이터 영속성 관리 PoC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `2026-07-15-persistence-poc-design.md`에 정의된 Sample+Order 범위로, `storage-design.md`/`services-design.md`의 연결 관리·repository·트랜잭션·예외 패턴이 실제로 동작함을 보여주는 최소 PoC를 만든다.

**Architecture:** `domain` (데이터클래스+enum) → `storage` (connect_db + repository, commit 없음) → `services` (Lock으로 감싼 트랜잭션 경계 + 예외 변환) 3계층. `demo.py`가 전체를 조립해 콘솔 시나리오를 실행하고, pytest가 각 계층과 rollback/threading 동작을 검증한다.

**Tech Stack:** Python 3.14 (표준 `sqlite3`), pytest (dev dependency), 외부 런타임 의존성 없음.

## Global Constraints

- Repository는 `conn.execute()`만 수행하고 **절대 commit/rollback하지 않는다** (`2026-07-15-storage-design.md` 3절).
- `get_by_id` 계열은 없으면 `None`이 아니라 `storage.exceptions.NotFoundError`를 raise한다 (`storage-design.md` 2절).
- 쓰기 트랜잭션(approve/reject/release)은 `threading.Lock`으로 감싸고 마지막에 단 한 번 `commit()`, 예외 시 `rollback()`한다 (`storage-design.md` 4절, `services-design.md` 2절).
- `services.exceptions.DomainError`는 검증/상태전이 위반에만 사용하고, `storage.NotFoundError`는 변환 없이 그대로 전파한다 (`services-design.md` 1절).
- 이번 PoC 범위는 Sample + Order뿐이며 ProductionJob/백그라운드 워커/CLI/MonitoringService는 범위 밖이다 (`2026-07-15-persistence-poc-design.md` 9절).

---

### Task 1: 환경 설정 및 패키지 스캐폴딩

**Files:**
- Create: `requirements-dev.txt`
- Create: `domain/__init__.py`
- Create: `storage/__init__.py`
- Create: `services/__init__.py`
- Test: `tests/__init__.py`, `tests/test_setup.py`

**Interfaces:**
- Consumes: 없음 (최초 task)
- Produces: `domain`, `storage`, `services` 패키지가 import 가능한 상태. 이후 모든 task가 이 패키지 아래에 모듈을 추가한다.

- [ ] **Step 1: pytest를 dev dependency로 기록**

`requirements-dev.txt` 생성:

```
pytest==8.3.4
```

- [ ] **Step 2: .venv에 pytest 설치**

Run: `.venv/Scripts/python.exe -m pip install -r requirements-dev.txt`
Expected: `Successfully installed pytest-8.3.4 ...` (이미 설치된 의존성은 생략될 수 있음)

- [ ] **Step 3: 빈 패키지 디렉터리 생성**

`domain/__init__.py`:
```python
```

`storage/__init__.py`:
```python
```

`services/__init__.py`:
```python
```

`tests/__init__.py`:
```python
```

- [ ] **Step 4: 실패하는 sanity 테스트 작성**

`tests/test_setup.py`:
```python
import domain
import services
import storage


def test_packages_importable():
    assert domain is not None
    assert storage is not None
    assert services is not None
```

- [ ] **Step 5: 테스트 실행해 통과 확인 (이 시점엔 이미 패키지가 있으므로 바로 통과해야 함)**

Run: `.venv/Scripts/python.exe -m pytest tests/test_setup.py -v`
Expected: `1 passed`

- [ ] **Step 6: 커밋**

```bash
git add requirements-dev.txt domain/__init__.py storage/__init__.py services/__init__.py tests/__init__.py tests/test_setup.py
git commit -m "chore: scaffold domain/storage/services packages and pytest setup"
```

---

### Task 2: 도메인 모델 — `domain/models.py`

**Files:**
- Create: `domain/models.py`
- Test: `tests/test_domain.py`

**Interfaces:**
- Consumes: 없음
- Produces:
  - `class OrderStatus(StrEnum)`: `RESERVED`, `CONFIRMED`, `REJECTED`, `RELEASE`
  - `@dataclass(frozen=True) class Sample`: 필드 `sample_id: str`, `name: str`, `avg_production_seconds: int`, `yield_rate: float`, `stock_quantity: int`
  - `@dataclass(frozen=True) class Order`: 필드 `order_id: int`, `sample_id: str`, `customer_name: str`, `quantity: int`, `status: OrderStatus`, `created_at: datetime`

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_domain.py`:
```python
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
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_domain.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'domain.models'` (또는 `ImportError`)

- [ ] **Step 3: `domain/models.py` 구현**

```python
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class OrderStatus(StrEnum):
    RESERVED = "RESERVED"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    RELEASE = "RELEASE"


@dataclass(frozen=True)
class Sample:
    sample_id: str
    name: str
    avg_production_seconds: int
    yield_rate: float
    stock_quantity: int


@dataclass(frozen=True)
class Order:
    order_id: int
    sample_id: str
    customer_name: str
    quantity: int
    status: OrderStatus
    created_at: datetime
```

- [ ] **Step 4: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_domain.py -v`
Expected: `3 passed`

- [ ] **Step 5: 커밋**

```bash
git add domain/models.py tests/test_domain.py
git commit -m "feat: add Sample/Order domain models and OrderStatus enum"
```

---

### Task 3: 연결 관리 + 저장소 예외 — `storage/db.py`, `storage/exceptions.py`

**Files:**
- Create: `storage/db.py`
- Create: `storage/exceptions.py`
- Test: `tests/test_db.py`

**Interfaces:**
- Consumes: 없음
- Produces:
  - `storage.exceptions.NotFoundError(Exception)`
  - `storage.db.connect_db(db_path: str | Path) -> sqlite3.Connection` — `row_factory=sqlite3.Row`, WAL, `busy_timeout=5000`, `samples`/`orders` 테이블 생성됨
  - `storage.db.SCHEMA_SQL: str`

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_db.py`:
```python
import sqlite3

from storage.db import connect_db


def test_connect_db_sets_row_factory_and_pragmas(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    try:
        assert conn.row_factory is sqlite3.Row

        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert journal_mode.lower() == "wal"

        busy_timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
        assert busy_timeout == 5000
    finally:
        conn.close()


def test_connect_db_creates_tables(tmp_path):
    conn = connect_db(tmp_path / "test.db")
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"samples", "orders"}.issubset(tables)
    finally:
        conn.close()


def test_connect_db_is_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    conn1 = connect_db(db_path)
    conn1.close()

    # 두 번째 연결도 CREATE TABLE IF NOT EXISTS 덕분에 에러 없이 성공해야 한다.
    conn2 = connect_db(db_path)
    conn2.close()
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_db.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'storage.db'`

- [ ] **Step 3: `storage/exceptions.py` 구현**

```python
class NotFoundError(Exception):
    """id로 조회했으나 대상 row가 없을 때 발생."""
```

- [ ] **Step 4: `storage/db.py` 구현**

```python
import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS samples (
    sample_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    avg_production_seconds INTEGER NOT NULL CHECK (avg_production_seconds > 0),
    yield_rate REAL NOT NULL CHECK (yield_rate > 0 AND yield_rate <= 1),
    stock_quantity INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    sample_id TEXT NOT NULL REFERENCES samples(sample_id),
    customer_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def connect_db(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.executescript(SCHEMA_SQL)
    return conn
```

- [ ] **Step 5: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_db.py -v`
Expected: `3 passed`

- [ ] **Step 6: 커밋**

```bash
git add storage/db.py storage/exceptions.py tests/test_db.py
git commit -m "feat: add connect_db with WAL pragmas and NotFoundError"
```

---

### Task 4: `SampleRepository` — `storage/sample_repository.py`

**Files:**
- Create: `storage/sample_repository.py`
- Test: `tests/test_sample_repository.py`

**Interfaces:**
- Consumes: `storage.db.connect_db`, `storage.exceptions.NotFoundError`, `domain.models.Sample`
- Produces: `SampleRepository(conn)`:
  - `self.conn` (public 속성, 이후 service가 commit/rollback 호출에 사용)
  - `create(sample_id, name, avg_production_seconds, yield_rate) -> Sample`
  - `get_by_id(sample_id) -> Sample` (없으면 `NotFoundError`)
  - `exists(sample_id) -> bool`
  - `list_all() -> list[Sample]`
  - `increment_stock(sample_id, amount) -> None`
  - `decrement_stock(sample_id, amount) -> None`

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_sample_repository.py`:
```python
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
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'storage.sample_repository'`

- [ ] **Step 3: `storage/sample_repository.py` 구현**

```python
import sqlite3

from domain.models import Sample
from storage.exceptions import NotFoundError


class SampleRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(
        self,
        sample_id: str,
        name: str,
        avg_production_seconds: int,
        yield_rate: float,
    ) -> Sample:
        self.conn.execute(
            """
            INSERT INTO samples
                (sample_id, name, avg_production_seconds, yield_rate, stock_quantity)
            VALUES (?, ?, ?, ?, 0)
            """,
            (sample_id, name, avg_production_seconds, yield_rate),
        )
        return self.get_by_id(sample_id)

    def get_by_id(self, sample_id: str) -> Sample:
        row = self.conn.execute(
            "SELECT * FROM samples WHERE sample_id = ?", (sample_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"sample_id={sample_id!r} not found")
        return self._row_to_sample(row)

    def exists(self, sample_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM samples WHERE sample_id = ?", (sample_id,)
        ).fetchone()
        return row is not None

    def list_all(self) -> list[Sample]:
        rows = self.conn.execute("SELECT * FROM samples ORDER BY sample_id").fetchall()
        return [self._row_to_sample(row) for row in rows]

    def increment_stock(self, sample_id: str, amount: int) -> None:
        self.conn.execute(
            "UPDATE samples SET stock_quantity = stock_quantity + ? WHERE sample_id = ?",
            (amount, sample_id),
        )

    def decrement_stock(self, sample_id: str, amount: int) -> None:
        self.conn.execute(
            "UPDATE samples SET stock_quantity = stock_quantity - ? WHERE sample_id = ?",
            (amount, sample_id),
        )

    def _row_to_sample(self, row: sqlite3.Row) -> Sample:
        return Sample(
            sample_id=row["sample_id"],
            name=row["name"],
            avg_production_seconds=row["avg_production_seconds"],
            yield_rate=row["yield_rate"],
            stock_quantity=row["stock_quantity"],
        )
```

- [ ] **Step 4: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_repository.py -v`
Expected: `5 passed`

- [ ] **Step 5: 커밋**

```bash
git add storage/sample_repository.py tests/test_sample_repository.py
git commit -m "feat: add SampleRepository with commit-free CRUD methods"
```

---

### Task 5: `OrderRepository` — `storage/order_repository.py`

**Files:**
- Create: `storage/order_repository.py`
- Test: `tests/test_order_repository.py`

**Interfaces:**
- Consumes: `storage.db.connect_db`, `storage.exceptions.NotFoundError`, `storage.sample_repository.SampleRepository`, `domain.models.Order`, `domain.models.OrderStatus`
- Produces: `OrderRepository(conn)`:
  - `self.conn` (public 속성)
  - `create(sample_id, customer_name, quantity) -> Order` (status=RESERVED, created_at=현재시각)
  - `get_by_id(order_id) -> Order` (없으면 `NotFoundError`)
  - `list_by_status(status: OrderStatus) -> list[Order]`
  - `update_status(order_id, status: OrderStatus) -> None`
  - `sum_quantity_by_status(sample_id, status: OrderStatus) -> int`

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_order_repository.py`:
```python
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
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_order_repository.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'storage.order_repository'`

- [ ] **Step 3: `storage/order_repository.py` 구현**

```python
import sqlite3
from datetime import datetime

from domain.models import Order, OrderStatus
from storage.exceptions import NotFoundError


class OrderRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create(self, sample_id: str, customer_name: str, quantity: int) -> Order:
        created_at = datetime.now()
        cursor = self.conn.execute(
            """
            INSERT INTO orders (sample_id, customer_name, quantity, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sample_id, customer_name, quantity, OrderStatus.RESERVED.value, created_at.isoformat()),
        )
        return self.get_by_id(cursor.lastrowid)

    def get_by_id(self, order_id: int) -> Order:
        row = self.conn.execute(
            "SELECT * FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"order_id={order_id!r} not found")
        return self._row_to_order(row)

    def list_by_status(self, status: OrderStatus) -> list[Order]:
        rows = self.conn.execute(
            "SELECT * FROM orders WHERE status = ? ORDER BY order_id",
            (status.value,),
        ).fetchall()
        return [self._row_to_order(row) for row in rows]

    def update_status(self, order_id: int, status: OrderStatus) -> None:
        self.conn.execute(
            "UPDATE orders SET status = ? WHERE order_id = ?",
            (status.value, order_id),
        )

    def sum_quantity_by_status(self, sample_id: str, status: OrderStatus) -> int:
        row = self.conn.execute(
            """
            SELECT COALESCE(SUM(quantity), 0) AS total
            FROM orders
            WHERE sample_id = ? AND status = ?
            """,
            (sample_id, status.value),
        ).fetchone()
        return row["total"]

    def _row_to_order(self, row: sqlite3.Row) -> Order:
        return Order(
            order_id=row["order_id"],
            sample_id=row["sample_id"],
            customer_name=row["customer_name"],
            quantity=row["quantity"],
            status=OrderStatus(row["status"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )
```

- [ ] **Step 4: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_order_repository.py -v`
Expected: `5 passed`

- [ ] **Step 5: 커밋**

```bash
git add storage/order_repository.py tests/test_order_repository.py
git commit -m "feat: add OrderRepository with commit-free CRUD and aggregate queries"
```

---

### Task 6: 서비스 예외 + `SampleService` — `services/exceptions.py`, `services/sample_service.py`

**Files:**
- Create: `services/exceptions.py`
- Create: `services/sample_service.py`
- Test: `tests/test_sample_service.py`

**Interfaces:**
- Consumes: `storage.sample_repository.SampleRepository`, `domain.models.Sample`
- Produces:
  - `services.exceptions.DomainError(Exception)`
  - `SampleService(sample_repo)`:
    - `register(sample_id, name, avg_production_seconds, yield_rate) -> Sample` (검증 실패 시 `DomainError`, 성공 시 자체 commit)

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_sample_service.py`:
```python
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
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'services.exceptions'`

- [ ] **Step 3: `services/exceptions.py` 구현**

```python
class DomainError(Exception):
    """PRD/DESIGN이 명시한 도메인 규칙(검증 또는 상태 전이) 위반 시 raise."""
```

- [ ] **Step 4: `services/sample_service.py` 구현**

```python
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
```

- [ ] **Step 5: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sample_service.py -v`
Expected: `5 passed`

- [ ] **Step 6: 커밋**

```bash
git add services/exceptions.py services/sample_service.py tests/test_sample_service.py
git commit -m "feat: add DomainError and SampleService.register with validation"
```

---

### Task 7: `OrderService` — Lock 기반 트랜잭션 경계

**Files:**
- Create: `services/order_service.py`
- Test: `tests/test_order_service.py`

**Interfaces:**
- Consumes: `storage.order_repository.OrderRepository`, `storage.sample_repository.SampleRepository`, `services.exceptions.DomainError`, `domain.models.Order`, `domain.models.OrderStatus`, `threading.Lock`
- Produces: `OrderService(order_repo, sample_repo, lock)`:
  - `create_order(sample_id, customer_name, quantity) -> Order`
  - `approve(order_id) -> Order`
  - `reject(order_id) -> Order`
  - `release(order_id) -> Order`

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_order_service.py`:
```python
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
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_order_service.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'services.order_service'`

- [ ] **Step 3: `services/order_service.py` 구현**

```python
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
            except Exception:
                self._order_repo.conn.rollback()
                raise
        return self._order_repo.get_by_id(order_id)

    def reject(self, order_id: int) -> Order:
        with self._lock:
            try:
                order = self._order_repo.get_by_id(order_id)
                if order.status != OrderStatus.RESERVED:
                    raise DomainError(f"order {order_id} is not RESERVED")

                self._order_repo.update_status(order_id, OrderStatus.REJECTED)
                self._order_repo.conn.commit()
            except Exception:
                self._order_repo.conn.rollback()
                raise
        return self._order_repo.get_by_id(order_id)

    def release(self, order_id: int) -> Order:
        with self._lock:
            try:
                order = self._order_repo.get_by_id(order_id)
                if order.status != OrderStatus.CONFIRMED:
                    raise DomainError(f"order {order_id} is not CONFIRMED")

                self._sample_repo.decrement_stock(order.sample_id, order.quantity)
                self._order_repo.update_status(order_id, OrderStatus.RELEASE)
                self._order_repo.conn.commit()
            except Exception:
                self._order_repo.conn.rollback()
                raise
        return self._order_repo.get_by_id(order_id)
```

- [ ] **Step 4: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_order_service.py -v`
Expected: `12 passed`

- [ ] **Step 5: 커밋**

```bash
git add services/order_service.py tests/test_order_service.py
git commit -m "feat: add OrderService with lock-guarded transactions and rollback"
```

---

### Task 8: 콘솔 데모 — `demo.py`

**Files:**
- Create: `demo.py`
- Test: `tests/test_demo.py`

**Interfaces:**
- Consumes: `storage.db.connect_db`, `storage.sample_repository.SampleRepository`, `storage.order_repository.OrderRepository`, `services.sample_service.SampleService`, `services.order_service.OrderService`, `services.exceptions.DomainError`, `storage.exceptions.NotFoundError`
- Produces: `demo.py`를 스크립트로 실행하면 아래 5개 시나리오를 순서대로 실행하고 각 결과를 콘솔에 출력하는 `main()` 함수
  1. 정상 흐름 (register → create_order → approve → release)
  2. `NotFoundError` 시나리오
  3. `DomainError` 상태 전이 위반 시나리오
  4. release 중간 실패 시 rollback 시나리오
  5. 동시 approve 시나리오

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_demo.py`:
```python
import subprocess
import sys


def test_demo_runs_and_prints_all_scenarios(tmp_path):
    db_path = tmp_path / "demo.db"
    result = subprocess.run(
        [sys.executable, "demo.py", str(db_path)],
        capture_output=True,
        text=True,
        cwd=".",
    )
    assert result.returncode == 0, result.stderr

    output = result.stdout
    assert "[1] happy path" in output
    assert "RELEASE" in output
    assert "[2] NotFoundError" in output
    assert "NotFoundError" in output
    assert "[3] DomainError" in output
    assert "DomainError" in output
    assert "[4] rollback" in output
    assert "stock unchanged after rollback" in output
    assert "[5] concurrent approve" in output
    assert "confirmed=1" in output
    assert "rejected=1" in output
```

- [ ] **Step 2: 테스트 실행해 실패 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_demo.py -v`
Expected: FAIL (`demo.py`가 없어서 `returncode != 0`, 또는 `FileNotFoundError`)

- [ ] **Step 3: `demo.py` 구현**

```python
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


def scenario_happy_path(sample_service, order_service):
    print("[1] happy path")
    sample_service.register("S1", "Widget", 10, 0.9)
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


def scenario_domain_error(sample_service, order_service):
    print("[3] DomainError scenario")
    sample_service.register("S2", "Gadget", 10, 0.9)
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

    scenario_happy_path(sample_service, order_service)
    scenario_not_found(order_service)
    scenario_domain_error(sample_service, order_service)
    scenario_rollback(sample_service, order_service, sample_repo, order_repo)
    conn.close()

    scenario_concurrent_approve(db_path, lock)


if __name__ == "__main__":
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("demo.db")
    main(db_path)
```

- [ ] **Step 4: 테스트 실행해 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest tests/test_demo.py -v`
Expected: `1 passed`

- [ ] **Step 5: 전체 테스트 스위트 통과 확인**

Run: `.venv/Scripts/python.exe -m pytest -v`
Expected: 모든 테스트 `passed` (Task 1~8 누적 테스트 전부)

- [ ] **Step 6: 커밋**

```bash
git add demo.py tests/test_demo.py
git commit -m "feat: add demo.py exercising happy path, errors, rollback, and concurrency"
```

---

## 완료 기준

- `.venv/Scripts/python.exe -m pytest -v` 전체 통과
- `.venv/Scripts/python.exe demo.py` 실행 시 5개 시나리오가 순서대로 출력되고 종료 코드 0
