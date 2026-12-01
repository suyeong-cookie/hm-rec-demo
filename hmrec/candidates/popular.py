"""기준일 직전 며칠 동안의 판매 건수로 인기 목록을 만든다."""
from datetime import date, timedelta

import polars as pl

from hmrec.types import age_band


def _window(tx: pl.DataFrame, cutoff: date, days: int) -> pl.DataFrame:
    return tx.filter((pl.col("t_dat") >= cutoff - timedelta(days=days)) & (pl.col("t_dat") < cutoff))


def _rank(df: pl.DataFrame, by: list[str], k: int) -> pl.DataFrame:
    return (
        df.group_by(by + ["article_id"])
        .agg(pl.len().alias("n"))
        .sort(by + ["n", "article_id"], descending=[False] * len(by) + [True, False])
        .group_by(by, maintain_order=True)
        .head(k)
    )


def popular(tx: pl.DataFrame, cutoff: date, days: int = 7, k: int = 100) -> list[int]:
    w = _window(tx, cutoff, days).group_by("article_id").agg(pl.len().alias("n"))
    return w.sort(["n", "article_id"], descending=[True, False]).head(k)["article_id"].to_list()


def popular_by_age(tx: pl.DataFrame, customers: pl.DataFrame, cutoff: date, days: int = 7, k: int = 100) -> dict[str, list[int]]:
    bands = customers.select(
        "customer_idx",
        pl.col("age").map_elements(age_band, return_dtype=pl.Utf8, skip_nulls=False).alias("band"),
    )
    r = _rank(_window(tx, cutoff, days).join(bands, on="customer_idx"), ["band"], k)
    return {b: g["article_id"].to_list() for (b,), g in r.group_by("band", maintain_order=True)}


def popular_by_type(tx: pl.DataFrame, articles: pl.DataFrame, cutoff: date, days: int = 7, k: int = 50) -> dict[int, list[int]]:
    w = _window(tx, cutoff, days).join(articles.select("article_id", "product_type_no"), on="article_id")
    r = _rank(w, ["product_type_no"], k)
    return {t: g["article_id"].to_list() for (t,), g in r.group_by("product_type_no", maintain_order=True)}
