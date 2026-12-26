import { api, request } from './api';

const LOOK_MS = 5000;
const QUIET_MS = 17000;
const PONG_MS = 3000;
const SLOW_MS = 8000;
const LATE_MS = 1000;
const OPEN_MS = 6000;
const ECHO_MS = 1500;
const BACKOFF_MS = [500, 1000, 2000, 4000, 8000, 15000];

export interface BoardHooks {
  revision(revision: number): void;
  deleted(): void;
  consent(data: Record<string, unknown>): void;
  up(): void;
  down(): void;
}

const regained = new Set<() => void>();
let links = 0;

/** Calls fn when a board link that was lost or silent is open again, so that what was missed can be read. */
export function onRegained(fn: () => void): void { regained.add(fn); }

/** Calls fn each time the person comes back to the window: shown again, thawed, focused, or resumed by the phone's app. */
export function onReturn(fn: () => void): () => void {
  const seen = (): void => { if (document.visibilityState === 'visible') fn(); };
  const names = ['pageshow', 'focus', 'online', 'form-resume'];
  document.addEventListener('visibilitychange', seen);
  document.addEventListener('resume', seen);
  for (const n of names) window.addEventListener(n, seen);
  return () => {
    document.removeEventListener('visibilitychange', seen);
    document.removeEventListener('resume', seen);
    for (const n of names) window.removeEventListener(n, seen);
  };
}

/** The engine's event stream for one board. A stream that does not answer when asked is replaced. */
export class BoardLink {
  private source: EventSource | null = null;
  private name = '';
  private asked = 0;
  private heard = 0;
  private told = 0;
  private refusals = -1;
  private attempt = 0;
  private lost = false;
  private probe: number | undefined;
  private opening: number | undefined;
  private retry: number | undefined;
  private echo: number | undefined;
  private readonly beat: number;
  private readonly unbind: () => void;

  constructor(private readonly id: string, private readonly hooks: BoardHooks) {
    this.unbind = onReturn(() => this.check());
    this.beat = window.setInterval(() => {
      if (document.visibilityState === 'visible' && performance.now() - this.heard > QUIET_MS) this.check();
    }, LOOK_MS);
    this.open();
  }

  close(): void {
    this.forget();
    this.unbind();
    window.clearInterval(this.beat);
    window.clearTimeout(this.echo);
  }

  check(): void {
    if (this.probe !== undefined || this.opening !== undefined) return;
    if (this.source) this.ping(this.source);
    else this.renew();
  }

  /** The window's own change got this revision; the stream should say so too. */
  expect(revision: number): void {
    window.clearTimeout(this.echo);
    this.echo = window.setTimeout(() => { if (this.told < revision) this.check(); }, ECHO_MS);
  }

  private forget(): void {
    window.clearTimeout(this.probe);
    window.clearTimeout(this.opening);
    window.clearTimeout(this.retry);
    this.probe = this.opening = this.retry = undefined;
    this.source?.close();
    this.source = null;
  }

  private renew(): void {
    this.forget();
    this.lost = true;
    this.open();
  }

  private fail(): void {
    this.forget();
    this.lost = true;
    this.hooks.down();
    this.retry = window.setTimeout(() => { this.retry = undefined; this.open(); }, BACKOFF_MS[Math.min(this.attempt++, BACKOFF_MS.length - 1)]);
  }

  private ping(source: EventSource): void {
    const n = ++this.asked;
    const sent = performance.now();
    let answered = false;
    const wait = (ms: number, last: boolean): void => {
      const from = performance.now();
      this.probe = window.setTimeout(() => {
        this.probe = undefined;
        if (this.source !== source) return;
        if (performance.now() - from > ms + LATE_MS) this.ping(source);
        else if (!answered && !last) wait(SLOW_MS - (performance.now() - sent), true);
        else this.renew();
      }, ms);
    };
    wait(PONG_MS, false);
    request<{ live: boolean }>(`/boards/${this.id}/events/ping?link=${this.name}&n=${n}`, { cache: 'no-store' }).then(
      r => { answered = true; if (!r.live && this.source === source && n === this.asked) this.renew(); },
      () => { answered = true; },
    );
  }

  private open(): void {
    this.name = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${++links}`;
    const source = this.source = api.events(this.id, this.name, this.refusals);
    this.heard = performance.now();
    this.opening = window.setTimeout(() => this.fail(), OPEN_MS);
    const on = (name: string, take: (data: Record<string, unknown>) => void): void => source.addEventListener(name, event => {
      if (this.source !== source) return;
      this.heard = performance.now();
      take(JSON.parse((event as MessageEvent<string>).data) as Record<string, unknown>);
    });
    on('hello', data => {
      window.clearTimeout(this.opening);
      this.opening = undefined;
      this.attempt = 0;
      this.refusals = Number(data.refusals);
      this.hooks.up();
      if (!this.lost) return;
      this.lost = false;
      for (const fn of regained) fn();
    });
    on('ping', () => undefined);
    on('pong', data => {
      if (data.n !== this.asked) return;
      window.clearTimeout(this.probe);
      this.probe = undefined;
    });
    on('revision', data => { this.told = Number(data.revision); this.hooks.revision(this.told); });
    on('consent', data => { this.refusals = Number(data.refusals); this.hooks.consent(data); });
    on('deleted', () => { this.close(); this.hooks.deleted(); });
    source.addEventListener('error', () => { if (this.source === source) this.fail(); });
  }
}
