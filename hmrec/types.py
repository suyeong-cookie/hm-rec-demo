"""오프라인과 서빙이 같이 쓰는 자료형."""
from dataclasses import dataclass
from typing import Literal

Kind = Literal["click", "cart", "purchase"]
KINDS: tuple[str, ...] = ("click", "cart", "purchase")


@dataclass(frozen=True)
class Event:
    article_id: int
    kind: Kind
    ts: float


@dataclass(frozen=True)
class Rec:
    article_id: int
    reason: str
    score: float


def age_band(age: int | None) -> str:
    if age is None:
        return "unknown"
    if age < 25:
        return "~24"
    if age < 35:
        return "25-34"
    if age < 45:
        return "35-44"
    if age < 55:
        return "45-54"
    return "55~"
