"use client";

import { useState } from "react";

// 表单字段定义（与引擎 CompanyForm 一致；demo: true 的字段常用仿真值占位）
type FieldDef = {
  name: string;
  label: string;
  type: "text" | "number" | "select";
  options?: string[];
  group: string;
  demo?: boolean;
};

const FIELDS: FieldDef[] = [
  { name: "company_id", label: "证券代码", type: "text", group: "基本信息" },
  { name: "company_name", label: "企业全称", type: "text", group: "基本信息" },
  { name: "main_business", label: "主营业务", type: "text", group: "基本信息" },
  { name: "as_of", label: "基准日（如 2025）", type: "text", group: "基本信息" },
  { name: "direction", label: "敞口方向", type: "select", options: ["买入", "卖出"], group: "经营与敞口" },
  { name: "lithium_dependence", label: "碳酸锂依赖程度", type: "select", options: ["主原料", "辅料之一", "边缘"], group: "经营与敞口" },
  { name: "lithium_cost_ratio", label: "碳酸锂成本占比（0-1）", type: "number", group: "经营与敞口" },
  { name: "revenue_100m", label: "年营收（亿元）", type: "number", group: "经营与敞口" },
  { name: "cost_total_100m", label: "营业成本（亿元）", type: "number", group: "经营与敞口" },
  { name: "procurement_mode", label: "采购模式", type: "select", options: ["长协为主", "混合", "散单为主"], group: "经营与敞口" },
  { name: "notional_end_100m", label: "期末名义金额（亿元）", type: "number", group: "套保情况", demo: true },
  { name: "notional_purchased_100m", label: "本期购入名义金额（亿元）", type: "number", group: "套保情况", demo: true },
  { name: "futures_ratio", label: "期货占衍生品比例（0-1）", type: "number", group: "套保情况", demo: true },
  { name: "hedge_years_disclosed", label: "已披露套保年数", type: "number", group: "套保情况", demo: true },
  { name: "hedge_years_required", label: "应披露套保年数", type: "number", group: "套保情况" },
  { name: "debt_ratio", label: "资产负债率（0-1）", type: "number", group: "财务韧性" },
  { name: "gross_margin", label: "毛利率（0-1）", type: "number", group: "财务韧性" },
  { name: "ocf_to_revenue", label: "经营现金流/营收（0-1）", type: "number", group: "财务韧性" },
];

const GROUPS = ["基本信息", "经营与敞口", "套保情况", "财务韧性"];
const API = "http://localhost:8000";

type AnalysisResult = {
  report_analyst: string;
  report_boss: string;
  [key: string]: unknown;
};

export default function AnalyzePage() {
  const [values, setValues] = useState<Record<string, string>>({ direction: "买入", lithium_dependence: "主原料", procurement_mode: "混合", as_of: "2025", hedge_years_required: "3" });
  const [audience, setAudience] = useState<"analyst" | "boss">("analyst");
  const [view, setView] = useState<"boss" | "analyst">("boss");
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const setField = (name: string, value: string) =>
    setValues((v) => ({ ...v, [name]: value }));

  const submit = async () => {
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const numeric = new Set(FIELDS.filter((f) => f.type === "number").map((f) => f.name));
      const fields: Record<string, string | number> = {};
      for (const [k, v] of Object.entries(values)) {
        if (v === "") continue;
        fields[k] = numeric.has(k) ? Number(v) : v;
      }
      const resp = await fetch(`${API}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ audience, fields }),
      });
      if (!resp.ok) {
        const detail = (await resp.json().catch(() => null))?.detail;
        throw new Error(detail ?? `HTTP ${resp.status}`);
      }
      setResult(await resp.json());
    } catch (exc) {
      setError(
        exc instanceof Error && exc.message.startsWith("表单")
          ? exc.message
          : "无法连接引擎 API——请确认后端已启动：uvicorn src.lib.api:app --port 8000"
      );
    } finally {
      setLoading(false);
    }
  };

  const report = result ? (view === "boss" ? result.report_boss : result.report_analyst) : "";

  return (
    <div>
      <h1 className="text-2xl font-semibold">风险分析</h1>
      <p className="mt-2 text-slate-600">
        填写企业资料生成风险快报；结论由确定性规则计算，大模型仅负责解读。
      </p>

      <div className="mt-6 rounded-lg border border-slate-200 bg-white p-6">
        {GROUPS.map((group) => (
          <fieldset key={group} className="mb-6 last:mb-0">
            <legend className="mb-3 text-sm font-medium text-slate-900">{group}</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              {FIELDS.filter((f) => f.group === group).map((f) => (
                <label key={f.name} className="block text-sm">
                  <span className="text-slate-700">
                    {f.label}
                    {f.demo && <span className="ml-1 text-xs text-amber-600">（常以仿真值占位）</span>}
                  </span>
                  {f.type === "select" ? (
                    <select
                      value={values[f.name] ?? ""}
                      onChange={(e) => setField(f.name, e.target.value)}
                      className="mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-cyan-600 focus:outline-none focus:ring-1 focus:ring-cyan-600"
                    >
                      <option value="">请选择</option>
                      {f.options!.map((opt) => (
                        <option key={opt} value={opt}>{opt}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={f.type === "number" ? "number" : "text"}
                      step="any"
                      value={values[f.name] ?? ""}
                      onChange={(e) => setField(f.name, e.target.value)}
                      className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-cyan-600 focus:outline-none focus:ring-1 focus:ring-cyan-600"
                    />
                  )}
                </label>
              ))}
            </div>
          </fieldset>
        ))}

        <div className="flex flex-wrap items-center gap-4 border-t border-slate-200 pt-4">
          <span className="text-sm text-slate-700">报告读者：</span>
          {([["analyst", "专业金融分析师"], ["boss", "企业管理者"]] as const).map(([v, label]) => (
            <label key={v} className="flex cursor-pointer items-center gap-1.5 text-sm">
              <input
                type="radio"
                name="audience"
                checked={audience === v}
                onChange={() => setAudience(v)}
                className="accent-cyan-600"
              />
              {label}
            </label>
          ))}
          <button
            onClick={submit}
            disabled={loading}
            className="ml-auto cursor-pointer rounded-md bg-cyan-600 px-5 py-2 text-sm font-medium text-white transition-colors hover:bg-cyan-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "分析中…（含真实模型调用）" : "生成风险报告"}
          </button>
        </div>
        {error && <p className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      </div>

      {result && (
        <div className="mt-8">
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-700">查看版本：</span>
            {([["boss", "经营者版"], ["analyst", "专业版"]] as const).map(([v, label]) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className={`cursor-pointer rounded-md px-3 py-1.5 text-sm transition-colors ${
                  view === v
                    ? "bg-cyan-600 text-white"
                    : "border border-slate-300 text-slate-600 hover:border-cyan-600"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
          <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-5 text-sm leading-relaxed">
            {report}
          </pre>
        </div>
      )}
    </div>
  );
}
