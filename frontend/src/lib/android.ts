import { request } from './api';
import { keyHeaders } from './window-key';

export type FormFactor = 'desktop' | 'tablet' | 'phone';

interface Platform { os?: string; form?: string; keyboard?: boolean }

interface Bridge {
  save(token: string, path: string, name: string, mime: string): void;
  saveFolder(token: string, path: string): void;
  termuxProbe(token: string): void;
  termuxAllow(token: string): void;
  termuxStart(token: string, id: string): void;
}

type Win = Window & {
  __FORM_PLATFORM__?: Platform;
  FormrefAndroid?: Bridge;
  __formrefAndroidDone?: (token: string, text: string) => void;
  __formrefOpen?: (names: string[]) => void;
};

const WAIT_MS = 120000;
const waiting = new Map<string, (text: string) => void>();
let serial = 0;

const platform = (): Platform | undefined => (window as Win).__FORM_PLATFORM__;

export const onAndroid = (): boolean => platform()?.os === 'android';

export function formFactor(): FormFactor {
  const form = platform()?.form;
  return form === 'desktop' || form === 'tablet' ? form : 'phone';
}

export const bridge = (): Bridge | undefined => (window as Win).FormrefAndroid;

export function ask(send: (token: string) => void, wait = WAIT_MS): Promise<string> {
  const token = `t${++serial}`;
  return new Promise(done => {
    const timer = window.setTimeout(() => { waiting.delete(token); done(''); }, wait);
    waiting.set(token, text => { window.clearTimeout(timer); done(text); });
    send(token);
  });
}

export interface Outgoing { href: string; name: string }
export interface SavedFolder { files: number; of: number; name: string }
export interface Skipped { count: number; names: string }

const SHEET_WAIT_MS = 3600000;
const PICTURE = /\.(png|jpe?g|webp|gif|svg|avif|bmp)$/i;
const ENDINGS: Record<string, string> = {
  'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif', 'image/svg+xml': 'svg', 'image/avif': 'avif', 'image/bmp': 'bmp',
};
const MIMES: Record<string, string> = {
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', gif: 'image/gif', svg: 'image/svg+xml', avif: 'image/avif', bmp: 'image/bmp',
  pdf: 'application/pdf', zip: 'application/zip', json: 'application/json', html: 'text/html', txt: 'text/plain',
};

function servedName(response: Response, name: string): string {
  const header = response.headers.get('Content-Disposition') ?? '';
  const long = /filename\*=UTF-8''([^;]+)/i.exec(header)?.[1];
  const given = long ? decodeURIComponent(long) : /filename="([^"]+)"/i.exec(header)?.[1] ?? (name || 'FormRef file');
  const ending = ENDINGS[(response.headers.get('Content-Type') ?? '').split(';')[0]];
  return ending && !PICTURE.test(given) ? `${given}.${ending}` : given;
}

const skippedIn = (response: Response): Skipped => ({
  count: Number(response.headers.get('X-FormRef-Skipped') || 0), names: decodeURIComponent(response.headers.get('X-FormRef-Skipped-Names') || ''),
});

