import type { Point } from '../lib/types';
import { VIEW_MOVED } from '../ui/finger';
import { keepFieldInView } from '../ui/typing';
import { S, drawCamera, selection, setSelection, stage, stagePoint, zoom } from './editor';

const OFF_BOARD = '.floating-controls,.navigator,[contenteditable="true"]';
const down = new Map<number, Point>();
let pinch: { mid: Point; far: number } | null = null;
let before: string[] = [];

function measure(): { mid: Point; far: number } {
  const [a, b] = [...down.values()];
  return { mid: { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, far: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
}

function stop(event: PointerEvent): void {
  event.preventDefault();
  event.stopImmediatePropagation();
}

/** The second finger ends what the first one began, without a change to the board, and the two move and zoom the view. */
window.addEventListener('pointerdown', event => {
  if (event.pointerType !== 'touch') return;
  if (pinch) { stop(event); return; }
  if (!stage.contains(event.target as Node) || (event.target as Element).closest(OFF_BOARD)) return;
  if (event.isPrimary) down.clear();
  if (!down.size) before = [...selection];
  down.set(event.pointerId, stagePoint(event));
  if (down.size !== 2 || !S.state) return;
  stop(event);
  const [first] = down.keys();
  stage.dispatchEvent(new PointerEvent('pointercancel', { pointerId: first, pointerType: 'touch', bubbles: true }));
  if (S.tool === 'select' && before.join() !== [...selection].join()) setSelection(before);
  pinch = measure();
}, true);

window.addEventListener('pointermove', event => {
  if (!down.has(event.pointerId)) return;
  down.set(event.pointerId, stagePoint(event));
  if (!pinch) return;
  event.stopImmediatePropagation();
  if (down.size < 2) return;
  const now = measure();
  S.camera = { ...S.camera, x: S.camera.x + now.mid.x - pinch.mid.x, y: S.camera.y + now.mid.y - pinch.mid.y };
  zoom(now.far / pinch.far, now.mid);
  pinch = now;
  stage.dispatchEvent(new Event(VIEW_MOVED));
}, true);

for (const type of ['pointerup', 'pointercancel'] as const) {
  window.addEventListener(type, event => {
    if (!event.isTrusted || !down.delete(event.pointerId) || !pinch) return;
    event.stopImmediatePropagation();
    if (!down.size) pinch = null;
  }, true);
}

keepFieldInView(stage, dy => { S.camera = { ...S.camera, y: S.camera.y + (S.flipY ? -dy : dy) }; drawCamera(); });
