"""RiskCase 引擎 FastAPI sidecar（Plan B 桥接裁定：遗留项 20）。

前端（Next.js，localhost:3000）调用本服务（localhost:8000），全部业务
逻辑复用 src/lib 引擎函数——本文件只做 HTTP 装配与设置落盘，无业务逻辑。

启动：uvicorn src.lib.api:app --port 8000
设置落盘口径：POST /api/settings 将 LLM_MODEL / LLM_BASE_URL / DEEPSEEK_API_KEY
写入项目根 .env（gitignore），引擎经 _env_or_dotfile 读取——与 CLI 同一配置源。
密钥只写不回显（GET 仅返回 configured 布尔）。
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ValidationError

from src.lib import analyze, qa, report
from src.lib.analyze import CompanyForm
from src.lib.data_store import load_all

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"

app = FastAPI(title="RiskCase 引擎 API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 运行期状态（lifespan 装载；测试可直改 _STATE 注入替身）
_STATE: dict = {"store": {}, "collection": None}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _STATE["store"] = load_all(str(PROJECT_ROOT / "data"))
    _STATE["collection"] = _load_collection()
    yield


def _load_collection():
    """问答向量路装载（vector_store 缺失/打开失败 → None，退结构化单路）。"""
    vs = PROJECT_ROOT / "vector_store"
    if not vs.exists():
        return None
    try:
        import chromadb  # 延迟导入：仅问答向量路需要
        return chromadb.PersistentClient(path=str(vs)).get_collection("announcements")
    except Exception:
        return None


class AnalyzeRequest(BaseModel):
    audience: str = "analyst"
    fields: dict  # CompanyForm 字段集（不含表单标记键）


class AskRequest(BaseModel):
    question: str


class SettingsUpdate(BaseModel):
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None


def _upsert_env(keys: dict[str, str]) -> None:
    """更新项目根 .env 的指定键（存在则替换，缺失则追加；其余行原样保留）。"""
    lines = (ENV_PATH.read_text(encoding="utf-8").splitlines()
             if ENV_PATH.exists() else [])
    for key, value in keys.items():
        prefixed = f"{key}="
        for i, line in enumerate(lines):
            if line.strip().startswith(f"{key}="):
                lines[i] = f"{key}={value}"
                break
        else:
            lines.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _read_env_values() -> dict[str, str]:
    vals: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, _, v = line.partition("=")
                vals.setdefault(k.strip(), v.strip())
    return vals


@app.get("/api/health")
def health() -> dict:
    companies = _STATE["store"].get("companies") or []
    return {"status": "ok", "companies": len(companies),
            "vector": _STATE["collection"] is not None}


@app.post("/api/analyze")
def analyze_endpoint(req: AnalyzeRequest) -> dict:
    if req.audience not in ("analyst", "boss"):
        raise HTTPException(400, f"未知读者身份：{req.audience}")
    try:
        form = CompanyForm(**req.fields)
    except ValidationError as exc:
        raise HTTPException(400, f"表单校验失败：{exc}") from exc
    try:
        result = analyze.run_analysis(form, _STATE["store"], audience=req.audience)
    except RuntimeError as exc:  # 案例库为空等 fail-loud
        raise HTTPException(500, str(exc)) from exc
    return {**result,
            "report_analyst": report.render_report(result, "analyst"),
            "report_boss": report.render_report(result, "boss")}


@app.post("/api/ask")
def ask_endpoint(req: AskRequest) -> dict:
    return qa.answer(req.question, _STATE["store"], collection=_STATE["collection"])


@app.get("/api/settings")
def settings_get() -> dict:
    """密钥只回 configured 布尔，不回显明文（可审计纪律延续）。"""
    env = _read_env_values()
    key_from_env_file = env.get("DEEPSEEK_API_KEY", "")
    key_set = bool(os.environ.get("DEEPSEEK_API_KEY") or key_from_env_file)
    model = os.environ.get("LLM_MODEL") or env.get("LLM_MODEL") or "deepseek-chat"
    base = os.environ.get("LLM_BASE_URL") or env.get("LLM_BASE_URL") or "https://api.deepseek.com"
    return {"api_key_configured": key_set, "model": model, "base_url": base}


@app.post("/api/settings")
def settings_post(req: SettingsUpdate) -> dict:
    keys = {k: v for k, v in
            {"DEEPSEEK_API_KEY": req.api_key,
             "LLM_MODEL": req.model,
             "LLM_BASE_URL": req.base_url}.items() if v}
    if keys:
        _upsert_env(keys)
    return {"updated": list(keys)}


app.router.lifespan_context = lifespan
