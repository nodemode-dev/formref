import { UI_SCALE_EVENT, UI_SCALE_PRESETS, readScale, setScale, syncScale, zoomIn, zoomOut, zoomReset } from '../lib/ui-scale';
import { $, error } from './editor';
import { registry } from './registry';

function show(scale: number): void {
  const select = $<HTMLSelectElement>('ui-scale-select');
  const custom = $<HTMLInputElement>('ui-scale-custom');
  const preset = UI_SCALE_PRESETS.find(value => Math.abs(value - scale) < 0.001);
  const choice = preset === undefined ? 'custom' : String(preset);
  if (select.value !== choice) select.value = choice;
  const percent = String(Math.round(scale * 100));
  if (custom.value !== percent && document.activeElement !== custom) custom.value = percent;
}

export function registerInterfaceSize(): void {
  const select = $<HTMLSelectElement>('ui-scale-select');
  const custom = $<HTMLInputElement>('ui-scale-custom');
  show(readScale());
  void syncScale().then(show).catch(() => undefined);
  document.addEventListener(UI_SCALE_EVENT, event => show((event as CustomEvent<{ scale: number }>).detail.scale));
  select.addEventListener('change', () => {
    if (select.value === 'custom') { custom.focus(); return; }
    void setScale(Number(select.value)).catch(error);
  });
  custom.addEventListener('change', () => {
    const percent = Number(custom.value);
    if (!Number.isFinite(percent) || custom.value.trim() === '') { show(readScale()); return; }
    void setScale(percent / 100).then(scale => { custom.value = String(Math.round(scale * 100)); show(scale); }).catch(error);
  });
  registry.add(
    { group: 'View', id: 'interface-zoom-in', label: 'Interface Zoom In', icon: 'zoom-in', agent: 'window-only', mutates: false, run: () => zoomIn().catch(error), description: 'Makes the whole interface 10 percent larger, up to 200 percent; the board\'s own zoom does not change.' },
    { group: 'View', id: 'interface-zoom-out', label: 'Interface Zoom Out', icon: 'zoom-out', agent: 'window-only', mutates: false, run: () => zoomOut().catch(error), description: 'Makes the whole interface 10 percent smaller, down to 50 percent; the board\'s own zoom does not change.' },
    { group: 'View', id: 'interface-actual-size', label: 'Interface Actual Size', icon: 'search', agent: 'window-only', mutates: false, run: () => zoomReset().catch(error), description: 'Sets the interface back to 100 percent.' },
  );
}
