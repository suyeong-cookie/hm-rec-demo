"""사용자별 최근 행동을 Redis 리스트에 둔다. 키 ev:{uid}, 나이는 age:{uid}."""
import json

import redis

from hmrec.config import MAX_EVENTS
from hmrec.types import Event

PERSONA_PREFIX = "persona:"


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
        if not uid.startswith(PERSONA_PREFIX):
            p.expire(key, self.ttl_s)
        p.execute()

    def recent(self, uid: str) -> list[Event]:
        raw = self.r.lrange(f"ev:{uid}", 0, self.max_events - 1)
        return [Event(a, k, t) for a, k, t in (json.loads(x) for x in reversed(raw))]

    def get_age(self, uid: str) -> int | None:
        v = self.r.get(f"age:{uid}")
        return int(v) if v is not None else None

    def load_personas(self, personas: dict[str, tuple[int | None, list[Event]]]) -> None:
        p = self.r.pipeline()
        for uid, (age, events) in personas.items():
            p.delete(f"ev:{uid}", f"age:{uid}")
            evs = events[-self.max_events:]
            if evs:
                p.lpush(f"ev:{uid}", *[self._dump(e) for e in evs])
            if age is not None:
                p.set(f"age:{uid}", age)
        p.execute()
