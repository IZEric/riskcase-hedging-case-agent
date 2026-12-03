"""DeepSeek 封装与调用台账。

chat() 是唯一的 LLM 调用入口，也是唯一的台账写入点：
真实调用（未注入 client）记录哈希台账，注入测试替身不写台账。
台账只存 prompt/output 的 sha256，不存原文。
"""
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

MODEL = "deepseek-chat"
BASE_URL = "https://api.deepseek.com"

# 项目根 = riskcase-app/（本文件 src/lib/ 上溯两级）：.env 与台账默认路径
# 统一锚此解析，不随进程 CWD 漂移（终审 2026-12-03 修 1）
PROJECT_ROOT = Path(__file__).resolve().parents[2]

_client: OpenAI | None = None


def _get_api_key() -> str:
    """优先环境变量，缺失时读本模块所属项目根目录的 .env 兜底。"""
    key = os.environ.get("DEEPSEEK_API_KEY")
    if key:
        return key
    env_file = PROJECT_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("DEEPSEEK_API_KEY="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("DEEPSEEK_API_KEY 未设置（环境变量与 .env 均缺失）")


def _get_client() -> OpenAI:
    """惰性创建 DeepSeek 客户端（OpenAI 兼容协议）。"""
    global _client
    if _client is None:
        _client = OpenAI(api_key=_get_api_key(), base_url=BASE_URL)
    return _client


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    reraise=True,
)
def _call_deepseek(**payload):
    return _get_client().chat.completions.create(**payload)


def chat(messages: list[dict], *, temperature: float = 0.0, client: Any = None) -> str:
    if client is None:
        start = time.perf_counter()
        completion = _call_deepseek(model=MODEL, messages=messages, temperature=temperature)
        latency_ms = int((time.perf_counter() - start) * 1000)
        # DeepSeek 偶发返回 null content：兜空串防 record_call encode 崩溃
        # （API 费已花，不能白崩；Task 1 停靠 Minor 1 的就地修复）
        content = completion.choices[0].message.content or ""
        record_call(
            node="chat",
            prompt=json.dumps(messages, ensure_ascii=False),
            output=content,
            latency_ms=latency_ms,
        )
        return content
    # 注入测试替身：只透传参数，不写台账
    completion = client.chat.completions.create(
        model=MODEL, messages=messages, temperature=temperature
    )
    return completion.choices[0].message.content


def record_call(
    node: str,
    prompt: str,
    output: str,
    latency_ms: int,
    path: str = "logs/llm_calls.jsonl",
) -> None:
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "node": node,
        "model": MODEL,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "output_sha256": hashlib.sha256(output.encode("utf-8")).hexdigest(),
        "latency_ms": latency_ms,
    }
    ledger = Path(path)
    if not ledger.is_absolute():
        ledger = PROJECT_ROOT / ledger   # 相对路径锚项目根，台账不散落任意 CWD
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
