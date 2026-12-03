"""FastAPI sidecar 端点测试（Plan B 桥接）。

不跑 lifespan（不装载真实 store/向量库）——每个用例直改 _STATE 注入替身；
设置写盘用 monkeypatch 把 ENV_PATH 指到 tmp_path，不碰真实 .env。
真实 LLM 调用全部 monkeypatch（analyze.run_analysis / qa.answer）。
"""
import pytest
from fastapi.testclient import TestClient

from src.lib import api

FAKE_RESULT = {
    "exposure": {"company_name": "欣旺达电子股份有限公司", "company_id": "300207.SZ",
                 "as_of": "2025", "commodity": "碳酸锂", "direction": "买入",
                 "direction_code": "INPUT_COST", "c1": 0.0417, "c2": 0.1667,
                 "red_line_status": "clear"},
    "matches": [], "referenceable": [], "not_referenceable": [], "background": [],
    "advice": "建议：……（经营者语言）", "data_gaps": ["案例方 德方纳米：名义金额未披露"],
}


@pytest.fixture()
def client(monkeypatch):
    api._STATE["store"] = {"companies": [{"company_id": "300769.SZ"}]}
    api._STATE["collection"] = None
    monkeypatch.setattr(api.analyze, "run_analysis",
                        lambda form, store, llm=None, audience="analyst": dict(FAKE_RESULT))
    monkeypatch.setattr(api.qa, "answer",
                        lambda q, store, collection=None, llm=None:
                        {"answer": "回答正文", "sources": ["deriv_notes:688275.SH:2025"],
                         "data_gaps": []})
    return TestClient(api.app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["companies"] == 1
    assert body["vector"] is False


def test_analyze_returns_dual_reports(client):
    fields = {"company_id": "300207.SZ", "company_name": "欣旺达电子股份有限公司",
              "main_business": "消费类锂离子电池模组研发制造", "direction": "买入",
              "lithium_dependence": "主原料", "lithium_cost_ratio": 0.35,
              "revenue_100m": 130.0, "cost_total_100m": 120.0,
              "procurement_mode": "混合", "notional_end_100m": 5.0,
              "notional_purchased_100m": 20.0, "futures_ratio": 0.85,
              "hedge_years_disclosed": 3, "hedge_years_required": 3,
              "debt_ratio": 0.58, "gross_margin": 0.10, "ocf_to_revenue": 0.05,
              "as_of": "2025"}
    r = client.post("/api/analyze", json={"audience": "boss", "fields": fields})
    body = r.json()
    assert r.status_code == 200
    assert body["report_boss"] != body["report_analyst"]
    assert "反面教材" in body["report_analyst"] or "不可参照" in body["report_analyst"]


def test_analyze_rejects_unknown_audience(client):
    r = client.post("/api/analyze", json={"audience": "ceo", "fields": {}})
    assert r.status_code == 400


def test_analyze_rejects_invalid_form(client):
    r = client.post("/api/analyze",
                    json={"audience": "analyst",
                          "fields": {"company_id": "300207.SZ", "direction": "套利"}})
    assert r.status_code == 400 and "表单校验失败" in r.json()["detail"]


def test_ask_shape(client):
    r = client.post("/api/ask", json={"question": "万润和裕能像不像？"})
    body = r.json()
    assert r.status_code == 200
    assert list(body) == ["answer", "sources", "data_gaps"]


def test_settings_get_masks_key(client):
    r = client.get("/api/settings")
    body = r.json()
    assert r.status_code == 200
    assert set(body) == {"api_key_configured", "model", "base_url"}
    assert "sk-" not in r.text   # 密钥不回显


def test_settings_post_upserts_env(client, monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    monkeypatch.setattr(api, "ENV_PATH", env_file)
    r = client.post("/api/settings",
                    json={"model": "glm-4-flash",
                          "base_url": "https://open.bigmodel.cn/api/paas/v4"})
    assert r.status_code == 200 and r.json()["updated"] == ["LLM_MODEL", "LLM_BASE_URL"]
    content = env_file.read_text(encoding="utf-8")
    assert "LLM_MODEL=glm-4-flash" in content
    # 二次写入替换而非追加（幂等 upsert）
    client.post("/api/settings", json={"model": "deepseek-chat"})
    assert env_file.read_text(encoding="utf-8").count("LLM_MODEL=") == 1
