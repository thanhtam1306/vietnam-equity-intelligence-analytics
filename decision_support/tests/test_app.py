"""
Kiểm thử tầng Web API Flask (`decision_support/app.py`).
"""

import pytest

from decision_support.app import app


@pytest.fixture()
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_index_page_renders_clean_light_ui(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "VN30 Analytics" in html
    assert 'class="brand-logo"' in html
    assert 'rel="icon"' in html
    assert "Tra cứu dữ liệu" in html
    assert "Thử nghiệm tỷ trọng danh mục" in html
    assert "Quy định &amp; Văn bản" in html


def test_brand_logo_and_favicon_assets(client):
    for path in ("/static/img/logo.svg", "/static/img/favicon.svg", "/favicon.ico"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert "svg" in resp.mimetype
        body = resp.get_data(as_text=True)
        assert "<svg" in body
        assert "viewBox=" in body


def test_api_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["trading_days"] == 246


def test_api_init(client):
    resp = client.get("/api/init")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["metadata"]["tickers"]) == 30
    assert len(data["metadata"]["sectors"]) == 9
    assert len(data["metadata"]["policies"]) == 10
    assert data["kpis"]["total_turnover_t"] == pytest.approx(2449.45, abs=0.05)
    assert data["initial_result"]["status"] == "ok"
    assert len(data["initial_simulation"]["groups"]) == 4


def test_api_kpis_filtered(client):
    resp = client.post("/api/kpis", json={"filters": {"sector": "Ngân hàng"}})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["kpis"]["total_turnover_t"] > 0


def test_api_investigate_and_simulate(client):
    resp = client.post(
        "/api/investigate",
        json={"question": "Top 10 mã dẫn đầu thanh khoản VN30?", "filters": {}},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["total_rows"] == 10
    assert data["chart"]["type"] == "hbar"

    sim_resp = client.post(
        "/api/simulate",
        json={
            "w_core_bank": 50,
            "w_value_nonbank": 20,
            "w_growth_retail": 15,
            "w_cash": 15,
            "total_capital_bn": 150,
        },
    )
    assert sim_resp.status_code == 200
    sim = sim_resp.get_json()["simulation"]
    assert sim["equity_weight_pct"] == pytest.approx(85.0, abs=0.1)
    assert sim["cash_weight_pct"] == pytest.approx(15.0, abs=0.1)
