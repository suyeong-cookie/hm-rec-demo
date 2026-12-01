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


def test_server_quantiles_from_metric_diff():
    from scripts.plot_load import server_stages

    s = server_stages(FIX / "metrics_before.txt", FIX / "metrics_after.txt")["read_events"]
    # 차이: 0.001 이하 50, 0.002 이하 80, 0.005 이하 100 (전체 100)
    assert s["count"] == 100
    assert s["p50_ms"] == pytest.approx(1.0)
    assert s["p95_ms"] == pytest.approx(4.25)
    assert s["p99_ms"] == pytest.approx(4.85)
    assert s["share_le_ms"] == {"1": 0.5, "2": 0.8, "5": 1.0}


def test_plot_adds_server_stages_when_metrics_present(tmp_path):
    (tmp_path / "u10_stats.csv").write_text((FIX / "locust_stats.csv").read_text())
    (tmp_path / "u10_metrics_before.txt").write_text((FIX / "metrics_before.txt").read_text())
    (tmp_path / "u10_metrics_after.txt").write_text((FIX / "metrics_after.txt").read_text())
    plot(tmp_path)
    s = json.loads((tmp_path / "summary.json").read_text())
    assert s[0]["server"]["read_events"]["p95_ms"] == pytest.approx(4.25)
