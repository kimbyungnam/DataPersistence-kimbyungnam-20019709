# PoC 설계 — 데이터 영속성 관리 (`storage`/`services` 패턴 실증)

## 문서 정보

| 항목 | 내용 |
|---|---|
| 문서 목적 | `2026-07-15-storage-design.md`, `2026-07-15-services-design.md`가 정의한 연결 관리/repository/트랜잭션/예외 패턴을 최소 범위(Sample + Order)로 실제 동작하는 코드로 증명 |
| 근거 문서 | [`2026-07-15-storage-design.md`](2026-07-15-storage-design.md), [`2026-07-15-services-design.md`](2026-07-15-services-design.md) |
| 범위 | PRD.md/DESIGN.md/domain-design.md가 프로젝트에 존재하지 않아 도메인 필드는 PoC 목적에 맞게 최소로 임의 확정. ProductionJob/백그라운드 워커 스레드는 이번 PoC 범위에서 제외 |
| 작성일 | 2026-07-15 |

---

## 1. 목적

이 PoC는 비즈니스 로직의 완성도가 아니라 **영속성 관리 방식**(연결 설정, repository가 commit하지 않는 것, 트랜잭션 경계를 service가 소유하는 것, 조회 실패와 도메인 규칙 위반을 서로 다른 예외로 구분하는 것)이 실제로 동작함을 보여주는 데 목적이 있다.

## 2. 디렉터리 구조

```
domain/
  __init__.py
  models.py                 # Sample, Order, OrderStatus
storage/
  __init__.py
  db.py                     # connect_db(), SCHEMA_SQL
  exceptions.py              # NotFoundError
  sample_repository.py       # SampleRepository(conn)
  order_repository.py        # OrderRepository(conn)
services/
  __init__.py
  exceptions.py              # DomainError
  sample_service.py          # SampleService(sample_repo)
  order_service.py           # OrderService(order_repo, sample_repo, lock)
demo.py                       # 콘솔 데모: 정상/NotFoundError/DomainError/rollback 시나리오
tests/
  test_persistence_poc.py     # pytest 자동 검증
```

## 3. 도메인 모델 (PoC 최소 정의)

```python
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

PRODUCING 상태와 `production_jobs` 테이블은 이번 PoC 범위에서 제외한다 (2절 범위 참고).

## 4. 연결 관리 — `storage/db.py`

`storage-design.md` 1절을 그대로 따른다:

```python
def connect_db(db_path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.executescript(SCHEMA_SQL)
    return conn
```

`SCHEMA_SQL`은 `samples`, `orders` 두 테이블만 `CREATE TABLE IF NOT EXISTS`로 정의한다. `orders.quantity`에 `CHECK (quantity > 0)`, `samples.yield_rate`에 `CHECK (yield_rate > 0 AND yield_rate <= 1)`을 걸어 services 검증과 별개의 최종 방어선을 둔다 (services-design.md 1절 defense-in-depth 원칙).

## 5. 예외

- `storage/exceptions.py`: `NotFoundError` — `get_by_id`가 대상 row를 못 찾으면 raise. `None` 반환 금지.
- `services/exceptions.py`: `DomainError` — 검증 실패(quantity ≤ 0, yield_rate 범위 위반, 존재하지 않는 sample_id)와 상태 전이 오류(RESERVED가 아닌 주문 approve/reject, CONFIRMED가 아닌 주문 release)를 모두 표현. `NotFoundError`는 변환 없이 그대로 전파.

## 6. Repository — commit 금지

- `SampleRepository(conn)`: `create`, `get_by_id`(없으면 `NotFoundError`), `exists`, `list_all`, `increment_stock`, `decrement_stock`
- `OrderRepository(conn)`: `create`(status=RESERVED), `get_by_id`(없으면 `NotFoundError`), `list_by_status`, `update_status`, `sum_quantity_by_status`

모든 메서드는 `conn.execute()`만 수행하고 commit/rollback을 하지 않는다.

## 7. Service — 트랜잭션 경계 소유

- `SampleService(sample_repo).register(sample_id, name, avg_production_seconds, yield_rate) -> Sample`: 검증 실패 시 `DomainError`. 단일 INSERT이므로 자체 commit.
- `OrderService(order_repo, sample_repo, lock)`:
  - `create_order(sample_id, customer_name, quantity) -> Order`: quantity > 0, sample_id 존재 검증 후 자체 commit.
  - `approve(order_id) -> Order`: `lock` 내부. RESERVED가 아니면 `DomainError`. 가용재고(`sample.stock_quantity - sum_quantity_by_status(CONFIRMED)`) ≥ quantity면 CONFIRMED로 전환, 부족하면 `DomainError("insufficient stock")`. 단일 repo 호출이지만 lock으로 직렬화.
  - `reject(order_id) -> Order`: RESERVED가 아니면 `DomainError`. REJECTED로 전환.
  - `release(order_id) -> Order`: **`storage-design.md` 4절의 대표 예시** — CONFIRMED가 아니면 `DomainError`. `lock` 내부에서 `sample_repo.decrement_stock` + `order_repo.update_status(RELEASE)` 두 repository 호출을 한 트랜잭션으로 묶어 마지막에 한 번 `commit()`, 예외 시 `rollback()`.

## 8. 검증 시나리오 (demo.py + pytest 공통)

1. 정상 흐름: `register` → `create_order` → `approve` → `release` (재고 감소·상태 전이 확인)
2. 존재하지 않는 id 조회 → `NotFoundError`
3. 잘못된 상태에서 approve/reject/release 시도 → `DomainError`
4. `release` 트랜잭션 도중 두 번째 repository 호출이 예외를 던지도록 monkeypatch → `rollback()` 호출로 재고·상태가 그대로 유지됨을 확인
5. 동일 `Lock`을 공유하는 두 스레드가 동시에 `approve`를 호출해도 직렬화되어 재고가 이중 차감되지 않음을 확인

## 9. 범위 밖

- ProductionJob, `tick()`, 백그라운드 워커 스레드, 큐잉/추정 완료 시각 계산
- MonitoringService, CLI 레이어
- PRD/DESIGN에 정의될 수 있는 추가 필드나 검증 규칙
