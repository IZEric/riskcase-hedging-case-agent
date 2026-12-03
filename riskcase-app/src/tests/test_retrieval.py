# src/tests/test_retrieval.py
import pytest

from src.lib.retrieval import retrieve, route_question


@pytest.fixture(autouse=True)
def _no_real_embed(monkeypatch):
    # 向量路不真调 ollama：retrieve 内部查询嵌入统一替换为确定性桩
    # （对齐 test_ingest.py 对 src.lib.ingest.embed_text 的替换做法）
    monkeypatch.setattr("src.lib.retrieval._embed", lambda text: [0.0] * 1024)


def test_route_classes():
    assert route_question("万润和裕能像不像") == "similarity"
    assert route_question("碳酸锂价格涨了怎么办") == "market"
    assert route_question("万润的期末覆盖率是多少") == "hedge"
    assert route_question("德方纳米的主营是什么") == "profile"
    assert route_question("帮我看看这个案例") == "general"


def test_structured_retrieve_hits_company(store):
    hits = retrieve("万润的期末覆盖率是多少", store)
    assert any("688275" in h["source_id"] for h in hits)
    assert any(("覆盖率" in h["text"]) or ("名义" in h["text"]) for h in hits)


def test_vector_path_passthrough(store):
    class FakeCol:
        def query(self, **kw):
            return {"documents": [["块文本"]],
                    "metadatas": [[{"company_id": "301358.SZ", "filename": "a.pdf", "chunk_id": "c1"}]],
                    "ids": [["announcements:301358.SZ:a.pdf#chunk1"]]}
    hits = retrieve("套保额度", store, collection=FakeCol())
    assert any(h["source_id"].startswith("announcements:") for h in hits)


# ---- 以下为 Controller 裁定条款的绑定测试 ----


class RecordingCol:
    """记录 query 入参、并还原真实入库形态（ids 为哈希、出处靠 metadata.chunk_id）的假 collection。"""

    def __init__(self):
        self.kwargs: dict | None = None

    def query(self, **kw):
        self.kwargs = kw
        return {
            "documents": [["块文本"] * 10],
            "metadatas": [[{"company_id": "688275.SH", "filename": "a.pdf", "chunk_id": f"688275.SH:a.pdf#chunk{i}"} for i in range(10)]],
            "ids": [[f"sha1stub{i}" for i in range(10)]],
        }


def test_vector_filters_by_locked_company(store):
    # 裁定 4：识别出公司必须按 company_id 过滤（万润语料占全库 92% 块数）。
    # 用 profile 问法：结构化只占 1 条，向量路才有机会进入合并结果
    col = RecordingCol()
    hits = retrieve("万润的档案", store, collection=col)
    assert col.kwargs["where"] == {"company_id": {"$in": ["688275.SH"]}}
    assert col.kwargs["n_results"] == 5
    # 真 Chroma 的 ids 是哈希：出处优先用 metadata.chunk_id 还原 announcements:公司:文件#块；
    # 结构化 1 条 + 向量路配额 3 → 恰好保留前 3 块
    vector_ids = [h["source_id"] for h in hits if h["source_type"] == "announcements"]
    assert vector_ids == [f"announcements:688275.SH:a.pdf#chunk{i}" for i in range(3)]


def test_vector_unfiltered_without_company(store):
    # 裁定 4：未识别公司 → 全库查询不过滤
    col = RecordingCol()
    retrieve("套保额度", store, collection=col)
    assert "where" not in col.kwargs


def test_quota_structured_first(store):
    # 裁定（2026-12-01 修订）：双路合并按路配额 结构化 ≤5 / 向量 ≤3，总量 ≤8；
    # 结构化路优先保留。profile 结构化仅 1 条，向量路补满自身 3 条配额
    col = RecordingCol()
    hits = retrieve("德方纳米的主营是什么", store, collection=col)
    assert len(hits) == 4
    assert hits[0]["source_id"] == "companies:300769.SZ"
    assert hits[0]["source_type"] == "companies"
    assert sum(1 for h in hits if h["source_type"] == "announcements") == 3  # 向量路配额 3


def test_quota_keeps_vector_slots_when_structured_full(store):
    # 裁定修订动机：hedge 结构化 8 条占满也不再挤空向量路——覆盖率答案保住公告语境
    class ThreeChunkCol:
        def query(self, **kw):
            return {
                "documents": [["公告块一", "公告块二", "公告块三"]],
                "metadatas": [[{"company_id": "688275.SH", "chunk_id": f"688275.SH:套保公告.pdf#chunk{i}"} for i in range(3)]],
                "ids": [["stub1", "stub2", "stub3"]],
            }

    hits = retrieve("万润的期末覆盖率是多少", store, collection=ThreeChunkCol())
    assert len(hits) == 8
    assert hits[0]["source_id"] == "deriv_notes:688275.SH:2025"  # brief 锚点：首条 deriv 行不变
    assert [h["source_type"] for h in hits[:5]] == ["deriv_notes", "deriv_notes", "deriv_notes", "financials", "financials"]
    assert all(h["source_type"] == "announcements" for h in hits[5:])
    assert sum(1 for h in hits if h["source_type"] == "announcements") == 3


def test_single_path_structured_keeps_cap8(store):
    # 路配额只约束双路合并：collection=None 仅结构化路时仍受 brief 总量上限 8
    hits = retrieve("万润的期末覆盖率是多少", store)
    assert len(hits) == 8
    assert all(h["source_type"] in ("deriv_notes", "financials") for h in hits)


def test_multi_company_both_fetched(store):
    # 裁定 2：多家命中全部锁定，两家片段都取回
    hits = retrieve("万润和裕能像不像", store)
    ids = " ".join(h["source_id"] for h in hits)
    assert "688275" in ids and "301358" in ids


def test_route_precedence_similarity_over_hedge(store):
    # 裁定 1：匹配顺序 similarity → market → hedge → profile → general，先匹配先得
    assert route_question("万润和裕能像不像，覆盖率差多少") == "similarity"


def test_no_company_yields_gap_hit(store):
    # brief Step 3：未识别公司 → 空 + 缺口提示（用一条 gap 型 hit 表达）
    hits = retrieve("这个案例的教训是什么", store)
    assert len(hits) == 1
    assert hits[0]["source_type"] == "gap"


def test_market_route_has_no_structured_rows(store):
    # 裁定 3：market 类 v1 库无行情表 → 结构化返回空，缺口由上层算
    hits = retrieve("碳酸锂价格涨了怎么办", store, collection=None)
    assert hits == []


def test_hit_shape_is_exact(store):
    # hit 结构恒为 {text, source_id, source_type}
    hits = retrieve("万润的期末覆盖率是多少", store)
    assert hits and all(set(h) == {"text", "source_id", "source_type"} for h in hits)
    assert hits[0]["source_id"] == "deriv_notes:688275.SH:2025"


def test_vector_failure_keeps_structured_hits(store, monkeypatch):
    """向量路降级（2026-12-03 负责人实测反馈）：Ollama 挂掉只丢向量路，
    结构化结果保留 + 附降级 gap 说明。"""
    import src.lib.retrieval as rmod

    def boom(*args, **kwargs):
        raise RuntimeError("Connection refused")

    monkeypatch.setattr(rmod, "_vector_hits", boom)
    hits = rmod.retrieve("万润的期末覆盖率是多少", store, collection=object())
    assert any(h["source_id"].startswith(("financials:", "deriv_notes:",
                                          "companies:")) for h in hits)
    assert any(h["source_id"] == "gap:vector_degraded" for h in hits)
