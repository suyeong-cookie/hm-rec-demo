"""기준선 네 가지의 MAP@12 를 검증·시험 주간에 재서 docs/reports/results.json 에 덧붙인다."""
import json
import time
from datetime import date, datetime, timezone

import polars as pl

from hmrec.candidates.popular import popular, popular_by_age, popular_by_type
from hmrec.config import MAX_EVENTS, PARQUET, ROOT, TEST_START, VALID_START
from hmrec.eval.metrics import map_at_k
from hmrec.eval.split import split
from hmrec.recommend.baseline import BaselineLists, BaselineRecommender
from hmrec.types import Event, age_band

RESULTS = ROOT / "docs" / "reports" / "results.json"
CONFIGS = [  # (이름, n_repurchase, n_recent_types, 나이대 사용)
    ("인기(전체)", 0, 0, False),
    ("인기(나이대)", 0, 0, True),
    ("재구매+인기", 4, 0, True),
    ("기준선 전체", 4, 5, True),
]


def histories(hist: pl.DataFrame, who: list[int]) -> dict[int, list[Event]]:
    h = (
        hist.filter(pl.col("customer_idx").is_in(who))
        .with_columns((pl.col("t_dat").cast(pl.Datetime("ms")).dt.epoch("s")).cast(pl.Float64).alias("ts"))
        .group_by("customer_idx", maintain_order=True)
        .agg(pl.col("article_id").tail(MAX_EVENTS), pl.col("ts").tail(MAX_EVENTS))
    )
    return {
        c: [Event(a, "purchase", t) for a, t in zip(aids, tss)]
        for c, aids, tss in zip(h["customer_idx"].to_list(), h["article_id"].to_list(), h["ts"].to_list())
    }


def run_split(tx, customers, articles, cutoff: date, name: str) -> list[dict]:
    hist, labels = split(tx, cutoff)
    lists = BaselineLists(
        popular=popular(hist, cutoff),
        by_age=popular_by_age(hist, customers, cutoff),
        by_type=popular_by_type(hist, articles, cutoff),
    )
    art_type = dict(zip(articles["article_id"].to_list(), articles["product_type_no"].to_list()))
    who = list(labels)
    events = histories(hist, who)
    ages = dict(zip(customers["customer_idx"].to_list(), customers["age"].to_list()))
    rows = []
    for cname, n_rep, n_types, use_age in CONFIGS:
        rec = BaselineRecommender(lists, art_type, n_repurchase=n_rep, n_recent_types=n_types)
        t = time.time()
        preds = {
            c: [r.article_id for r in rec.recommend(events.get(c, []), age_band(ages.get(c)) if use_age else None)]
            for c in who
        }
        rows.append({
            "name": cname, "split": name, "map12": round(map_at_k(preds, labels), 6),
            "n_customers": len(labels), "seconds": round(time.time() - t, 1),
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        print(f"{name}\t{cname}\tMAP@12={rows[-1]['map12']:.5f}\t고객 {len(labels):,}명\t{rows[-1]['seconds']}초", flush=True)
    return rows


def main() -> None:
    tx = pl.read_parquet(PARQUET / "transactions.parquet")
    customers = pl.read_parquet(PARQUET / "customers.parquet")
    articles = pl.read_parquet(PARQUET / "articles.parquet")
    rows = run_split(tx, customers, articles, VALID_START, "검증") + run_split(tx, customers, articles, TEST_START, "시험")
    old = json.loads(RESULTS.read_text()) if RESULTS.exists() else []
    RESULTS.write_text(json.dumps(old + rows, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
