import type { Asset, Command, State, Summary } from './types';
import { keyHeaders } from './window-key';
const base = (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_BASE || '';
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${base}/api${path}`, { ...init, headers: init.body instanceof FormData ? { ...init.headers, ...keyHeaders() } : { 'Content-Type': 'application/json', ...init.headers, ...keyHeaders() } });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}
export const api = {
  list: () => request<Summary[] | { boards: Summary[] }>('/boards'),
  create: (title: string) => request<State>('/boards', { method: 'POST', body: JSON.stringify({ title }) }),
  get: (id: string) => request<State>(`/boards/${id}`),
  command: (id: string, command: Command) => request<State>(`/boards/${id}/commands`, { method: 'POST', body: JSON.stringify({ command }) }),
  history: (id: string, direction: 'undo' | 'redo') => request<State>(`/boards/${id}/${direction}`, { method: 'POST' }),
  duplicate: (id: string) => request<State>(`/boards/${id}/duplicate`, { method: 'POST' }),
  remove: (id: string) => request<unknown>(`/boards/${id}`, { method: 'DELETE' }),
  upload: async (file: File) => { const form = new FormData(); form.append('file', file); return request<Asset>('/assets', { method: 'POST', body: form }); },
  import: async (file: File) => { const form = new FormData(); form.append('file', file); return request<State & { warnings?: string[] }>('/import', { method: 'POST', body: form }); },
  relink: async (id: string, item_id: string, file: File) => { const form = new FormData(); form.append('file', file); form.append('item_id', item_id); return request<State>(`/boards/${id}/relink`, { method: 'POST', body: form }); },
  background: (id: string, ids: string[], action: 'remove' | 'restore', tolerance: number, method = 'plain', points?: { x: number; y: number; keep: boolean }[]) => request<State & { skipped?: { id: string; reason: string }[] }>(`/boards/${id}/background`, { method: 'POST', body: JSON.stringify({ ids, action, tolerance, method, points }) }),
  models: () => request<{ runtime: boolean; processor: string | null; models: import('../app/cutout').ModelInfo[] }>('/models'),
  downloadModel: (model: string) => request<{ runtime: boolean; processor: string | null; models: import('../app/cutout').ModelInfo[] }>(`/models/${model}/download`, { method: 'POST' }),
  importModel: async (model: string, file: File) => { const form = new FormData(); form.append('file', file); return request<{ runtime: boolean; processor: string | null; models: import('../app/cutout').ModelInfo[] }>(`/models/${model}/import`, { method: 'POST', body: form }); },
  clipToken: (reset = false) => request<{ token: string }>(reset ? '/clip/token/reset' : '/clip/token', reset ? { method: 'POST' } : {}),
  exportUrl: (id: string, format: string) => `${base}/api/boards/${id}/export?format=${format}`,
  assetUrl: (id: string) => `${base}/api/assets/${id}`,
  events: (id: string, link: string, refusals: number) => new EventSource(`${base}/api/boards/${id}/events?link=${link}&refusals=${refusals}`)
};
