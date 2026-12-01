// 상세 화면의 장바구니·구매 버튼: 행동을 보내고 알림만 띄운다. 홈으로 가면 추천이 바뀐 걸 볼 수 있다.
const uid = document.body.dataset.uid;
document.querySelectorAll("button[data-kind]").forEach((b) => {
  b.addEventListener("click", async () => {
    const res = await fetch("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ uid, article_id: Number(b.dataset.aid), kind: b.dataset.kind }),
    });
    const t = document.querySelector(".toast");
    t.hidden = false;
    t.textContent = res.ok ? (b.dataset.kind === "cart" ? "장바구니에 담았습니다" : "구매했습니다") : "저장하지 못했습니다";
  });
});
