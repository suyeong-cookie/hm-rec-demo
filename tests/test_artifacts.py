from datetime import date

import polars as pl

from hmrec.artifacts import load_artifacts, pick_personas, write_artifacts
from hmrec.recommend.baseline import BaselineLists

A1 = 1005
ARTICLES = pl.DataFrame(
    {
        "article_id": [1005, 2003], "prod_name": ["Strap top", "T-shirt bra"],
        "product_type_no": [10, 20], "product_type_name": ["Vest top", "Bra"],
        "product_group_name": ["Garment Upper body", "Underwear"], "colour_group_name": ["Black", "White"],
        "department_name": ["Jersey", "Lingerie"], "index_group_name": ["Ladieswear", "Ladieswear"],
        "garment_group_name": ["Jersey Basic", "Under-, Nightwear"], "detail_desc": ["Jersey top.", None],
        "has_image": [True, False], "price_index": [17, 34],
    },
    schema_overrides={"product_type_no": pl.Int32, "price_index": pl.Int32},
)
LISTS = BaselineLists(popular=[1005, 2003], by_age={"25-34": [2003, 1005]}, by_type={10: [1005], 20: [2003]})
PERSONAS = pl.DataFrame(
    {"persona": ["persona:0", "persona:0", "persona:1"], "age": [30, 30, None],
     "article_id": [1005, 2003, 2003], "ts": [1.0, 2.0, 1.0]},
    schema_overrides={"age": pl.Int16},
)

CUTOFF = date(2020, 9, 23)
TX = pl.DataFrame(
    {
        "t_dat": [date(2020, 9, d) for d in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)],
        "customer_idx": [0, 0, 0, 1, 1, 2, 3, 3, 3, 3, 3],
        "article_id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    }
)
CUST = pl.DataFrame({"customer_idx": [0, 1, 2, 3], "age": [20, 30, 40, None]}, schema_overrides={"age": pl.Int16})


def test_roundtrip(tmp_path):
    write_artifacts(tmp_path, ARTICLES, LISTS, PERSONAS)
    a = load_artifacts(tmp_path)
    assert a.lists == LISTS and a.version == "v1"
    assert a.catalog[A1]["prod_name"] == ARTICLES.filter(pl.col("article_id") == A1)["prod_name"][0]
    assert a.article_type == {1005: 10, 2003: 20}
    age, events = a.personas["persona:0"]
    assert age == 30 and all(e.kind == "purchase" for e in events) and len(events) <= 50
    assert [e.ts for e in events] == sorted(e.ts for e in events)
    assert a.personas["persona:1"][0] is None


def test_pick_personas_bands_and_seed():
    p1 = pick_personas(TX, CUST, CUTOFF, per_band=1, min_purchases=2)
    p2 = pick_personas(TX, CUST, CUTOFF, per_band=1, min_purchases=2)
    assert p1.equals(p2)
    assert p1.group_by("persona").agg(pl.col("article_id").count())["article_id"].min() >= 2
    # 나이 40(구매 1건)과 나이 없음은 빠지고 ~24, 25-34 에서 한 명씩
    assert sorted(p1["age"].unique().to_list()) == [20, 30]
    assert p1["persona"].unique().sort().to_list() == ["persona:0", "persona:1"]
