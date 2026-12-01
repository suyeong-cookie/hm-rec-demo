"""H&M 대회와 같은 MAP@12."""


def ap_at_k(pred: list[int], truth: set[int], k: int = 12) -> float:
    if not truth:
        return 0.0
    hits, score, seen = 0, 0.0, set()
    for i, p in enumerate(pred[:k]):
        if p in truth and p not in seen:
            hits += 1
            score += hits / (i + 1)
        seen.add(p)
    return score / min(len(truth), k)


def map_at_k(preds: dict[int, list[int]], truth: dict[int, set[int]], k: int = 12) -> float:
    """정답이 있는 고객 전체의 평균. 예측이 없는 고객은 0점."""
    if not truth:
        return 0.0
    return sum(ap_at_k(preds.get(c, []), t, k) for c, t in truth.items()) / len(truth)
