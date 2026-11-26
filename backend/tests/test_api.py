"""HTTP API contract tests (no database required)."""

import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from main import app
from tests.conftest import make_logo, make_product, png_bytes


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _files(product=None, logo=None):
    return {
        "product_image": (
            "product.png",
            io.BytesIO(png_bytes(product or make_product())),
            "image/png",
        ),
        "logo_image": ("logo.png", io.BytesIO(png_bytes(logo or make_logo())), "image/png"),
    }


def test_health_reports_capabilities(client):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "stable_diffusion" in body["capabilities"]
    assert "X-Request-ID" in res.headers


def test_rules_and_formats(client):
    rules = client.get("/rules").json()
    assert "Only at Tesco" in rules["tesco_tags"]
    formats = client.get("/formats").json()["formats"]
    assert {f["key"] for f in formats} >= {"facebook_feed", "instagram_story"}


def test_compliance_check_scores_copy(client):
    spec = json.dumps({"main_message": "Win a prize", "sub_message": "Only £2"})
    body = client.post("/compliance-check", data={"spec": spec}).json()
    assert body["status"] == "blocked" and body["fixes"]["headline"]["rewritten"]


def test_compliance_check_rejects_bad_json(client):
    assert client.post("/compliance-check", data={"spec": "{not json"}).status_code == 422


def test_suggest_headlines_and_fix(client):
    body = client.post("/suggest-headlines", data={"category": "beverage"}).json()
    assert body["suggestions"]
    fix = client.post("/suggest-fix", data={"text": "Best deal ever"}).json()
    assert fix["changes"]


def test_remove_bg_returns_transparent_png(client):
    img = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
    for x in range(30, 70):
        for y in range(30, 70):
            img.putpixel((x, y), (255, 0, 0, 255))
    res = client.post(
        "/remove-bg", files={"image": ("t.png", io.BytesIO(png_bytes(img)), "image/png")}
    )
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    out = Image.open(io.BytesIO(res.content)).convert("RGBA")
    assert out.getpixel((0, 0))[3] == 0 and out.getpixel((50, 50))[:3] == (255, 0, 0)


def test_extract_palette(client):
    res = client.post(
        "/extract-palette",
        files={"image": ("p.png", io.BytesIO(png_bytes(make_product())), "image/png")},
    )
    assert res.status_code == 200
    assert all(c["hex"].startswith("#") for c in res.json()["colors"])


def test_upload_guards(client):
    bad = client.post(
        "/generate-images",
        data={"spec": json.dumps({"main_message": "A", "sub_message": "B"})},
        files={
            "product_image": ("x.txt", io.BytesIO(b"not an image"), "text/plain"),
            "logo_image": ("logo.png", io.BytesIO(png_bytes(make_logo())), "image/png"),
        },
    )
    assert bad.status_code == 415


@pytest.mark.slow
def test_generate_images_single_format(client):
    spec = {
        "main_message": "Taste the Season",
        "sub_message": "Crafted with care",
        "tesco_tag": "Only at Tesco",
    }
    res = client.post(
        "/generate-images",
        data={"spec": json.dumps(spec), "formats": "facebook_feed"},
        files=_files(),
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["validation"]["valid"] and "facebook_feed" in body
    assert body["facebook_feed"]["sizes_kb"]["png"] <= 500
    assert body["validation"]["request_id"]


@pytest.mark.slow
def test_autopilot_from_minimal_input(client):
    res = client.post("/autopilot", data={"formats": "facebook_feed"}, files=_files())
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["autopilot"]["headline"] and body["spec"]["main_message"]
    assert body["validation"]["valid"], body["validation"]["errors"]


@pytest.mark.slow
def test_campaign_pack_zip(client):
    spec = {
        "main_message": "Taste the Season",
        "sub_message": "Crafted with care",
        "tesco_tag": "Only at Tesco",
    }
    res = client.post(
        "/campaign-pack",
        data={"spec": json.dumps(spec), "formats": "facebook_feed"},
        files=_files(),
    )
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(res.content)) as zf:
        names = set(zf.namelist())
        assert {
            "facebook_feed.png",
            "facebook_feed.jpg",
            "manifest.json",
            "compliance_report.json",
        } <= names
        report = json.loads(zf.read("compliance_report.json"))
        assert report["overall_pass"] is True


def test_campaign_pack_rejects_non_compliant(client):
    spec = {"main_message": "Win a prize", "sub_message": "Only £2"}
    res = client.post("/campaign-pack", data={"spec": json.dumps(spec)}, files=_files())
    assert res.status_code == 422 and "validation" in res.json()


def test_ai_generate_unavailable_without_sd(client):
    res = client.post("/ai-generate", data={"prompt": "warm cream backdrop"})
    assert res.status_code == 503


def test_metrics_endpoint(client):
    assert "counters" in client.get("/metrics").json()
    prom = client.get("/metrics", params={"format": "prometheus"})
    assert prom.status_code == 200 and "creo_uptime_seconds" in prom.text


def test_protected_routes_require_token(client):
    assert client.get("/users/me").status_code == 401
    assert client.get("/cloud-images").status_code == 401
