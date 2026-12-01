"""전체 기간(SERVE_CUTOFF 기준)으로 서빙용 산출물 artifacts/v1/ 를 만든다."""
import polars as pl

from hmrec.artifacts import pick_personas, write_artifacts
from hmrec.candidates.popular import popular, popular_by_age, popular_by_type
from hmrec.config import ARTIFACTS, PARQUET, SERVE_CUTOFF
from hmrec.recommend.baseline import BaselineLists


def main() -> None:
    tx = pl.read_parquet(PARQUET / "transactions.parquet")
    customers = pl.read_parquet(PARQUET / "customers.parquet")
    articles = pl.read_parquet(PARQUET / "articles.parquet")
    lists = BaselineLists(
        popular=popular(tx, SERVE_CUTOFF),
        by_age=popular_by_age(tx, customers, SERVE_CUTOFF),
        by_type=popular_by_type(tx, articles, SERVE_CUTOFF),
    )
    personas = pick_personas(tx, customers, SERVE_CUTOFF)
    out = ARTIFACTS / "v1"
    write_artifacts(out, articles, lists, personas)
    print(f"산출물 → {out}")
    print(f"인기 {len(lists.popular)}개, 나이대 {len(lists.by_age)}개, 유형 {len(lists.by_type)}개")
    print(f"페르소나 {personas['persona'].n_unique()}명, 행동 {personas.height:,}개")


if __name__ == "__main__":
    main()
