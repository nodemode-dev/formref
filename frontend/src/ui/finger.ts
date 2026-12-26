const REACH = 22;

export const VIEW_MOVED = 'form-view-moved';

let finger = false;
const note = (event: PointerEvent): void => { finger = event.pointerType === 'touch'; };
window.addEventListener('pointerdown', note, true);
window.addEventListener('pointermove', note, true);

export const byFinger = (): boolean => finger;

export const reach = (mouse: number): number => (finger ? Math.max(REACH, mouse) : mouse);

/** The handle a finger means: the nearest within reach, none when it is nearer to `centre`. */
export function nearestHandle<T extends Element>(handles: Iterable<T>, event: { clientX: number; clientY: number }, centre?: Element | null): T | null {
  if (!finger) return null;
  const far = (node: Element): number => {
    const r = node.getBoundingClientRect();
    return Math.hypot(event.clientX - r.left - r.width / 2, event.clientY - r.top - r.height / 2);
  };
  let best: T | null = null;
  let at = Math.min(REACH, centre ? far(centre) : Infinity);
  for (const node of handles) {
    const d = far(node);
    if (d <= at) { best = node; at = d; }
  }
  return best;
}
