import { icon } from './icons';
import { onLanguage, t } from '../lib/i18n';
import { rootZoom } from '../lib/ui-scale';
import { onWindowResize } from './typing';

/** A command id, a separator, or a submenu of further items. */
export type MenuItem = string | '-' | SubMenu;
export interface SubMenu { label: string; items: MenuItem[] }
/** A menubar menu: its label and its items; a function is called afresh each time the menu opens. */
export interface MenuDef { label: string; items: MenuItem[] | (() => MenuItem[]) }

export interface MenuCommand { id: string; checked?: () => boolean }
/** What the menus need from the command registry. */
export interface MenuCommands {
  get(id: string): MenuCommand | undefined;
  label(command: MenuCommand): string;
  enabled(command: MenuCommand): boolean;
  keyLabel(command: MenuCommand): string;
  /** The command's first key combo as the registry writes it ('mod+shift+s'). */
  keyCombo(command: MenuCommand): string | undefined;
  run(id: string): void;
  /** Whether a key event is a command's shortcut; a shortcut wins over a menu's Alt letter. */
  shortcut(event: KeyboardEvent): boolean;
}

const isSub = (i: MenuItem): i is SubMenu => typeof i === 'object';
const anyDialogOpen = (): boolean => !!document.querySelector('dialog[open], .ctx-menu');

function el<T extends HTMLElement>(html: string): T {
  const holder = document.createElement('template');
  holder.innerHTML = html;
  return holder.content.firstElementChild as T;
}
const q = (root: HTMLElement, selector: string): HTMLElement => root.querySelector<HTMLElement>(selector)!;
function setText(node: HTMLElement, text: string): void { if (node.textContent !== text) node.textContent = text; }
function setClass(node: Element, name: string, on: boolean): void { if (node.classList.contains(name) !== on) node.classList.toggle(name, on); }
function setDisabled(node: HTMLButtonElement, on: boolean): void { if (node.disabled !== on) node.disabled = on; }

const MENU_SHARE = 0.75, MENU_PAD = 4;
export const viewW = (): number => window.innerWidth / rootZoom();
export const viewH = (): number => window.innerHeight / rootZoom();
export const local = (r: DOMRect): DOMRect => { const z = rootZoom(); return z === 1 ? r : new DOMRect(r.x / z, r.y / z, r.width / z, r.height / z); };
export const menuCap = (top: number): number => Math.max(0, Math.min(Math.floor(viewH() * MENU_SHARE), Math.floor(viewH() - top - MENU_PAD)));
export const barFloor = (): number => { const bar = document.querySelector('.menubar'); const r = bar ? local(bar.getBoundingClientRect()) : null; return r && r.height > 0 ? r.bottom + MENU_PAD : MENU_PAD; };

/** Items without the ids no command answers to; a submenu left empty goes too, and no separator is left leading, trailing or doubled. */
export function trimMenu(items: MenuItem[], commands: MenuCommands): MenuItem[] {
  const out: MenuItem[] = [];
  for (const i of items) {
    if (i === '-') { if (out.length && out[out.length - 1] !== '-') out.push(i); continue; }
    if (isSub(i)) { const inner = trimMenu(i.items, commands); if (inner.length) out.push({ label: i.label, items: inner }); continue; }
    if (commands.get(i)) out.push(i);
  }
  while (out.length && out[out.length - 1] === '-') out.pop();
  return out;
}

export const itemsOf = (def: MenuDef, commands: MenuCommands): MenuItem[] => trimMenu(typeof def.items === 'function' ? def.items() : def.items, commands);

export class PopupMenu {
  readonly panel: HTMLElement;
  private readonly list: HTMLElement;
  private rows: Array<{ id: string; node: HTMLButtonElement }> = [];
  private subs: Array<{ sub: SubMenu; node: HTMLButtonElement; menu: PopupMenu }> = [];
  private key = '';
  private openSub: PopupMenu | null = null;
  private subTop = 0;
  private floor: number | null = null;
  onClose: (() => void) | null = null;

  constructor(private readonly commands: MenuCommands, private readonly parent: PopupMenu | null = null) {
    this.panel = el<HTMLElement>('<div class="menu" role="menu" data-no-i18n hidden><div class="menu-list" role="none"></div><div class="menu-more" aria-hidden="true"><svg viewBox="0 0 12 8"><path d="M1.5 1.5 6 6l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg></div></div>');
    this.list = q(this.panel, '.menu-list');
    document.getElementById('overlay-root')?.appendChild(this.panel);
    this.panel.addEventListener('contextmenu', (e) => e.preventDefault());
    this.list.addEventListener('scroll', () => { if (this.list.scrollTop !== this.subTop) this.closeSub(); this.showMore(); }, { passive: true });
  }

