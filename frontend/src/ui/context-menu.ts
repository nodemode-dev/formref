import { icon } from './icons';
import type { IconName } from './icons';
import { barFloor, local, menuCap, viewH, viewW } from './menu';
import { rootZoom } from '../lib/ui-scale';
import { onWindowResize } from './typing';

export type MenuEntry =
  | { separator: true }
  | { section: string }
  | { label: string; own?: boolean; icon?: IconName; swatch?: string; shortcut?: string; disabled?: boolean; checked?: boolean; danger?: boolean; action?: () => void; children?: MenuEntry[] };

type ActionEntry = Extract<MenuEntry, { label: string }>;

const MARGIN = 8;
const MORE = '<svg viewBox="0 0 12 8"><path d="M1.5 1.5 6 6l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';

export class ContextMenu {
  private readonly layers: HTMLElement[] = [];
  private restoreFocus: HTMLElement | null = null;
  private floor = MARGIN;

  constructor(private readonly root: HTMLElement) {
    document.addEventListener('pointerdown', event => {
      if (this.layers.length && !this.layers.some(layer => layer.contains(event.target as Node))) this.close();
    }, true);
    window.addEventListener('blur', () => this.close());
    onWindowResize(() => this.close(), () => this.refit());
  }

  private refit() {
    for (const layer of this.layers) {
      layer.style.maxHeight = `${menuCap(this.floor)}px`;
      layer.style.top = `${Math.max(this.floor, Math.min(parseFloat(layer.style.top), viewH() - layer.offsetHeight - MARGIN))}px`;
      this.showMore(layer);
    }
  }

  get open(): boolean {
    return this.layers.length > 0;
  }

  show(entries: MenuEntry[], x: number, y: number) {
    this.close();
    this.floor = Math.max(MARGIN, barFloor());
    this.restoreFocus = document.activeElement as HTMLElement | null;
    const layer = this.layer(entries, 0);
    const z = rootZoom();
    this.place(layer, x / z, y / z, null);
    this.focusFirst(layer);
  }

  close() {
    while (this.layers.length) this.layers.pop()!.remove();
    this.restoreFocus?.focus?.({ preventScroll: true });
    this.restoreFocus = null;
  }

  private layer(entries: MenuEntry[], depth: number): HTMLElement {
    const layer = document.createElement('div');
    layer.className = 'ctx-menu';
    layer.setAttribute('role', 'menu');
    layer.style.visibility = 'hidden';
    const list = document.createElement('div');
    list.className = 'ctx-list';
    list.setAttribute('role', 'none');
    const more = document.createElement('div');
    more.className = 'ctx-more';
    more.setAttribute('aria-hidden', 'true');
    more.innerHTML = MORE;
    for (const entry of entries) list.append(this.row(entry, depth));
    layer.append(list, more);
    layer.addEventListener('keydown', event => this.keys(event, layer, depth));
    list.addEventListener('scroll', () => { this.trim(depth + 1); this.showMore(layer); }, { passive: true });
    this.root.append(layer);
    this.layers.push(layer);
    return layer;
  }

