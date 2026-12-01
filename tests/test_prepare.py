from pathlib import Path

import polars as pl
from PIL import Image

from hmrec.data.images import image_relpath, resize_all
from hmrec.data.prepare import prepare

FIX = Path(__file__).parent / "fixtures"
FIRST_AID = 108775015
NO_IMAGE_AID = 111565001


def test_image_relpath():
    assert image_relpath(108775015) == "010/0108775015.jpg"


def test_prepare_tables(tmp_path):
    prepare(FIX / "raw", tmp_path, FIX / "images")
    a = pl.read_parquet(tmp_path / "articles.parquet")
    c = pl.read_parquet(tmp_path / "customers.parquet")
    t = pl.read_parquet(tmp_path / "transactions.parquet")
    assert a.height == 4 and a["has_image"].sum() == 3
    assert a.filter(pl.col("article_id") == NO_IMAGE_AID)["has_image"][0] is False
    assert c["customer_idx"].to_list() == [0, 1, 2]
    assert c["age"].null_count() == 1
    assert t.height == 10 and t["t_dat"].is_sorted()
    assert set(t["customer_idx"]) <= set(c["customer_idx"])
    # 가짜 데이터의 첫 상품 구매가 0.01, 0.02, 0.03 → 중앙값 0.02 → 20
    assert a.filter(pl.col("article_id") == FIRST_AID)["price_index"][0] == 20


def test_prepare_keeps_same_day_order(tmp_path):
    prepare(FIX / "raw", tmp_path, FIX / "images")
    t = pl.read_parquet(tmp_path / "transactions.parquet")
    same_day = t.filter(pl.col("t_dat") == pl.date(2020, 9, 5))["article_id"].to_list()
    assert same_day == [108775044, 111565001]


def test_resize_all_shrinks_and_skips_existing(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    (src / "010").mkdir(parents=True)
    Image.new("RGB", (600, 800)).save(src / "010" / "0108775015.jpg")
    assert resize_all(src, dst, short_side=256, workers=1) == 1
    assert Image.open(dst / "010" / "0108775015.jpg").size == (256, 341)
    assert resize_all(src, dst, short_side=256, workers=1) == 0
