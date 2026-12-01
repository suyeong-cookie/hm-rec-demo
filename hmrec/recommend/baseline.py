"""기준선 추천기. 오프라인 평가와 서빙이 이 함수 하나를 같이 부른다."""
from dataclasses import dataclass

from hmrec.candidates.repurchase import recent_purchases
from hmrec.config import K, MAX_EVENTS
from hmrec.types import Event, Rec

R_REPURCHASE = "재구매"
R_SAME_TYPE = "본 상품과 같은 유형 인기"
R_AGE = "나이대 인기"
R_POPULAR = "인기"


@dataclass
class BaselineLists:
    popular: list[int]
    by_age: dict[str, list[int]]
    by_type: dict[int, list[int]]


class BaselineRecommender:
    def __init__(self, lists: BaselineLists, article_type: dict[int, int], n_repurchase: int = 4, n_recent_types: int = 5):
        self.lists = lists
        self.article_type = article_type
        self.n_repurchase = n_repurchase
        self.n_recent_types = n_recent_types

    def _recent_types(self, events: list[Event]) -> list[int]:
        types: list[int] = []
        for e in reversed(events):
            if len(types) >= self.n_recent_types:
                break
            t = self.article_type.get(e.article_id)
            if t is not None and t not in types:
                types.append(t)
        return types

    def recommend(self, events: list[Event], age_band: str | None, k: int = K) -> list[Rec]:
        events = events[-MAX_EVENTS:]
        picked: list[tuple[int, str]] = []
        used: set[int] = set()

        for aid in recent_purchases(events, self.n_repurchase):
            picked.append((aid, R_REPURCHASE))
            used.add(aid)

        skip = used | {e.article_id for e in events if e.kind in ("click", "cart")}

        def take(aid: int, reason: str) -> None:
            picked.append((aid, reason))
            used.add(aid)
            skip.add(aid)

        # 최근 본 유형들의 인기 목록에서 돌아가며 하나씩
        queues = [iter(self.lists.by_type.get(t, [])) for t in self._recent_types(events)]
        while queues and len(picked) < k:
            for q in list(queues):
                if len(picked) >= k:
                    break
                aid = next((a for a in q if a not in skip), None)
                if aid is None:
                    queues.remove(q)
                else:
                    take(aid, R_SAME_TYPE)

        fills = [(self.lists.popular, R_POPULAR)]
        if age_band and age_band != "unknown" and age_band in self.lists.by_age:
            fills.insert(0, (self.lists.by_age[age_band], R_AGE))
        for items, reason in fills:
            for aid in items:
                if len(picked) >= k:
                    break
                if aid not in skip:
                    take(aid, reason)

        return [Rec(aid, reason, 1 / (i + 1)) for i, (aid, reason) in enumerate(picked[:k])]