  private row(entry: MenuEntry, depth: number): HTMLElement {
    if ('separator' in entry) {
      const line = document.createElement('div');
      line.className = 'ctx-sep';
      line.setAttribute('role', 'separator');
      return line;
    }
    if ('section' in entry) {
      const head = document.createElement('div');
      head.className = 'ctx-section';
      head.textContent = entry.section;
      return head;
    }
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'ctx-item';
    button.setAttribute('role', 'menuitem');
    if (entry.danger) button.classList.add('danger');
    if (entry.checked) button.classList.add('checked');
    button.disabled = !!entry.disabled;
    const glyph = document.createElement('span');
    glyph.className = 'ctx-icon';
    if (entry.swatch) {
      // A colour entry shows its colour as a dot; the current colour gets a ring instead of the tick.
      const dot = document.createElement('span');
      dot.className = 'ctx-swatch';
      dot.style.setProperty('--swatch', entry.swatch);
      glyph.append(dot);
    } else if (entry.checked) glyph.append(icon('todo'));
    else if (entry.icon) glyph.append(icon(entry.icon));
    const label = document.createElement('span');
    label.className = 'ctx-label';
    if (entry.own) label.dataset.noI18n = '';
    label.textContent = entry.label;
    const hint = document.createElement('span');
    hint.className = 'ctx-hint';
    if (entry.children) hint.append(icon('chevron-right'));
    else hint.textContent = entry.shortcut || '';
    button.append(glyph, label, hint);
    if (entry.children) {
      button.setAttribute('aria-haspopup', 'menu');
      const openChild = () => this.openChild(button, entry, depth);
      button.addEventListener('pointerenter', openChild);
      button.addEventListener('click', openChild);
    } else {
      button.addEventListener('pointerenter', () => this.trim(depth + 1));
      button.addEventListener('click', () => {
        if (button.disabled) return;
        this.close();
        entry.action?.();
      });
    }
    return button;
  }

  private openChild(button: HTMLButtonElement, entry: ActionEntry, depth: number) {
    if (button.disabled || !entry.children) return;
    if (this.layers[depth + 1]?.dataset.owner === entry.label) return;
    this.trim(depth + 1);
    const child = this.layer(entry.children, depth + 1);
    child.dataset.owner = entry.label;
    const rect = local(button.getBoundingClientRect());
    this.place(child, rect.right - 2, rect.top - 5, rect);
  }

  private trim(depth: number) {
    while (this.layers.length > depth) this.layers.pop()!.remove();
  }

  private place(layer: HTMLElement, x: number, y: number, anchor: DOMRect | null) {
    layer.style.maxHeight = `${menuCap(this.floor)}px`;
    const width = layer.offsetWidth, height = layer.offsetHeight, vw = viewW(), vh = viewH();
    let left = x;
    let top = y;
    if (left + width > vw - MARGIN) left = anchor ? anchor.left - width + 2 : vw - width - MARGIN;
    if (top + height > vh - MARGIN) top = Math.max(MARGIN, vh - height - MARGIN);
    layer.style.left = `${Math.max(MARGIN, left)}px`;
    layer.style.top = `${Math.max(this.floor, top)}px`;
    this.showMore(layer, true);
    layer.style.visibility = '';
  }

  private showMore(layer: HTMLElement, instant = false) {
    const list = layer.firstElementChild as HTMLElement;
    const more = list.scrollHeight - list.clientHeight - list.scrollTop > 1;
    if (instant) layer.classList.add('no-fade');
    if (layer.classList.contains('has-more') !== more) layer.classList.toggle('has-more', more);
    if (instant) {
      void getComputedStyle(layer.lastElementChild ?? layer).opacity;
      layer.classList.remove('no-fade');
    }
  }

  private items(layer: HTMLElement): HTMLButtonElement[] {
    return [...layer.querySelectorAll<HTMLButtonElement>('.ctx-item:not(:disabled)')];
  }

  private focusFirst(layer: HTMLElement) {
    this.items(layer)[0]?.focus({ preventScroll: true });
  }

  private keys(event: KeyboardEvent, layer: HTMLElement, depth: number) {
    const items = this.items(layer);
    const index = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      items[(index + step + items.length) % items.length]?.focus();
    } else if (event.key === 'ArrowRight') {
      const current = items[index];
      if (current?.getAttribute('aria-haspopup')) {
        event.preventDefault();
        current.click();
        const child = this.layers[depth + 1];
        if (child) this.focusFirst(child);
      }
    } else if (event.key === 'ArrowLeft' && depth > 0) {
      event.preventDefault();
      this.trim(depth);
      const parent = this.layers[depth - 1];
      parent?.querySelector<HTMLElement>(`[aria-haspopup]`)?.focus({ preventScroll: true });
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      if (depth > 0) this.trim(depth);
      else this.close();
    }
  }
}
