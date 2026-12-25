import { keyHeaders } from './window-key';

export type FormFactor = 'desktop' | 'tablet' | 'phone';

interface Platform { os?: string; form?: string; keyboard?: boolean }

interface Bridge {
  save(token: string, path: string, name: string): void;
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

/** Saves what the engine serves at `href` (same origin) through Android's save sheet; answers the saved file's name, or '' when the person cancelled or it failed. */
export function saveToDevice(href: string, name = ''): Promise<string> {
  const b = bridge();
  const url = new URL(href, location.href);
  if (!b || url.origin !== location.origin) return Promise.resolve('');
  return ask(token => b.save(token, url.pathname + url.search, name), 600000);
}

let pendingWork: () => Promise<unknown> = () => Promise.resolve();

/** Work the window still owes the engine before it exports (SVG pictures being drawn, app/window-work.ts). */
export function beforeSave(work: () => Promise<unknown>): void { pendingWork = work; }

/** A link click that would download: on Android it goes through the save sheet instead, never the WebView's download. */
export function download(href: string, name = ''): void {
  if (onAndroid()) { void pendingWork().catch(() => undefined).then(() => saveToDevice(href, name)); return; }
  const link = document.createElement('a');
  link.href = href;
  link.download = name;
  link.click();
}

/** Fetches an export before saving it, so the engine's refusal is thrown in its own words instead of being lost in a link; answers what had to be left out. */
export async function downloadExport(href: string): Promise<{ count: number; names: string }> {
  if (onAndroid()) await pendingWork().catch(() => undefined);
  const response = await fetch(href, { headers: keyHeaders() });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${response.status})`);
  }
  const skipped = { count: Number(response.headers.get('X-FormRef-Skipped') || 0), names: decodeURIComponent(response.headers.get('X-FormRef-Skipped-Names') || '') };
  if (onAndroid()) { void response.body?.cancel(); void saveToDevice(href); return skipped; }
  const disposition = response.headers.get('Content-Disposition') || '';
  const encoded = /filename\*=UTF-8''([^;]+)/.exec(disposition)?.[1];
  const url = URL.createObjectURL(await response.blob());
  download(url, encoded ? decodeURIComponent(encoded) : /filename="([^"]+)"/.exec(disposition)?.[1] || '');
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
  return skipped;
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
