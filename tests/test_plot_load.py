import json
from pathlib import Path

import pytest

from scripts.plot_load import parse_stats, plot

FIX = Path(__file__).parent / "fixtures"


def test_parse_stats_reads_aggregated_row():
    rows = parse_stats(FIX / "locust_stats.csv")
    agg = [r for r in rows if r["name"] == "Aggregated"][0]
    assert agg["p95_ms"] == 42.0 and agg["rps"] == pytest.approx(123.4)
    assert agg["p50_ms"] == 9.0 and agg["p99_ms"] == 58.0 and agg["failures"] == 0


def test_plot_writes_png_and_summary(tmp_path):
    for users in (10, 50):
        (tmp_path / f"u{users}_stats.csv").write_text((FIX / "locust_stats.csv").read_text())
    png = plot(tmp_path)
    assert png.exists() and png.suffix == ".png"
    s = json.loads((tmp_path / "summary.json").read_text())
    assert [r["users"] for r in s] == [10, 50] and s[0]["p95_ms"] == 42.0
