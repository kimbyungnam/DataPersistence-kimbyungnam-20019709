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
