"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { API_BASE, apiFetch, getRole, getToken } from "@/lib/auth-client";

type Settings = {
  api_key_configured: boolean;
  model: string;
  base_url: string;
};

export default function SettingsPage() {
  const router = useRouter();
  const [current, setCurrent] = useState<Settings | null>(null);
  const [isAdmin, setIsAdmin] = useState(false);
  useEffect(() => {
    if (!getToken()) router.replace("/login");
    else setIsAdmin(getRole() === "admin");
  }, [router]);
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const resp = await apiFetch(`${API_BASE}/api/settings`);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      setCurrent(await resp.json());
      setError("");
    } catch {
      setError(
        "无法连接引擎 API——请确认后端已启动：uvicorn src.lib.api:app --port 8000"
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const resp = await apiFetch(`${API_BASE}/api/settings`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          api_key: apiKey || null,
          model: model || null,
          base_url: baseUrl || null,
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const body = await resp.json();
      setMessage(`已更新并写入 .env：${body.updated.join("、")}`);
      setApiKey("");
      await load();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    "mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-cyan-600 focus:outline-none focus:ring-1 focus:ring-cyan-600";

  return (
    <div>
      <h1 className="text-2xl font-semibold">设置</h1>
      <p className="mt-2 text-slate-600">
        配置 API 密钥与模型服务——保存后写入本地 .env 并即时生效，密钥不会回显。
      </p>

      {error && <p className="mt-4 rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {message && <p className="mt-4 rounded-md bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}

      <div className="mt-6 rounded-lg border border-slate-200 bg-white p-6">
        {loading ? (
          <p className="text-sm text-slate-500">读取中…</p>
        ) : current ? (
          <div className="mb-6 space-y-1 rounded-md bg-slate-50 p-3 text-sm">
            <div>
              API 密钥：
              {current.api_key_configured ? (
                <span className="text-emerald-700">已配置</span>
              ) : (
                <span className="text-amber-700">未配置</span>
              )}
            </div>
            <div>当前模型：{current.model}</div>
            <div className="text-slate-500">服务地址：{current.base_url}</div>
          </div>
        ) : null}

        <div className="space-y-4">
          <label className="block text-sm">
            <span className="text-slate-700">API 密钥（已配置则留空保持不变）</span>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="sk-..."
              className={inputCls}
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-700">模型（留空保持不变，默认 deepseek-chat）</span>
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="deepseek-chat / glm-4-flash / ..."
              className={inputCls}
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-700">服务地址（留空保持不变，默认 DeepSeek）</span>
            <input
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              placeholder="https://api.deepseek.com"
              className={inputCls}
            />
          </label>
          <p className="text-xs text-slate-400">
            写入位置：riskcase-app/.env（已被 gitignore，不会上传 GitHub）。
          </p>
          <button
            onClick={save}
            disabled={saving}
            className="cursor-pointer rounded-md bg-cyan-600 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-cyan-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {saving ? "保存中…" : "保存设置"}
          </button>
        </div>
      </div>
    </div>
  );
}
