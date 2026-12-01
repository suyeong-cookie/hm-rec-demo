"""원본 CSV 3개를 parquet 로 바꾼다. 열과 타입은 계획 Task 1 Interfaces 그대로."""
from pathlib import Path

import polars as pl

from hmrec.config import PARQUET, RAW
from hmrec.data.images import image_relpath

ARTICLE_COLS = [
    "article_id", "prod_name", "product_type_no", "product_type_name", "product_group_name",
    "colour_group_name", "department_name", "index_group_name", "garment_group_name", "detail_desc",
]


def _transactions(raw_dir: Path, customers: pl.DataFrame) -> pl.DataFrame:
    tx = pl.read_csv(
        raw_dir / "transactions_train.csv",
        schema_overrides={"customer_id": pl.Utf8, "article_id": pl.Utf8, "t_dat": pl.Utf8},
    )
    return (
        tx.with_row_index("_row")
        .join(customers.select("customer_id", "customer_idx"), on="customer_id", how="inner")
        .select(
            pl.col("t_dat").str.to_date("%Y-%m-%d"),
            "customer_idx",
            pl.col("article_id").cast(pl.Int64),
            pl.col("price").cast(pl.Float64),
            pl.col("sales_channel_id").cast(pl.Int8),
            "_row",
        )
        .sort("t_dat", "_row")  # 같은 날은 원본 순서 유지
        .drop("_row")
    )


def prepare(raw_dir: Path, out_dir: Path, images_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    customers = (
        pl.read_csv(raw_dir / "customers.csv", schema_overrides={"customer_id": pl.Utf8, "age": pl.Float64})
        .with_row_index("customer_idx")
        .select(pl.col("customer_idx").cast(pl.Int32), "customer_id", pl.col("age").cast(pl.Int16))
    )
    tx = _transactions(raw_dir, customers)

    price = tx.group_by("article_id").agg(
        (pl.col("price").median() * 1000).round().cast(pl.Int32).alias("price_index")
    )
    articles = (
        pl.read_csv(raw_dir / "articles.csv", schema_overrides={"article_id": pl.Utf8, "detail_desc": pl.Utf8})
        .select(ARTICLE_COLS)
        .with_columns(pl.col("article_id").cast(pl.Int64), pl.col("product_type_no").cast(pl.Int32))
    )
    articles = (
        articles.with_columns(
            pl.Series("has_image", [(images_dir / image_relpath(a)).exists() for a in articles["article_id"]])
        )
        .join(price, on="article_id", how="left")
        .with_columns(pl.col("price_index").fill_null(0))
    )

    articles.write_parquet(out_dir / "articles.parquet")
    customers.write_parquet(out_dir / "customers.parquet")
    tx.write_parquet(out_dir / "transactions.parquet")


if __name__ == "__main__":
    prepare(RAW, PARQUET, RAW / "images")
    for name in ("articles", "customers", "transactions"):
        print(f"{name}: {pl.scan_parquet(PARQUET / f'{name}.parquet').select(pl.len()).collect().item():,}행")