  get isOpen(): boolean { return !this.panel.hidden; }

  contains(node: Node): boolean { return this.panel.contains(node) || !!this.openSub?.contains(node); }

  setItems(items: MenuItem[]): void {
    const key = JSON.stringify(items);
    if (key === this.key) return;
    this.key = key;
    this.closeSub();
    for (const s of this.subs) s.menu.dispose();
    this.list.replaceChildren();
    this.rows = [];
    this.subs = [];
    for (const item of items) {
      if (item === '-') { this.list.appendChild(el<HTMLElement>('<div class="menu-sep"></div>')); continue; }
      if (isSub(item)) {
        const node = el<HTMLButtonElement>('<button class="menu-item menu-sub" role="menuitem" aria-haspopup="menu" type="button"><span class="menu-check"></span><span class="menu-label"></span><span class="menu-keys"></span></button>');
        q(node, '.menu-keys').append(icon('chevron-right'));
        setText(q(node, '.menu-label'), t(item.label));
        const menu = new PopupMenu(this.commands, this);
        menu.setItems(item.items);
        node.addEventListener('pointerenter', () => this.showSub(menu, node));
        node.addEventListener('click', () => this.showSub(menu, node));
        this.subs.push({ sub: item, node, menu });
        this.list.appendChild(node);
        continue;
      }
      const cmd = this.commands.get(item);
      if (!cmd) continue;
      const node = el<HTMLButtonElement>('<button class="menu-item" role="menuitem" type="button"><span class="menu-check"></span><span class="menu-label"></span><span class="menu-keys"></span></button>');
      q(node, '.menu-check').append(icon('check'));
      node.addEventListener('pointerenter', () => this.closeSub());
      node.addEventListener('click', () => { this.root().close(); this.commands.run(item); });
      this.rows.push({ id: item, node });
      this.list.appendChild(node);
    }
  }

  private dispose(): void {
    for (const s of this.subs) s.menu.dispose();
    this.panel.remove();
  }

  private root(): PopupMenu { let m: PopupMenu = this; while (m.parent) m = m.parent; return m; }

  /** The rows a key can reach, in order: the enabled commands and submenu rows. */
  items(): HTMLButtonElement[] { return Array.from(this.list.children).filter((n): n is HTMLButtonElement => n instanceof HTMLButtonElement && !n.disabled); }

  /** This menu or, following the open submenus, the innermost one showing. */
  deepest(): PopupMenu { let m: PopupMenu = this; while (m.openSub?.isOpen) m = m.openSub; return m; }

  openSubAt(row: HTMLElement): PopupMenu | null {
    const s = this.subs.find((x) => x.node === row);
    if (!s) return null;
    this.showSub(s.menu, row);
    return s.menu;
  }

  /** Closes this submenu and puts focus back on its row in the menu above; false for a menu with none above. */
  leave(): boolean {
    const p = this.parent;
    if (!p) return false;
    const row = p.subs.find((x) => x.menu === this)?.node;
    p.closeSub();
    row?.focus();
    return true;
  }

  private showSub(menu: PopupMenu, row: HTMLElement): void {
    if (this.openSub === menu && menu.isOpen) return;
    this.closeSub();
    this.openSub = menu;
    this.subTop = this.list.scrollTop;
    setClass(row, 'is-open', true);
    menu.onClose = () => setClass(row, 'is-open', false);
    menu.openBeside(local(row.getBoundingClientRect()));
  }

  private closeSub(): void {
    const s = this.openSub;
    this.openSub = null;
    s?.close();
  }

