from pathlib import Path

import pytest
from pydantic import ValidationError

from scripts.benchmark import _load_saved, compute_gaps


def test_benchmark_report_validates_and_computes_gaps(tmp_path: Path) -> None:
    report = tmp_path / "benchmark.json"
    report.write_text(
        '{"machine_info": {}, "benchmarks": ['
        '{"name": "test_pydantic_validate", "group": "noop-validate", '
        '"params": {"n": 10}, "stats": {"min": 0.004, "max": 0.008}},'
        '{"name": "test_transmuter_validate", "group": "noop-validate", '
        '"params": {"n": 10}, "stats": {"min": 0.005, "max": 0.009}}]}'
    )
    rows = compute_gaps(_load_saved(str(report)))
    assert len(rows) == 1
    assert rows[0].key == "noop-validate[n=10]"
    assert rows[0].axis == "A"
    assert rows[0].ratio == 1.25


def test_benchmark_report_rejects_invalid_measurements(tmp_path: Path) -> None:
    report = tmp_path / "benchmark.json"
    report.write_text(
        '{"benchmarks": [{"name": "test_pydantic_validate", '
        '"stats": {"min": "invalid"}}]}'
    )
    with pytest.raises(ValidationError, match="benchmarks.0.stats.min"):
        _load_saved(str(report))