async function toOutbox(file: Outgoing, into: Record<string, string> = {}): Promise<{ path: string; name: string; skipped: Skipped }> {
  const response = await fetch(file.href);
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: unknown };
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`);
  }
  const name = servedName(response, file.name);
  const { path } = await request<{ path: string }>(`/android/outbox?${new URLSearchParams({ name, ...into })}`, {
    method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: await response.blob(),
  });
  return { path, name: path.slice(path.lastIndexOf('/') + 1), skipped: skippedIn(response) };
}

let pendingWork: () => Promise<unknown> = () => Promise.resolve();
let preparing = false;

async function prepared<T>(work: () => Promise<T>): Promise<T | null> {
  if (preparing) return null;
  preparing = true;
  try {
    await pendingWork().catch(() => undefined);
    return await work();
  } finally {
    preparing = false;
  }
}

async function saveToDevice(file: Outgoing, left: (skipped: Skipped) => void = () => undefined): Promise<string> {
  const b = bridge();
  const out = b ? await prepared(() => toOutbox(file)) : null;
  if (!b || !out) return '';
  left(out.skipped);
  return ask(token => b.save(token, out.path, out.name, MIMES[out.name.split('.').pop()!.toLowerCase()] ?? 'application/octet-stream'), SHEET_WAIT_MS);
}

/** Saves several files as one new folder through Android's folder sheet; `of` counts every file asked for, null is a cancel. */
export async function saveFolderToDevice(files: Outgoing[], folder: string): Promise<SavedFolder | null> {
  const b = bridge();
  const batch = Array.from(crypto.getRandomValues(new Uint8Array(8)), byte => byte.toString(16).padStart(2, '0')).join('');
  const home = b ? await prepared(async () => {
    let last = '';
    let failed: unknown;
    for (const file of files) last = await toOutbox(file, { batch, folder }).then(out => out.path, reason => { failed ??= reason; return last; });
    if (!last) throw failed;
    return last.slice(0, last.lastIndexOf('/'));
  }) : null;
  const said = b && home ? await ask(token => b.saveFolder(token, home), SHEET_WAIT_MS) : '';
  return said ? { ...JSON.parse(said) as SavedFolder, of: files.length } : null;
}

/** Work the window still owes the engine before it exports (SVG pictures being drawn, app/window-work.ts). */
export function beforeSave(work: () => Promise<unknown>): void { pendingWork = work; }

/** A link click that would download: on Android it goes through the save sheet instead and answers the name the file got, '' when it was not saved. Null: the browser downloads it. */
export async function download(href: string, name = ''): Promise<string | null> {
  if (onAndroid()) return saveToDevice({ href, name });
  const link = document.createElement('a');
  link.href = href;
  link.download = name;
  link.click();
  return null;
}

/** Fetches an export before saving it, so the engine's refusal is thrown in its own words instead of being lost in a link; answers what had to be left out, and where it went as `download` does. */
export async function downloadExport(href: string): Promise<Skipped & { saved: string | null }> {
  if (onAndroid()) {
    let skipped: Skipped = { count: 0, names: '' };
    const saved = await saveToDevice({ href, name: '' }, left => { skipped = left; });
    return { ...skipped, saved };
  }
  const response = await fetch(href, { headers: keyHeaders() });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`);
  }
  const disposition = response.headers.get('Content-Disposition') || '';
  const encoded = /filename\*=UTF-8''([^;]+)/.exec(disposition)?.[1];
  const url = URL.createObjectURL(await response.blob());
  void download(url, encoded ? decodeURIComponent(encoded) : /filename="([^"]+)"/.exec(disposition)?.[1] || '');
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
  return { ...skippedIn(response), saved: null };
}

export function gpu(): 'webgpu' | 'webgl2' | 'cpu' {
  if ('gpu' in navigator) return 'webgpu';
  try { return document.createElement('canvas').getContext('webgl2') ? 'webgl2' : 'cpu'; } catch { return 'cpu'; }
}

function paint(): void {
  const root = document.documentElement;
  const form = formFactor();
  if (root.getAttribute('data-platform') !== 'android') root.setAttribute('data-platform', 'android');
  if (root.getAttribute('data-form') !== form) root.setAttribute('data-form', form);
  root.toggleAttribute('data-keys', platform()?.keyboard === true);
}

/** Files other apps handed to FormRef arrive as names in the engine's inbox; `open` gets each as a File. */
export function mountAndroid(open: (files: File[]) => void): void {
  if (!onAndroid()) return;
  (window as Win).__formrefAndroidDone = (token, text) => {
    const cb = waiting.get(token);
    waiting.delete(token);
    cb?.(text);
  };
  (window as Win).__formrefOpen = names => {
    void Promise.all(names.map(async name => {
      const path = `/api/android/inbox/${encodeURIComponent(name)}`;
      const response = await fetch(path);
      if (!response.ok) return null;
      const file = new File([await response.blob()], name, { type: response.headers.get('Content-Type')?.split(';')[0] || '' });
      void fetch(path, { method: 'DELETE', headers: keyHeaders() }).catch(() => undefined);
      return file;
    })).then(files => { const got = files.filter((f): f is File => !!f); if (got.length) open(got); });
  };
  paint();
  document.documentElement.setAttribute('data-gpu', gpu());
  window.addEventListener('form-platform', paint);
}
