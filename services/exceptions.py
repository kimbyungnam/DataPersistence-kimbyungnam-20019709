class DomainError(Exception):
    """PRD/DESIGN이 명시한 도메인 규칙(검증 또는 상태 전이) 위반 시 raise."""
