# src/tests/test_ingest.py
import sys, types

import pytest

from src.lib.ingest import embed_text, ingest_all, pdf_to_chunks, pdf_to_chunks_text


def test_chunks_overlap():
    text = "字" * 1500
    chunks, gaps = pdf_to_chunks_text(text, "f.pdf")   # 纯文本入口便于测试
    assert len(chunks) >= 3
    assert chunks[1]["text"][:70] == chunks[0]["text"][-70:]  # 相邻块重叠 70 字


def test_scanned_pdf_becomes_gap(monkeypatch):
    monkeypatch.setattr("src.lib.ingest._extract_text", lambda p: "")
    chunks, gaps = pdf_to_chunks("dummy.pdf")
    assert chunks == [] and gaps[0]["type"] == "scanned_pdf"


def test_chunk_pages_track_formfeed_markers():
    # \f 是 _extract_text 的页边界标记：第 1 页 700 字（甲），第 2 页 300 字（乙）
    text = "甲" * 700 + "\f" + "乙" * 300
    chunks, gaps = pdf_to_chunks_text(text, "f.pdf")
    assert gaps == []
    assert chunks[0]["page_start"] == 1 and chunks[0]["page_end"] == 1  # 首块 600 字全在第 1 页
    assert chunks[1]["page_start"] == 1 and chunks[1]["page_end"] == 2  # 次块跨页
    assert all(c["chunk_id"] == f"f.pdf#chunk{i}" for i, c in enumerate(chunks))
    assert all(set(c) == {"text", "page_start", "page_end", "chunk_id"} for c in chunks)


def test_short_text_still_yields_one_chunk():
    chunks, gaps = pdf_to_chunks_text("短" * 60, "t.pdf")  # 不足一个重叠窗也不能丢内容
    assert gaps == [] and len(chunks) == 1 and chunks[0]["text"] == "短" * 60
    assert pdf_to_chunks_text("", "t.pdf") == ([], [])


def _ollama_up() -> bool:
    try:
        import ollama

        ollama.Client().list()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _ollama_up(), reason="ollama 服务不可用")
def test_embedding_dim_1024():
    emb = embed_text("碳酸锂 套保额度")
    assert len(emb) == 1024


class FakeCollection:
    def __init__(self, upserts):
        self._upserts = upserts
        self.metadata: dict | None = None

    def upsert(self, ids, embeddings, documents, metadatas):
        self._upserts.append((list(ids), list(metadatas)))


def test_ingest_all_claims_own_company_files_only(monkeypatch, tmp_path):
    # 三家公司共用一个公告目录：ingest_all 按文件名前缀认领，不得把别家公告挂到本公司名下
    for name in ("301358_a.pdf", "688275_b.pdf", "002709_c.pdf"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr("src.lib.ingest._extract_text", lambda p: "字" * 1300)
    monkeypatch.setattr("src.lib.ingest.embed_text", lambda t: [0.0] * 1024)
    upserts: list = []
    create_kwargs: dict = {}

    def fake_get_or_create(name, metadata=None):
        create_kwargs["name"] = name
        create_kwargs["metadata"] = metadata
        col = FakeCollection(upserts)
        col.metadata = metadata  # ingest_all 建库后校验 hnsw:space
        return col

    fake_chromadb = types.SimpleNamespace(
        PersistentClient=lambda path: types.SimpleNamespace(
            get_or_create_collection=fake_get_or_create
        )
    )
    monkeypatch.setitem(sys.modules, "chromadb", fake_chromadb)

    r1 = ingest_all({"301358.SZ": str(tmp_path), "688275.SH": str(tmp_path)})
    assert r1["indexed"] == 6  # 每份 PDF 1300 字 → 3 块，两公司各 1 份
    assert create_kwargs["metadata"] == {"hnsw:space": "cosine"}  # bge-m3 用余弦空间，不用默认 L2
    companies = {m["company_id"] for _, ms in upserts for m in ms}
    assert companies == {"301358.SZ", "688275.SH"}  # 002709_c.pdf 未被任何映射认领
    assert all(m["chunk_id"].startswith(f'{m["company_id"]}:') for _, ms in upserts for m in ms)

    r2 = ingest_all({"301358.SZ": str(tmp_path), "688275.SH": str(tmp_path)})
    assert r2 == r1  # 幂等：重复跑结果一致
