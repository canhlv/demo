"""Acceptance for the public trend landing page and its mission artifacts."""
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path


class LandingMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.clip_urls = []
        self.links = set()

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag in {"video", "source"} and data.get("src"):
            self.clip_urls.append(data["src"])
        if tag == "a" and data.get("href"):
            self.links.add(data["href"])


def test_landing_displays_verified_catalog_and_both_local_videos(tmp_path):
    from app import create_app

    assets = Path(__file__).resolve().parents[1] / "static" / "trend-landing"
    evidence = json.loads((assets / "catalog.json").read_text(encoding="utf-8"))
    app = create_app({
        "SECRET_KEY": "local-landing-test",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'db.sqlite').as_posix()}",
        "TESTING": True,
    })
    client = app.test_client()
    response = client.get("/trend-landing/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    markup = LandingMarkup()
    markup.feed(html)
    assert len({p["product"] for p in evidence["products"]}) >= 10
    from html import unescape

    visible = unescape(html)
    for product in evidence["products"]:
        assert product["product"] in visible
        assert product["url"] in markup.links
    assert sorted(markup.clip_urls) == [
        "/static/trend-landing/video-part-1.mp4", "/static/trend-landing/video-part-2.mp4",
    ]
    for clip in evidence["video"]:
        media = client.get(f"/static/trend-landing/video-part-{clip['part']}.mp4")
        assert media.status_code == 200 and media.mimetype == "video/mp4"
        assert hashlib.sha256(media.data).hexdigest() == clip["sha256"]
