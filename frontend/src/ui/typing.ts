import { onAndroid } from '../lib/android';

const FIELD = 'input:not([type="checkbox"], [type="radio"], [type="range"], [type="button"], [type="color"], [type="file"]), textarea, select, [contenteditable="true"]';
const EDGE = 8;

export function typingIn(within: Node): HTMLElement | null {
  const at = document.activeElement;
  return at instanceof HTMLElement && at.matches(FIELD) && within.contains(at) ? at : null;
}

/** The keyboard changes only the height, so a menu or list goes back to its place then and closes for any other resize. */
export function onWindowResize(close: () => void, place: () => void): void {
  let wide = window.innerWidth;
  window.addEventListener('resize', () => {
    const same = window.innerWidth === wide;
    wide = window.innerWidth;
    if (same && onAndroid()) place();
    else close();
  });
}

/** Keeps the field being typed in on the visible page. One on the board follows the board, so the board moves instead. */
export function keepFieldInView(board: HTMLElement, pan: (dy: number) => void): void {
  if (!onAndroid()) return;
  let frame = 0;
  const reveal = (): void => {
    const at = typingIn(document);
    if (!at) return;
    if (!board.contains(at)) { at.scrollIntoView({ block: 'nearest', inline: 'nearest' }); return; }
    const f = at.getBoundingClientRect(), b = board.getBoundingClientRect();
    const dy = Math.max(b.top + EDGE - f.top, Math.min(0, b.bottom - EDGE - f.bottom));
    if (dy < 0 || f.top < b.top + EDGE) pan(dy);
  };
  const later = (): void => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => { frame = requestAnimationFrame(reveal); });
  };
  window.addEventListener('resize', later);
}
