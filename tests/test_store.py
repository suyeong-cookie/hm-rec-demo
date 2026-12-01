import fakeredis
import pytest

from hmrec.serving.store import EventStore
from hmrec.types import Event


@pytest.fixture
def r():
    return fakeredis.FakeRedis()


@pytest.fixture
def store(r):
    return EventStore(r)


def test_order_and_trim(store):
    for i in range(60):
        store.add("u1", Event(i, "click", float(i)))
    ev = store.recent("u1")
    assert len(ev) == 50 and ev[0].article_id == 10 and ev[-1].article_id == 59


def test_roundtrip_fields(store):
    store.add("u1", Event(7, "cart", 12.5))
    assert store.recent("u1") == [Event(7, "cart", 12.5)]


def test_ttl_set_for_every_uid(store, r):
    store.add("u1", Event(1, "click", 1.0))
    store.add("persona:0:abc", Event(2, "click", 1.0))
    assert 0 < r.ttl("ev:u1") <= 86400 and 0 < r.ttl("ev:persona:0:abc") <= 86400


def test_unknown_uid_empty(store):
    assert store.recent("nobody") == []
