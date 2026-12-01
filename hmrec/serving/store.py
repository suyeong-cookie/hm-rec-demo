"""방문자별 최근 행동을 Redis 리스트에 둔다(키 ev:{uid}, 하루 뒤 사라짐).
페르소나의 실제 구매 기록은 Redis 가 아니라 산출물(메모리)에서 읽기 전용으로 쓴다."""
import json

import redis

from hmrec.config import MAX_EVENTS
from hmrec.types import Event


class EventStore:
    def __init__(self, client: redis.Redis, max_events: int = MAX_EVENTS, ttl_s: int = 86400):
        self.r = client
        self.max_events = max_events
        self.ttl_s = ttl_s

    @staticmethod
    def _dump(ev: Event) -> str:
        return json.dumps([ev.article_id, ev.kind, ev.ts])

    def add(self, uid: str, ev: Event) -> None:
        key = f"ev:{uid}"
        p = self.r.pipeline()
        p.lpush(key, self._dump(ev))
        p.ltrim(key, 0, self.max_events - 1)
        p.expire(key, self.ttl_s)
        p.execute()

    def recent(self, uid: str) -> list[Event]:
        raw = self.r.lrange(f"ev:{uid}", 0, self.max_events - 1)
        return [Event(a, k, t) for a, k, t in (json.loads(x) for x in reversed(raw))]
