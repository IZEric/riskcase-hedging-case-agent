"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { API_BASE, clearSession, getToken, getUsername } from "@/lib/auth-client";

export default function AuthNav() {
  const [username, setUsername] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setChecked(true);
      return;
    }
    fetch(`${API_BASE}/api/me`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((u) => setUsername(u.username))
      .catch(() => {})
      .finally(() => setChecked(true));
  }, []);

  if (!checked) return <span className="text-xs text-slate-400">…</span>;
  if (!username) {
    return (
      <Link
        href="/login"
        className="rounded-md border border-cyan-600 px-3 py-1.5 text-sm text-cyan-700 transition-colors hover:bg-cyan-600 hover:text-white"
      >
        登录
      </Link>
    );
  }
  return (
    <div className="flex items-center gap-2 text-sm">
      <span className="text-slate-600">{username}</span>
      <button
        onClick={() => {
          fetch(`${API_BASE}/api/logout`, { method: "POST" }).catch(() => {});
          clearSession();
          setUsername(null);
        }}
        className="cursor-pointer rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-600 transition-colors hover:border-slate-500"
      >
        退出
      </button>
    </div>
  );
}
