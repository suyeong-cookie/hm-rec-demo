"""서빙용 산출물(artifacts/<버전>/) 쓰기·읽기와 페르소나 고르기."""
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import polars as pl

from hmrec.config import MAX_EVENTS, SERVE_CUTOFF
from hmrec.recommend.baseline import BaselineLists
from hmrec.types import Event, age_band

BANDS = ("~24", "25-34", "35-44", "45-54", "55~")


@dataclass
class Artifacts:
    catalog: dict[int, dict]
    lists: BaselineLists
    article_type: dict[int, int]
    personas: dict[str, tuple[int | None, list[Event]]]
    version: str


def write_artifacts(out_dir: Path, articles: pl.DataFrame, lists: BaselineLists, personas: pl.DataFrame,
                    version: str = "v1", cutoff: date = SERVE_CUTOFF) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    articles.write_parquet(out_dir / "catalog.parquet")
    (out_dir / "lists.json").write_text(json.dumps(
        {"popular": lists.popular, "by_age": lists.by_age, "by_type": {str(t): v for t, v in lists.by_type.items()}}
    ))
    personas.sort("persona", "ts", maintain_order=True).write_parquet(out_dir / "personas.parquet")
    (out_dir / "manifest.json").write_text(json.dumps({
        "version": version, "cutoff": cutoff.isoformat(),
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }))


def load_artifacts(dir: Path) -> Artifacts:
    cat = pl.read_parquet(dir / "catalog.parquet")
    raw = json.loads((dir / "lists.json").read_text())
    lists = BaselineLists(raw["popular"], raw["by_age"], {int(t): v for t, v in raw["by_type"].items()})
    personas: dict[str, tuple[int | None, list[Event]]] = {}
    for (name,), g in pl.read_parquet(dir / "personas.parquet").group_by("persona", maintain_order=True):
        g = g.sort("ts", maintain_order=True)
        personas[name] = (g["age"][0], [Event(a, "purchase", t) for a, t in zip(g["article_id"], g["ts"])][-MAX_EVENTS:])
    return Artifacts(
        catalog={r["article_id"]: r for r in cat.iter_rows(named=True)},
        lists=lists,
        article_type=dict(zip(cat["article_id"].to_list(), cat["product_type_no"].to_list())),
        personas=personas,
        version=json.loads((dir / "manifest.json").read_text())["version"],
    )


def pick_personas(tx: pl.DataFrame, customers: pl.DataFrame, cutoff: date, per_band: int = 40,
                  min_purchases: int = 10, seed: int = 0) -> pl.DataFrame:
    hist = tx.filter(pl.col("t_dat") < cutoff)
    active = (
        hist.filter(pl.col("t_dat") >= cutoff - timedelta(days=180))
        .group_by("customer_idx").agg(pl.len().alias("n"))
        .filter(pl.col("n") >= min_purchases)
        .join(customers.select("customer_idx", "age"), on="customer_idx")
        .filter(pl.col("age").is_not_null())
        .with_columns(pl.col("age").map_elements(age_band, return_dtype=pl.Utf8).alias("band"))
        .sort("customer_idx")
    )
    chosen = []
    for b in BANDS:
        g = active.filter(pl.col("band") == b)
        chosen.append(g.sample(n=min(per_band, g.height), seed=seed, shuffle=True))
    chosen = pl.concat(chosen).with_row_index("i").select(
        (pl.lit("persona:") + pl.col("i").cast(pl.Utf8)).alias("persona"), "customer_idx", "age"
    )
    ev = (
        hist.join(chosen, on="customer_idx")
        .with_columns(pl.col("t_dat").cast(pl.Datetime("ms")).dt.epoch("s").cast(pl.Float64).alias("ts"))
        .sort("t_dat", maintain_order=True)
        .group_by("persona", maintain_order=True)
        .tail(MAX_EVENTS)
    )
    return ev.select("persona", pl.col("age").cast(pl.Int16), "article_id", "ts").sort("persona", "ts", maintain_order=True)
