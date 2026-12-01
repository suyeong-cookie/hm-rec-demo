"""재구매 후보: 본인이 산 상품, 최근 것부터."""
from hmrec.types import Event


def recent_purchases(events: list[Event], k: int) -> list[int]:
    out: list[int] = []
    for e in reversed(events):
        if len(out) >= k:
            break
        if e.kind == "purchase" and e.article_id not in out:
            out.append(e.article_id)
    return out
