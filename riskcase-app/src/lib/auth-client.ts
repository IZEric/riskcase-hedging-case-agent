"use client";

// 前端认证助手：token 存 localStorage，apiFetch 统一带 Authorization。
// 真正的权限校验在后端（401/403），前端只做体验层跳转。

const TOKEN_KEY = "rc_token";
const ROLE_KEY = "rc_role";
const NAME_KEY = "rc_name";

export function saveSession(token: string, role: string, username: string) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(ROLE_KEY, role);
  localStorage.setItem(NAME_KEY, username);
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getRole(): string | null {
  return localStorage.getItem(ROLE_KEY);
}

export function getUsername(): string | null {
  return localStorage.getItem(NAME_KEY);
}

export function clearSession() {
  [TOKEN_KEY, ROLE_KEY, NAME_KEY].forEach((k) => localStorage.removeItem(k));
}

export async function apiFetch(url: string, options: RequestInit = {}): Promise<Response> {
  const headers = new Headers(options.headers || {});
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(url, { ...options, headers });
}

export const API_BASE = "http://localhost:8000";
