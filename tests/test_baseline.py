from datetime import date

import polars as pl

from hmrec.candidates.popular import popular, popular_by_age, popular_by_type
from hmrec.candidates.repurchase import recent_purchases
from hmrec.recommend.baseline import BaselineLists, BaselineRecommender
from hmrec.types import Event, Rec, age_band

# 유형 3개(10, 20, 30), 유형마다 상품 20개
TYPES = {10: list(range(1000, 1020)), 20: list(range(2000, 2020)), 30: list(range(3000, 3020))}
ART_TYPE = {a: t for t, items in TYPES.items() for a in items}
POPULAR = [a for trio in zip(*TYPES.values()) for a in trio]  # 1000, 2000, 3000, 1001, ...
LISTS = BaselineLists(
    popular=POPULAR,
    by_age={"45-54": POPULAR[::-1], "25-34": POPULAR[1:] + POPULAR[:1]},
    by_type=TYPES,
)
A1, B1 = 1005, 2003
TYPE_X, TYPE_X_ITEM, TYPE_Y_ITEM = 10, 1000, 2000

rec = BaselineRecommender(LISTS, ART_TYPE)


def test_new_visitor_gets_popular():
    recs = rec.recommend([], None)
    assert [r.article_id for r in recs] == LISTS.popular[:12]
    assert {r.reason for r in recs} == {"인기"}


def test_click_moves_type_to_front():
    recs = rec.recommend([Event(A1, "click", 1.0)], None)
    assert recs[0].reason == "본 상품과 같은 유형 인기"
    assert ART_TYPE[recs[0].article_id] == ART_TYPE[A1]


def test_clicked_item_not_recommended_and_no_duplicates():
    ev = [Event(A1, "click", float(t)) for t in range(5)]
    ids = [r.article_id for r in rec.recommend(ev, None)]
    assert A1 not in ids and len(ids) == len(set(ids)) == 12


def test_repurchase_first():
    recs = rec.recommend([Event(B1, "purchase", 1.0)], "25-34")
    assert recs[0] == Rec(B1, "재구매", recs[0].score)


def test_age_band_used():
    recs = rec.recommend([], "45-54")
    assert recs[0].article_id == LISTS.by_age["45-54"][0] and recs[0].reason == "나이대 인기"


def test_only_last_50_events_used():
    old = [Event(TYPE_X_ITEM, "click", 0.0)]
    new = [Event(TYPE_Y_ITEM, "click", float(t)) for t in range(1, 51)]
    types = {ART_TYPE[r.article_id] for r in rec.recommend(old + new, None)}
    assert TYPE_X not in types


def test_two_recent_types_alternate():
    ev = [Event(A1, "click", 1.0), Event(B1, "click", 2.0)]
    types = [ART_TYPE[r.article_id] for r in rec.recommend(ev, None)[:4]]
    assert types == [20, 10, 20, 10]


def test_score_is_rank_reciprocal():
    assert [r.score for r in rec.recommend([], None)[:3]] == [1.0, 0.5, 1 / 3]


def test_age_band_edges():
    assert age_band(None) == "unknown" and age_band(24) == "~24" and age_band(25) == "25-34"
    assert age_band(44) == "35-44" and age_band(54) == "45-54" and age_band(55) == "55~"


def test_recent_purchases_newest_first_dedup():
    ev = [Event(1, "purchase", 1.0), Event(2, "click", 2.0), Event(3, "purchase", 3.0), Event(1, "purchase", 4.0)]
    assert recent_purchases(ev, 5) == [1, 3]


TX = pl.DataFrame(
    {
        "t_dat": [date(2020, 9, 1), date(2020, 9, 10), date(2020, 9, 10), date(2020, 9, 11), date(2020, 9, 12), date(2020, 9, 16)],
        "customer_idx": [0, 0, 1, 1, 2, 2],
        "article_id": [7, 5, 6, 6, 5, 9],
    }
)
CUST = pl.DataFrame({"customer_idx": [0, 1, 2], "age": [20, 30, None]}, schema_overrides={"age": pl.Int16})
ARTS = pl.DataFrame({"article_id": [5, 6, 7, 9], "product_type_no": [10, 10, 20, 20]}, schema_overrides={"product_type_no": pl.Int32})


def test_popular_window_and_tiebreak():
    # 09-09 ~ 09-15 만 센다: 5 두 번, 6 두 번 → 같으면 번호 순. 7(09-01)과 9(09-16)는 창 밖.
    assert popular(TX, date(2020, 9, 16), days=7) == [5, 6]


def test_popular_by_age():
    assert popular_by_age(TX, CUST, date(2020, 9, 16)) == {"~24": [5], "25-34": [6], "unknown": [5]}


def test_popular_by_type():
    assert popular_by_type(TX, ARTS, date(2020, 9, 16)) == {10: [5, 6]}
