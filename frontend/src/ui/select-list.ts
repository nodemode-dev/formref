import { t } from '../lib/i18n';
import { rootZoom } from '../lib/ui-scale';
import { icon } from './icons';

const PAD = 4;
const SEARCH_FROM = 16;
const TYPED_MS = 700;

const pop = document.createElement('div');
const find = document.createElement('input');
const list = document.createElement('div');
let owner: HTMLSelectElement | null = null;
let picked = 0;
let typed = '';
let typedAt = 0;

const listed = (n: EventTarget | null): n is HTMLSelectElement => n instanceof HTMLSelectElement && !n.multiple && n.size < 2 && !n.disabled && !n.hasAttribute('data-native');
const rows = (): HTMLButtonElement[] => Array.from(list.querySelectorAll<HTMLButtonElement>('.value-item:not(:disabled)'));

function mark(to: number): void {
  const all = rows();
  if (!all.length) return;
  picked = (to + all.length) % all.length;
  all.forEach((n, i) => n.classList.toggle('is-picked', i === picked));
  all[picked].scrollIntoView({ block: 'nearest' });
}

function close(focus: boolean): void {
  if (!owner) return;
  const back = owner;
  owner = null;
  pop.hidden = true;
  if (pop.matches(':popover-open')) pop.hidePopover();
  back.removeAttribute('aria-expanded');
  if (focus && back.isConnected) back.focus({ preventScroll: true });
}

function choose(value: string): void {
  const select = owner;
  close(true);
  if (!select || select.value === value) return;
  select.value = value;
  select.dispatchEvent(new Event('input', { bubbles: true }));
  select.dispatchEvent(new Event('change', { bubbles: true }));
}

function row(option: HTMLOptionElement, on: boolean): HTMLButtonElement {
  const node = document.createElement('button');
  node.type = 'button';
  node.className = 'value-item';
  node.tabIndex = -1;
  node.disabled = option.disabled;
  node.setAttribute('role', 'option');
  node.setAttribute('aria-selected', String(on));
  const tick = document.createElement('span');
  tick.className = 'value-tick';
  tick.append(icon('check'));
  const label = document.createElement('span');
  label.className = 'value-label';
  label.textContent = (option.textContent ?? '').trim();
  node.append(tick, label);
  node.addEventListener('click', () => choose(option.value));
  node.addEventListener('pointerenter', () => mark(rows().indexOf(node)));
  return node;
}

function fill(): void {
  if (!owner) return;
  const want = find.value.trim().toLowerCase();
  const made: HTMLElement[] = [];
  let heading = '';
  for (const option of Array.from(owner.options)) {
    if (option.hidden || (want && !(option.textContent ?? '').toLowerCase().includes(want))) continue;
    const group = option.parentElement instanceof HTMLOptGroupElement ? option.parentElement.label : '';
    if (group && group !== heading && !want) {
      const head = document.createElement('div');
      head.className = 'value-head';
      head.setAttribute('role', 'presentation');
      head.textContent = group;
      made.push(head);
    }
    heading = group;
    made.push(row(option, option.index === owner.selectedIndex));
  }
  list.replaceChildren(...made);
  mark(want ? 0 : Math.max(0, rows().findIndex(n => n.getAttribute('aria-selected') === 'true')));
}

function place(select: HTMLSelectElement): void {
  const r = select.getBoundingClientRect(), zoom = rootZoom();
  pop.style.minWidth = `${Math.round(r.width / zoom)}px`;
  const box = pop.getBoundingClientRect();
  const under = r.bottom + PAD;
  const top = under + box.height <= window.innerHeight - PAD ? under : Math.max(PAD, r.top - PAD - box.height);
  const left = Math.max(PAD, Math.min(r.left, window.innerWidth - box.width - PAD));
  pop.style.left = `${Math.round(left / zoom)}px`;
  pop.style.top = `${Math.round(top / zoom)}px`;
}

function open(select: HTMLSelectElement): void {
  close(false);
  owner = select;
  (select.closest('dialog') ?? document.getElementById('overlay-root') ?? document.body).append(pop);
  find.value = '';
  find.placeholder = t('Search');
  find.setAttribute('aria-label', t('Search'));
  find.hidden = select.options.length < SEARCH_FROM;
  list.setAttribute('aria-label', select.getAttribute('aria-label') ?? select.labels?.[0]?.querySelector('span')?.textContent?.trim() ?? '');
  pop.style.visibility = 'hidden';
  pop.style.minWidth = '';
  pop.hidden = false;
  if (typeof pop.showPopover === 'function') pop.showPopover();
  fill();
  place(select);
  pop.style.visibility = '';
  mark(picked);
  select.setAttribute('aria-expanded', 'true');
  (find.hidden ? list : find).focus({ preventScroll: true });
}

function keys(event: KeyboardEvent): void {
  event.stopPropagation();
  if (event.key === 'Escape' || event.key === 'Tab') {
    event.preventDefault();
    close(true);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    mark(picked + (event.key === 'ArrowDown' ? 1 : -1));
  } else if (event.key === 'Enter' || (event.key === ' ' && find.hidden)) {
    event.preventDefault();
    rows()[picked]?.click();
  } else if (find.hidden && (event.key === 'Home' || event.key === 'End')) {
    event.preventDefault();
    mark(event.key === 'Home' ? 0 : -1);
  } else if (find.hidden && event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
    const now = performance.now();
    typed = now - typedAt < TYPED_MS ? typed + event.key.toLowerCase() : event.key.toLowerCase();
    typedAt = now;
    const all = rows();
    const from = typed.length === 1 ? picked + 1 : picked;
    const at = all.findIndex((_, k) => (all[(from + k) % all.length].textContent ?? '').trim().toLowerCase().startsWith(typed));
    if (at >= 0) mark((from + at) % all.length);
  }
}

/** Every select opens the glass list in place of the system's; the select stays the control and gets the usual input and change. */
export function startSelectLists(): void {
  pop.className = 'value-list';
  pop.hidden = true;
  pop.setAttribute('popover', 'manual');
  pop.dataset.noI18n = '';
  find.className = 'value-search';
  find.type = 'search';
  find.autocomplete = 'off';
  find.spellcheck = false;
  list.className = 'value-rows';
  list.tabIndex = -1;
  list.setAttribute('role', 'listbox');
  pop.append(find, list);
  find.addEventListener('input', fill);
  pop.addEventListener('keydown', keys);
  document.addEventListener('mousedown', event => {
    if (event.button !== 0 || !listed(event.target)) return;
    event.preventDefault();
    if (owner === event.target) close(true);
    else open(event.target);
  }, true);
  document.addEventListener('pointerdown', event => {
    if (owner && event.target !== owner && !pop.contains(event.target as Node)) close(false);
  }, true);
  document.addEventListener('keydown', event => {
    if (!listed(event.target) || event.ctrlKey || event.metaKey) return;
    if (event.key !== ' ' && event.key !== 'Enter' && event.key !== 'F4' && !(event.altKey && event.key === 'ArrowDown')) return;
    event.preventDefault();
    event.stopPropagation();
    open(event.target);
  }, true);
  document.addEventListener('scroll', event => {
    if (owner && !pop.contains(event.target as Node)) close(false);
  }, true);
  window.addEventListener('blur', () => close(false));
  window.addEventListener('resize', () => close(false));
}
