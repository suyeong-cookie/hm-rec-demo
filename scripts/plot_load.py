"""Locust CSV(u{사용자수}_stats.csv)를 읽어 동시 사용자별 응답 시간·처리량 그래프와 summary.json 을 만든다."""
import csv
import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = ["Noto Sans CJK KR", "DejaVu Sans"]


def parse_stats(csv_path: Path) -> list[dict]:
    with open(csv_path, newline="") as f:
        return [
            {
                "type": r["Type"], "name": r["Name"], "requests": int(r["Request Count"]),
                "failures": int(r["Failure Count"]), "p50_ms": float(r["50%"]), "p95_ms": float(r["95%"]),
                "p99_ms": float(r["99%"]), "rps": float(r["Requests/s"]),
            }
            for r in csv.DictReader(f)
        ]


def plot(run_dir: Path) -> Path:
    files = sorted(run_dir.glob("u*_stats.csv"), key=lambda p: int(re.match(r"u(\d+)_", p.name).group(1)))
    summary = []
    for p in files:
        rows = parse_stats(p)
        agg = next(r for r in rows if r["name"] == "Aggregated")
        rec = next((r for r in rows if r["name"] == "/api/recommend"), None)
        summary.append({
            "users": int(re.match(r"u(\d+)_", p.name).group(1)), **{k: agg[k] for k in ("requests", "failures", "p50_ms", "p95_ms", "p99_ms", "rps")},
            "recommend_p95_ms": rec["p95_ms"] if rec else None,
        })
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))

    users = [s["users"] for s in summary]
    fig, ax = plt.subplots(figsize=(7, 4))
    for k, label in (("p50_ms", "p50"), ("p95_ms", "p95"), ("p99_ms", "p99")):
        ax.plot(users, [s[k] for s in summary], marker="o", label=label)
    ax.set_xlabel("동시 사용자 수")
    ax.set_ylabel("응답 시간 (ms)")
    ax2 = ax.twinx()
    ax2.plot(users, [s["rps"] for s in summary], color="gray", linestyle="--", marker="s", label="초당 요청")
    ax2.set_ylabel("초당 요청 수")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left")
    ax.set_title(f"부하 시험: {run_dir.name}")
    fig.tight_layout()
    out = run_dir / "load.png"
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


if __name__ == "__main__":
    print(plot(Path(sys.argv[1])))
