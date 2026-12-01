import re

from tests.conftest import A1, NO_IMAGE_AID, TYPE_NO_WITH_SLASH


def rec_ids(html: str) -> list[int]:
    return [int(x) for x in re.findall(r'class="rec-card" href="/item/(\d+)"', html)]


def test_home_sets_cookie_and_shows_12_recs(client):
    r = client.get("/")
    assert "uid" in r.cookies and r.text.count('class="rec-card"') == 12
    assert r.text.count('class="pop-card"') == 12


def test_item_view_records_click_and_home_changes(client):
    client.get(f"/item/{A1}")
    home = client.get("/").text
    assert "본 상품과 같은 유형 인기" in home
    assert f"/item/{A1}" in home.split('id="history"')[1]  # 내 행동 기록에 보임


def test_personas_differ(client):
    a = client.get("/persona/persona:0", follow_redirects=True).text
    b = client.get("/persona/persona:1", follow_redirects=True).text
    assert rec_ids(a) and rec_ids(a) != rec_ids(b)


def test_unknown_persona_404(client):
    assert client.get("/persona/persona:999").status_code == 404


def test_reset_gives_new_uid(client):
    client.get("/persona/persona:0")
    client.get("/reset")
    assert not client.cookies.get("uid").startswith("persona:")


def test_missing_image_page_renders(client):
    assert "/static/noimg.svg" in client.get(f"/item/{NO_IMAGE_AID}").text


def test_unknown_item_404(client):
    assert client.get("/item/999999999").status_code == 404


def test_type_page_by_number(client):
    r = client.get(f"/type/{TYPE_NO_WITH_SLASH}")
    assert r.status_code == 200 and "Underwear/nightwear" in r.text
    assert client.get("/type/999").status_code == 404


def test_cart_shows_carted_until_purchased(client):
    client.get("/")
    uid = client.cookies.get("uid")
    client.post("/api/events", json={"uid": uid, "article_id": A1, "kind": "cart"})
    assert f"/item/{A1}" in client.get("/cart").text
    client.post("/api/events", json={"uid": uid, "article_id": A1, "kind": "purchase"})
    assert f"/item/{A1}" not in client.get("/cart").text


def test_debug_panel_shows_timings(client):
    html = client.get("/").text
    assert 'class="debug"' in html and "read_events" in html and "baseline-v1" in html
