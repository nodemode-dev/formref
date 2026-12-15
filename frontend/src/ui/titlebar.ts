import { nativeInvoke } from '../lib/host';
import { icon } from './icons';

type Edge = 'North' | 'South' | 'East' | 'West' | 'NorthEast' | 'NorthWest' | 'SouthEast' | 'SouthWest';
interface Win {
  minimize(): Promise<void>;
  toggleMaximize(): Promise<void>;
  close(): Promise<void>;
  isMaximized(): Promise<boolean>;
  startResizeDragging(edge: Edge): Promise<void>;
}
interface TitlebarState { mode?: string; desktop?: boolean; setting?: boolean }

const EDGES: Edge[] = ['North', 'South', 'East', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest'];
const root = document.documentElement;
let desktop = root.classList.contains('has-desktop-titlebar');

export const ownTitlebar = (): boolean => root.classList.contains('has-own-titlebar');

/** The Linux desktop app, where Use the Desktop's Titlebar is offered. */
export const linuxDesktop = (): boolean => (ownTitlebar() || root.classList.contains('has-desktop-titlebar')) && /Linux/.test(navigator.platform || navigator.userAgent);

export const desktopTitlebar = (): boolean => desktop;

export async function toggleDesktopTitlebar(say: (text: string) => void): Promise<void> {
  const answer = await nativeInvoke<TitlebarState>('titlebar_set', { desktop: !desktop })?.catch(() => null);
  if (!answer) { say("The titlebar setting could not be saved."); return; }
  desktop = answer.desktop === true;
  say(desktop ? "FormRef uses the desktop's titlebar from the next start." : 'FormRef draws its own titlebar from the next start.');
}

function currentWindow(): Win | null {
  const api = (window as unknown as { __TAURI__?: { window?: { getCurrentWindow(): Win } } }).__TAURI__?.window;
  try { return api ? api.getCurrentWindow() : null; } catch { return null; }
}

function button(cap: string, label: string, ...shapes: string[]): HTMLButtonElement {
  const node = document.createElement('button');
  node.type = 'button';
  node.className = `caption-btn${cap === 'close' ? ' is-close' : ''}`;
  node.dataset.cap = cap;
  node.title = label;
  node.setAttribute('aria-label', label);
  for (const shape of shapes) {
    const holder = document.createElement('span');
    holder.className = 'caption-ic';
    holder.dataset.ic = shape;
    holder.append(icon(shape));
    node.append(holder);
  }
  return node;
}

/** Linux and Windows: minimise, maximise or restore and close at the far right of the titlebar, empty titlebar space moves
 *  the window (double-click maximises), and thin edges resize it on every side. */
export function mountCaptionButtons(header: HTMLElement | null): void {
  if (!header || !ownTitlebar()) return;
  const win = currentWindow();
  if (!win) return;
  for (const node of [header, ...header.querySelectorAll<HTMLElement>('.title-context, .board-tabs, .title-lead')]) node.setAttribute('data-tauri-drag-region', '');
  const box = document.createElement('div');
  box.className = 'caption';
  box.setAttribute('role', 'group');
  box.setAttribute('aria-label', 'Window');
  const max = button('max', 'Maximise', 'cap-max', 'cap-restore');
  box.append(button('min', 'Minimise', 'cap-min'), max, button('close', 'Close', 'cap-close'));
  header.append(box);
  let maximized: boolean | null = null;
  const look = async (): Promise<void> => {
    const now = await win.isMaximized().catch(() => false);
    if (now === maximized) return;
    maximized = now;
    root.classList.toggle('is-maximized', now);
    max.querySelector<HTMLElement>('[data-ic="cap-max"]')!.hidden = now;
    max.querySelector<HTMLElement>('[data-ic="cap-restore"]')!.hidden = !now;
    const label = now ? 'Restore' : 'Maximise';
    max.title = label;
    max.setAttribute('aria-label', label);
  };
  box.addEventListener('click', event => {
    const cap = (event.target as Element).closest<HTMLElement>('[data-cap]')?.dataset.cap;
    if (cap === 'min') void win.minimize().catch(() => undefined);
    else if (cap === 'max') void win.toggleMaximize().then(look, () => undefined);
    else if (cap === 'close') void win.close().catch(() => undefined);
  });
  const edges = document.createElement('div');
  edges.className = 'window-edges';
  edges.setAttribute('aria-hidden', 'true');
  for (const edge of EDGES) {
    const node = document.createElement('div');
    node.className = 'window-edge';
    node.dataset.edge = edge;
    edges.append(node);
  }
  document.body.append(edges);
  edges.addEventListener('pointerdown', event => {
    const edge = (event.target as HTMLElement).dataset.edge as Edge | undefined;
    if (edge && event.button === 0 && !maximized) { event.preventDefault(); void win.startResizeDragging(edge).catch(() => undefined); }
  });
  window.addEventListener('resize', () => { void look(); });
  void look();
}
