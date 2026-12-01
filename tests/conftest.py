"""API·화면 시험용 작은 산출물. 유형 3개 × 상품 20개, 사진 없는 상품 1개, 이름에 '/' 가 든 유형 1개."""
import fakeredis
import polars as pl
import pytest
from fastapi.testclient import TestClient

from hmrec.artifacts import write_artifacts
from hmrec.recommend.baseline import BaselineLists

TYPES = {10: list(range(1000, 1020)), 20: list(range(2000, 2020)), 30: list(range(3000, 3020))}
TYPE_NAMES = {10: "Vest top", 20: "Bra", 30: "Underwear/nightwear"}
TYPE_NO_WITH_SLASH = 30
POPULAR = [a for trio in zip(*TYPES.values()) for a in trio]
A1 = 1005
NO_IMAGE_AID = 2001  # 인기 목록 앞쪽(5번째)에 있음


@pytest.fixture(scope="session")
def artifacts_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("artifacts")
    ids = [a for items in TYPES.values() for a in items]
    t_of = {a: t for t, items in TYPES.items() for a in items}
    articles = pl.DataFrame(
        {
            "article_id": ids,
            "prod_name": [f"상품 {a}" for a in ids],
            "product_type_no": [t_of[a] for a in ids],
            "product_type_name": [TYPE_NAMES[t_of[a]] for a in ids],
            "product_group_name": ["Garment"] * len(ids),
            "colour_group_name": ["Black"] * len(ids),
            "department_name": ["Dept"] * len(ids),
            "index_group_name": ["Ladieswear"] * len(ids),
            "garment_group_name": ["Jersey"] * len(ids),
            "detail_desc": ["desc"] * len(ids),
            "has_image": [a != NO_IMAGE_AID for a in ids],
            "price_index": [17] * len(ids),
        },
        schema_overrides={"product_type_no": pl.Int32, "price_index": pl.Int32},
    )
    lists = BaselineLists(popular=POPULAR, by_age={"25-34": POPULAR[::-1]}, by_type=TYPES)
    personas = pl.DataFrame(
        {
            "persona": ["persona:0"] * 3 + ["persona:1"] * 3,
            "age": [30] * 3 + [50] * 3,
            "article_id": [1001, 1002, 1003, 3001, 3002, 3003],
            "ts": [1.0, 2.0, 3.0, 1.0, 2.0, 3.0],
        },
        schema_overrides={"age": pl.Int16},
    )
    write_artifacts(d, articles, lists, personas)
    return d


@pytest.fixture
def app(artifacts_dir, tmp_path):
    from hmrec.serving.app import create_app

    images = tmp_path / "images"
    images.mkdir()
    return create_app(artifacts_dir, fakeredis.FakeRedis(), images)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def store(app):
    return app.state.store


@pytest.fixture
def art_type(app):
    return app.state.art.article_type
