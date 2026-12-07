"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

export type ScatterDot = {
  company_id: string;
  company_name: string;
  score: number | null;
  band: string | null;
  red_line_status: string | null;
  adoption: string;
  insufficient: boolean;
  c1: number | null;
  c2: number | null;
};

const COLORS: Record<string, string> = {
  target: "#b45309",
  referenceable: "#0e7490",
  not_referenceable: "#dc2626",
  background: "#64748b",
};
const LABELS: Record<string, string> = {
  target: "本企业基准",
  referenceable: "可参照",
  not_referenceable: "不可参照",
  background: "行业背景",
};
const LANE_TOPS = ["18%", "50%", "82%"];

const fmt = (v: number | null, digits = 0) =>
  v == null ? "未披露" : `${Math.round(v * 10 ** digits) / 10 ** digits}%`;

export default function SimilarityScatter({ dots }: { dots: ScatterDot[] }) {
  const router = useRouter();
  const [hover, setHover] = useState<string | null>(null);

  // 相似度带：按得分定位；拥挤时三泳道错开（简易 beeswarm）
  const placed = useMemo(() => {
    const sorted = [...dots]
      .map((d) => ({ ...d, left: Math.max(0, Math.min(100, (d.score ?? 0) * 100)) }))
      .sort((a, b) => a.left - b.left);
    const laneLast = [-Infinity, -Infinity, -Infinity];
    return sorted.map((p) => {
      let lane = laneLast.findIndex((last) => p.left - last >= 7);
      if (lane === -1) lane = 0;
      laneLast[lane] = p.left;
      return { ...p, lane };
    });
  }, [dots]);

  const ranked = useMemo(() => [...placed].sort((a, b) => b.left - a.left), [placed]);
  const sel = ranked.find((d) => d.company_id === hover) ?? null;

  return (
    <div>
      {/* ── 相似度带 ───────────────────────────────────────────── */}
      <div className="relative h-36 overflow-visible rounded-2xl border border-slate-200
                      bg-gradient-to-r from-slate-50 via-cyan-50/50 to-cyan-100/60">
        {/* 区段底色 */}
        <div className="absolute inset-y-0 left-0 w-[35%] rounded-l-2xl bg-slate-200/50" />
        <div className="absolute inset-y-0 left-[35%] w-[40%] bg-cyan-100/40" />
        <div className="absolute inset-y-0 right-0 w-[25%] rounded-r-2xl bg-cyan-200/50" />
        {/* 区段标签与刻度 */}
        <div className="absolute inset-x-0 bottom-1">
          <div className="relative h-4 text-[10px] text-slate-500">
            {[0, 25, 50, 75, 100].map((t) => (
              <span key={t} className="absolute -translate-x-1/2" style={{ left: `${t}%` }}>
                {t}%
              </span>
            ))}
          </div>
        </div>
        <span className="absolute bottom-5 left-[17.5%] -translate-x-1/2 text-[10px] text-slate-400">
          行业背景区
        </span>
        <span className="absolute bottom-5 left-[55%] -translate-x-1/2 text-[10px] text-cyan-700/70">
          对照区
        </span>
        <span className="absolute bottom-5 left-[87.5%] -translate-x-1/2 text-[10px] font-medium text-cyan-800">
          高相似区 ≥75%
        </span>
        <span className="absolute left-1/2 top-0 h-full w-px bg-cyan-300/70" />

        {/* 数据点 */}
        {placed.map((d) => {
          const isTarget = d.adoption === "target";
          const hovered = hover === d.company_id;
          return (
            <button
              key={d.company_id + d.adoption}
              type="button"
              className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-full transition-transform
                          ${hovered ? "z-20 scale-125" : "z-10 hover:z-20 hover:scale-110"}`}
              style={{ left: `${d.left}%`, top: LANE_TOPS[d.lane] }}
              onMouseEnter={() => setHover(d.company_id)}
              onMouseLeave={() => setHover(null)}
              onClick={() => !isTarget && router.push(`/company/${encodeURIComponent(d.company_id)}`)}
              aria-label={d.company_name}
            >
              <span
                className={`flex items-center justify-center rounded-full text-[10px] font-semibold
                            shadow-md ring-2 ring-white ${isTarget ? "h-6 w-6" : "h-4 w-4"}`}
                style={{
                  background: isTarget ? COLORS.target : COLORS[d.adoption],
                  color: isTarget ? "#fff" : undefined,
                  boxShadow: hovered ? "0 4px 12px rgba(15,23,42,.25)" : "0 1px 3px rgba(15,23,42,.18)",
                }}
              >
                {isTarget ? "★" : ""}
              </span>
              {d.red_line_status?.startsWith("hit") && (
                <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white" />
              )}
            </button>
          );
        })}

        {/* 悬浮明细卡 */}
        {sel && (
          <div
            className="absolute z-30 w-60 -translate-x-1/2 rounded-xl border border-slate-200 bg-white/95
                       p-3 text-xs shadow-xl backdrop-blur"
            style={{ left: `${Math.min(Math.max(sel.left, 12), 88)}%`,
                     top: sel.lane === 0 ? "58%" : "-2%" }}
            onMouseEnter={() => setHover(sel.company_id)}
            onMouseLeave={() => setHover(null)}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">
                {sel.adoption === "target" ? `${sel.company_name}（基准）` : sel.company_name}
              </span>
              <span className="rounded px-1.5 py-0.5 font-medium"
                    style={{ background: `${COLORS[sel.adoption]}1f`, color: COLORS[sel.adoption] }}>
                {LABELS[sel.adoption]}
              </span>
            </div>
            <div className="mt-2 grid grid-cols-3 gap-1 text-slate-600">
              <div>相似度 <span className="font-semibold text-slate-900">{fmt(sel.score)}</span></div>
              <div>C1 <span className="font-semibold text-slate-900">{fmt(sel.c1)}</span></div>
              <div>C2 <span className="font-semibold text-slate-900">{fmt(sel.c2)}</span></div>
            </div>
            <div className="mt-1 text-slate-500">
              {sel.band ?? "—"}{sel.red_line_status?.startsWith("hit") ? " · 已触红线" : ""}
              {sel.insufficient ? " · 数据不足" : ""}
            </div>
            {!sel.adoption.startsWith("target") && (
              <button
                type="button"
                onClick={() => router.push(`/company/${encodeURIComponent(sel.company_id)}`)}
                className="mt-2 w-full rounded-md bg-cyan-600 py-1 font-medium text-white hover:bg-cyan-700">
                查看企业档案
              </button>
            )}
          </div>
        )}
      </div>

      {/* ── 排序企业卡 ──────────────────────────────────────────── */}
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {ranked.map((d, i) => {
          const isTarget = d.adoption === "target";
          return (
            <button
              key={d.company_id + d.adoption}
              type="button"
              onClick={() => !isTarget && router.push(`/company/${encodeURIComponent(d.company_id)}`)}
              className={`cursor-pointer rounded-xl border bg-white p-3 text-left shadow-sm transition
                          hover:-translate-y-0.5 hover:shadow-md
                          ${isTarget ? "border-amber-300 ring-1 ring-amber-200" : "border-slate-200 hover:border-cyan-500"}`}
              onMouseEnter={() => setHover(d.company_id)}
              onMouseLeave={() => setHover(null)}
            >
              <div className="flex items-center justify-between">
                <span className={`flex h-5 w-5 items-center justify-center rounded text-[10px] font-bold
                                  ${i === 0 ? "bg-amber-100 text-amber-700" : "bg-slate-100 text-slate-500"}`}>
                  {i + 1}
                </span>
                <span className="text-[10px]" style={{ color: COLORS[d.adoption] }}>
                  {LABELS[d.adoption]}
                </span>
              </div>
              <div className="mt-1.5 truncate text-sm font-medium text-slate-900" title={d.company_name}>
                {d.company_name}
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-lg font-semibold tabular-nums text-cyan-800">
                  {d.score == null ? "—" : Math.round(d.score * 100)}
                </span>
                <span className="text-[10px] text-slate-400">% 相似</span>
              </div>
              <div className="mt-1 flex gap-2 text-[10px] text-slate-500">
                <span>C1 {fmt(d.c1)}</span>
                <span>C2 {fmt(d.c2)}</span>
                {d.red_line_status?.startsWith("hit") && (
                  <span className="font-medium text-red-600">已触红线</span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
