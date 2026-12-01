"""기준일로 기록과 정답을 나눈다."""
from datetime import date, timedelta

import polars as pl


def split(tx: pl.DataFrame, cutoff: date, days: int = 7) -> tuple[pl.DataFrame, dict[int, set[int]]]:
    hist = tx.filter(pl.col("t_dat") < cutoff)
    lab = (
        tx.filter((pl.col("t_dat") >= cutoff) & (pl.col("t_dat") < cutoff + timedelta(days=days)))
        .group_by("customer_idx")
        .agg(pl.col("article_id").unique())
    )
    return hist, {c: set(a) for c, a in zip(lab["customer_idx"].to_list(), lab["article_id"].to_list())}
