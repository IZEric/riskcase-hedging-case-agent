"use client";

import { useState } from "react";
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
  referenceable: "#0891b2",
  not_referenceable: "#dc2626",
  background: "#94a3b8",
};
const LABELS: Record<string, string> = {
  target: "本企业",
  referenceable: "可参照",
  not_referenceable: "不可参照（反面教材）",
  background: "行业背景",
};

export default function SimilarityScatter({ dots }: { dots: ScatterDot[] }) {
  const router = useRouter();
  const [sel, setSel] = useState<ScatterDot | null>(null);
  const W = 640, H = 380, ML = 62, MR = 20, MT = 18, MB = 46;
  const iw = W - ML - MR, ih = H - MT - MB;
  const Y_MAX = 160; // C1 纵轴上限（%），超出截断
  const x = (score: number | null) => ML + Math.max(0, Math.min(1, score ?? 0)) * iw;
  const y = (c1: number | null) =>
    MT + (1 - Math.min(Math.max((c1 ?? 0) * 100, 0), Y_MAX) / Y_MAX) * ih;
  const color = (a: string) => COLORS[a] ?? "#94a3b8";

  return (
    <div>
      <div className="overflow-x-auto">
        <svg viewBox={`0 0 ${W} ${H}`} className="min-w-[560px]">
          {/* 红线阈值参考带 */}
          <line x1={ML} x2={W - MR} y1={y(0.01)} y2={y(0.01)}
                stroke="#d97706" strokeDasharray="5 4" strokeWidth={1} />
          <text x={ML + 4} y={y(0.01) - 4} fontSize={10} fill="#b45309">低配线 C1 = 1%</text>
          <line x1={ML} x2={W - MR} y1={y(1.5)} y2={y(1.5)}
                stroke="#dc2626" strokeDasharray="5 4" strokeWidth={1} />
          <text x={ML + 4} y={y(1.5) - 4} fontSize={10} fill="#dc2626">超配线 C1 = 150%</text>
          {/* 高相似 × 低覆盖 提示 */}
          <text x={W - MR - 6} y={H - MB - 10} fontSize={10} fill="#dc2626"
                textAnchor="end" opacity={0.75}>
            ↘ 高相似 × 低覆盖 = 反面教材高发区
          </text>

          {/* 坐标轴 */}
          <line x1={ML} x2={ML} y1={MT} y2={MT + ih} stroke="#cbd5e1" />
          <line x1={ML} x2={W - MR} y1={MT + ih} y2={MT + ih} stroke="#cbd5e1" />
          {[0, 40, 80, 120, 160].map((t) => (
            <g key={t}>
              <line x1={ML - 4} x2={ML} y1={y(t / 100)} y2={y(t / 100)} stroke="#cbd5e1" />
              <text x={ML - 7} y={y(t / 100) + 3} fontSize={10} fill="#64748b" textAnchor="end">
                {t}%
              </text>
            </g>
          ))}
          {[0, 25, 50, 75, 100].map((t) => (
            <g key={t}>
              <line x1={x(t / 100)} x2={x(t / 100)} y1={MT + ih} y2={MT + ih + 4} stroke="#cbd5e1" />
              <text x={x(t / 100)} y={MT + ih + 16} fontSize={10} fill="#64748b" textAnchor="middle">
                {t}%
              </text>
            </g>
          ))}
          <text x={ML + iw / 2} y={H - 6} fontSize={11} fill="#475569" textAnchor="middle">
            与本企业的风险相似度 →
          </text>
          <text x={14} y={MT + ih / 2} fontSize={11} fill="#475569"
                textAnchor="middle" transform={`rotate(-90 14 ${MT + ih / 2})`}>
            案例企业年末覆盖率 C1 →
          </text>

          {/* 数据点：hover 高亮 + 点击进企业 Wiki 页 */}
          {dots.map((d) => {
            const isTarget = d.adoption === "target";
            const cx = x(d.score), cy = y(d.c1);
            return (
              <g key={d.company_id + d.adoption}
                 className="cursor-pointer"
                 onMouseEnter={() => setSel(d)}
                 onClick={() => !isTarget && router.push(`/company/${encodeURIComponent(d.company_id)}`)}>
                {isTarget ? (
                  <polygon
                    points={`${cx},${cy - 11} ${cx + 3},${cy - 3} ${cx + 11},${cy - 3} ${cx + 5},${cy + 2} ${cx + 7},${cy + 10} ${cx},${cy + 5} ${cx - 7},${cy + 10} ${cx - 5},${cy + 2} ${cx - 11},${cy - 3} ${cx - 3},${cy - 3}`}
                    fill={COLORS.target} stroke="#fff" strokeWidth={1.5} />
                ) : (
                  <circle cx={cx} cy={cy} r={sel && sel.company_id === d.company_id ? 10 : 8}
                          fill={color(d.adoption)} fillOpacity={0.88}
                          stroke="#fff" strokeWidth={1.5}
                          strokeDasharray={d.c1 == null ? "3 2" : undefined} />
                )}
                <text x={cx} y={cy - 13} fontSize={10} fill="#334155" textAnchor="middle">
                  {d.company_name.length > 9 ? d.company_name.slice(0, 9) + "…" : d.company_name}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* 选中企业信息条 */}
      {sel && (
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md bg-slate-50 p-3 text-sm">
          <span className="font-medium text-slate-900">{sel.company_name}</span>
          <span className="rounded px-1.5 py-0.5 text-xs"
                style={{ background: `${color(sel.adoption)}22`, color: color(sel.adoption) }}>
            {LABELS[sel.adoption] ?? sel.adoption}
          </span>
          <span className="text-slate-600">相似度 {sel.score == null ? "—" : `${Math.round(sel.score * 100)}%`}</span>
          <span className="text-slate-600">C1 {sel.c1 == null ? "未披露" : `${Math.round(sel.c1 * 10000) / 100}%`}</span>
          <span className="text-slate-600">C2 {sel.c2 == null ? "未披露" : `${Math.round(sel.c2 * 10000) / 100}%`}</span>
          {!sel.adoption.startsWith("target") && (
            <Link href={`/company/${encodeURIComponent(sel.company_id)}`}
                  className="text-cyan-700 underline">
              查看企业档案 →
            </Link>
          )}
        </div>
      )}

      {/* 图例 */}
      <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
        {(["target", "referenceable", "not_referenceable", "background"] as const).map((k) => (
          <span key={k} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLORS[k] }} />
            {LABELS[k]}
          </span>
        ))}
        <span>悬停查看 · 点击圆点进入企业档案</span>
      </div>
    </div>
  );
}
