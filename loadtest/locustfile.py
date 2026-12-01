"""가상 방문자: 추천 받기 5, 추천 중 하나 클릭 3, 장바구니 1. 사진·HTML 은 요청하지 않고 /api/* 만 친다."""
import random
import uuid

from locust import HttpUser, between, task


class VisitorUser(HttpUser):
    wait_time = between(0.2, 1.0)

    def on_start(self) -> None:
        self.uid = uuid.uuid4().hex
        self.last: list[int] = []

    def _recommend(self) -> None:
        with self.client.get("/api/recommend", params={"uid": self.uid}, name="/api/recommend", catch_response=True) as r:
            if r.status_code == 200:
                self.last = [i["article_id"] for i in r.json()["items"]]
                r.success()
            else:
                r.failure(f"status {r.status_code}")

    def _act(self, kind: str) -> None:
        if not self.last:
            self._recommend()
            return
        self.client.post("/api/events", json={"uid": self.uid, "article_id": random.choice(self.last), "kind": kind},
                         name="/api/events")
        self._recommend()

    @task(5)
    def home(self) -> None:
        self._recommend()

    @task(3)
    def click(self) -> None:
        self._act("click")

    @task(1)
    def cart(self) -> None:
        self._act("cart")