  /** Refreshes labels, checks and enabled states, then shows the menu at the point x, y, flipped when there is no room, never above the menu bar, with the bar menus' cap. */
  openAt(clientX: number, clientY: number): void {
    this.floor = barFloor();
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    this.panel.style.maxHeight = `${menuCap(this.floor)}px`;
    this.list.scrollTop = 0;
    const z = rootZoom(), x = clientX / z, y = clientY / z, vw = viewW(), vh = viewH();
    const w = this.panel.offsetWidth, h = this.panel.offsetHeight;
    const fitsRight = x + w <= vw - 4, fitsBelow = y + h <= vh - 4;
    const left = Math.max(4, Math.min(fitsRight ? x : x - w, vw - w - 4));
    const top = Math.max(this.floor, Math.min(fitsBelow ? y : y - h, vh - h - 4));
    this.panel.style.left = `${Math.round(left)}px`;
    this.panel.style.top = `${Math.round(top)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  /** A bar menu just under its button: never moved up, capped to three quarters of the window and the room below, the rest scrolls. */
  openUnder(x: number, y: number): void {
    this.floor = y;
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    this.panel.style.maxHeight = `${menuCap(y)}px`;
    this.list.scrollTop = 0;
    const w = this.panel.offsetWidth;
    const left = Math.max(MENU_PAD, Math.min(x, viewW() - w - MENU_PAD));
    this.panel.style.left = `${Math.round(left)}px`;
    this.panel.style.top = `${Math.round(y)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  /** A submenu beside its row: to the right, or to the left when the right has no room; never above its root menu's floor. */
  private openBeside(row: DOMRect): void {
    this.refresh();
    this.panel.style.visibility = 'hidden';
    this.panel.hidden = false;
    const floor = this.root().floor, pad = MENU_PAD;
    this.panel.style.maxHeight = floor === null ? '' : `${menuCap(floor)}px`;
    this.list.scrollTop = 0;
    const w = this.panel.offsetWidth, h = this.panel.offsetHeight;
    const right = row.right - 2, left = row.left - w + 2;
    const x = right + w <= viewW() - pad ? right : Math.max(pad, left);
    const y = Math.max(floor ?? pad, Math.min(row.top - pad, viewH() - h - pad));
    this.panel.style.left = `${Math.round(x)}px`;
    this.panel.style.top = `${Math.round(y)}px`;
    this.showMore(true);
    this.panel.style.visibility = '';
  }

  /** The more-below hint shows while rows remain under the list's bottom edge; instant sets it with no fade, for the first painted frame. */
  private showMore(instant = false): void {
    const l = this.list;
    const more = this.root().floor !== null && !this.panel.hidden && l.scrollHeight - l.clientHeight - l.scrollTop > 1;
    if (instant) setClass(this.panel, 'no-fade', true);
    setClass(this.panel, 'has-more', more);
    if (instant) { void getComputedStyle(this.panel.lastElementChild ?? this.panel).opacity; setClass(this.panel, 'no-fade', false); }
  }

  private refresh(): void {
    for (const r of this.rows) {
      const cmd = this.commands.get(r.id);
      if (!cmd) continue;
      setText(q(r.node, '.menu-label'), t(this.commands.label(cmd)));
      setText(q(r.node, '.menu-keys'), this.commands.keyLabel(cmd));
      setDisabled(r.node, !this.commands.enabled(cmd));
      setClass(r.node, 'is-checked', !!cmd.checked?.());
    }
  }

  /** Re-labels every row and submenu in place after a language change; only text changes, no node is rebuilt. */
  relabel(): void {
    this.refresh();
    for (const s of this.subs) { setText(q(s.node, '.menu-label'), t(s.sub.label)); s.menu.relabel(); }
  }

  refit(): void {
    const floor = this.root().floor ?? MENU_PAD;
    this.panel.style.maxHeight = `${menuCap(floor)}px`;
    this.panel.style.top = `${Math.round(Math.max(floor, Math.min(parseFloat(this.panel.style.top), viewH() - this.panel.offsetHeight - MENU_PAD)))}px`;
    this.showMore();
    this.openSub?.refit();
  }

  close(): void {
    this.closeSub();
    if (this.panel.hidden) return;
    this.panel.hidden = true;
    this.onClose?.();
  }
}

export class MenuBar {
  private readonly bars: Array<{ btn: HTMLButtonElement; menu: PopupMenu; def: MenuDef }> = [];
  private openIndex = -1;
  private returnTo: HTMLElement | null = null;
  private typed = '';
  private typedAt = 0;
  private altLone = false;
  private barBack: HTMLElement | null = null;

  constructor(private readonly host: HTMLElement, private readonly commands: MenuCommands, defs: MenuDef[]) {
    for (const def of defs) {
      const btn = el<HTMLButtonElement>('<button class="menu-btn" type="button" aria-haspopup="menu" data-no-i18n></button>');
      setText(btn, t(def.label));
      host.appendChild(btn);
      const menu = new PopupMenu(commands);
      menu.setItems(itemsOf(def, commands));
      const idx = this.bars.length;
      menu.onClose = () => {
        if (this.openIndex === idx) {
          const inside = !!document.activeElement?.closest('.menu'), back = this.returnTo;
          this.openIndex = -1; setClass(btn, 'is-open', false);
          this.returnTo = null;
          if (inside && back?.isConnected) back.focus();
        }
      };
      btn.addEventListener('pointerdown', (e) => {
        if (e.button !== 0 || e.pointerType === 'touch') return;
        e.preventDefault();
        if (this.openIndex === idx) this.close(); else this.open(idx);
      });
      btn.addEventListener('click', (e) => {
        if ((e as PointerEvent).pointerType !== 'touch') return;
        if (this.openIndex === idx) this.close(); else this.open(idx);
      });
      btn.addEventListener('pointerenter', (e) => { if (e.pointerType !== 'touch' && this.openIndex >= 0 && this.openIndex !== idx) this.open(idx); });
      this.bars.push({ btn, menu, def });
    }
    document.addEventListener('pointerdown', (e) => {
      if (this.openIndex < 0) return;
      const m = this.bars[this.openIndex];
      const target = e.target as Node;
      if (!m.menu.contains(target) && !m.btn.contains(target)) this.close();
    }, true);
    window.addEventListener('blur', () => this.close());
    onWindowResize(() => this.close(), () => { if (this.openIndex >= 0) this.bars[this.openIndex].menu.refit(); });
    document.addEventListener('keydown', (e) => this.key(e), true);
    document.addEventListener('keyup', (e) => this.altUp(e), true);
    document.addEventListener('pointerdown', () => { this.altLone = false; }, true);
    window.addEventListener('blur', () => { this.altLone = false; setClass(document.documentElement, 'is-menu-mnemonics', false); });
    onLanguage(() => { for (const b of this.bars) { setText(b.btn, t(b.def.label)); b.menu.relabel(); } });
  }

  get isOpen(): boolean { return this.openIndex >= 0; }

  /** The bar takes keys only while it shows: not under the native menus, nor while the title bar is hidden. */
  private shown(): boolean { return this.bars.length > 0 && this.host.getClientRects().length > 0 && getComputedStyle(this.host).visibility !== 'hidden'; }

  /** Alt pressed and released alone puts focus on the first menu, ready for the arrows; Alt held underlines the first letters. */
  private altUp(e: KeyboardEvent): void {
    if (e.key !== 'Alt') return;
    setClass(document.documentElement, 'is-menu-mnemonics', false);
    if (!this.altLone) return;
    this.altLone = false;
    if (this.openIndex >= 0 || anyDialogOpen() || !this.shown()) return;
    e.preventDefault();
    const from = document.activeElement;
    this.barBack = from instanceof HTMLElement && !this.bars.some((b) => b.btn === from) ? from : this.barBack;
    this.bars[0].btn.focus();
  }

  /** Focus leaves the menu bar for where it was before Alt. */
  private leaveBar(): void {
    const back = this.barBack;
    this.barBack = null;
    if (back?.isConnected && back !== document.body) back.focus(); else (document.activeElement as HTMLElement | null)?.blur();
  }

  /** Keyboard: F10, or Alt with a menu's first letter, opens a menu; the arrows move through it and across the bar, Enter
   *  runs a row, Escape steps back, and letters jump to the next row that starts with them. */
  private key(e: KeyboardEvent): void {
    const stop = (): void => { e.preventDefault(); e.stopPropagation(); };
    const mac = /Mac/.test(navigator.platform);
    const name = e.key.toLowerCase();
    if (e.key === 'Alt') {
      if (!e.repeat && !mac && this.openIndex < 0 && !anyDialogOpen() && !e.ctrlKey && !e.metaKey && !e.shiftKey && this.shown()) { this.altLone = true; setClass(document.documentElement, 'is-menu-mnemonics', true); }
      return;
    }
    this.altLone = false;
    if (this.openIndex < 0) {
      if (anyDialogOpen() || e.ctrlKey || e.metaKey || !this.shown()) return;
      const at = this.bars.findIndex((b) => b.btn === document.activeElement);
      if (at >= 0 && !e.altKey && !e.shiftKey) {
        const focus = (i: number): void => this.bars[(i + this.bars.length) % this.bars.length].btn.focus();
        if (name === 'arrowright') { stop(); focus(at + 1); return; }
        if (name === 'arrowleft') { stop(); focus(at - 1); return; }
        if (name === 'home') { stop(); focus(0); return; }
        if (name === 'end') { stop(); focus(-1); return; }
        if (name === 'arrowdown' || name === 'arrowup' || name === 'enter' || e.key === ' ') { stop(); this.open(at, true); return; }
        if (name === 'escape') { stop(); this.leaveBar(); return; }
        if (e.key.length === 1 && /\S/.test(e.key)) {
          const hit = this.bars.findIndex((b) => (b.btn.textContent ?? '').trim().charAt(0).toLowerCase() === name);
          if (hit >= 0) { stop(); this.open(hit, true); }
          return;
        }
      }
      if (name === 'f10' && !e.altKey && !e.shiftKey) { stop(); this.open(0, true); return; }
      if (!e.altKey || e.shiftKey || mac || !/^Key[A-Z]$/.test(e.code) || this.commands.shortcut(e)) return;
      const letter = e.code.slice(3).toLowerCase(), hits = this.bars.map((b, i) => (b.btn.textContent ?? '').trim().charAt(0).toLowerCase() === letter ? i : -1).filter((i) => i >= 0);
      if (!hits.length) return;
      stop();
      this.open(hits[0], true);
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) { e.stopPropagation(); return; }
    const cur = this.bars[this.openIndex].menu.deepest(), items = cur.items(), row = document.activeElement, at = items.findIndex((n) => n === row);
    const go = (i: number): void => { if (items.length) items[(i + items.length) % items.length].focus(); };
    if (name === 'arrowdown') { stop(); go(at + 1); }
    else if (name === 'arrowup') { stop(); go(at < 0 ? -1 : at - 1); }
    else if (name === 'home') { stop(); go(0); }
    else if (name === 'end') { stop(); go(-1); }
    else if (name === 'arrowright') { stop(); const sub = at >= 0 ? cur.openSubAt(items[at]) : null; if (sub) sub.items()[0]?.focus(); else this.open((this.openIndex + 1) % this.bars.length, true); }
    else if (name === 'arrowleft') { stop(); if (!cur.leave()) this.open((this.openIndex + this.bars.length - 1) % this.bars.length, true); }
    else if ((name === 'enter' || e.key === ' ') && at >= 0) { stop(); const sub = cur.openSubAt(items[at]); if (sub) sub.items()[0]?.focus(); else items[at].click(); }
    else if (name === 'escape') { stop(); if (!cur.leave()) this.close(); }
    else if (name === 'tab') { stop(); this.close(); }
    else if (e.key.length === 1 && /\S/.test(e.key) && !e.shiftKey) {
      stop();
      const now = performance.now(), word = now - this.typedAt < 700 ? this.typed + name : name;
      this.typed = word;
      this.typedAt = now;
      const starts = (n: HTMLElement): boolean => (n.querySelector('.menu-label')?.textContent ?? '').trim().toLowerCase().startsWith(word);
      const from = word.length === 1 ? at + 1 : Math.max(0, at);
      for (let k = 0; k < items.length; k++) { const n = items[(from + k) % items.length]; if (starts(n)) { n.focus(); break; } }
    }
    else e.stopPropagation();
  }

  open(i: number, keyboard = false): void {
    const from = document.activeElement, keep = this.returnTo;
    this.shut();
    this.returnTo = keep ?? (keyboard && from instanceof HTMLElement && !from.closest('.menu') ? from : null);
    const b = this.bars[i];
    b.menu.setItems(itemsOf(b.def, this.commands));
    this.openIndex = i;
    setClass(b.btn, 'is-open', true);
    const r = local(b.btn.getBoundingClientRect());
    b.menu.openUnder(r.left, r.bottom + 4);
    if (keyboard) b.menu.items()[0]?.focus();
  }

  private shut(): void {
    if (this.openIndex < 0) return;
    const b = this.bars[this.openIndex];
    this.openIndex = -1;
    setClass(b.btn, 'is-open', false);
    b.menu.close();
  }

  close(): void {
    const inside = !!document.activeElement?.closest('.menu');
    this.shut();
    const back = this.returnTo;
    this.returnTo = null;
    if (inside && back && back.isConnected) back.focus();
  }
}
