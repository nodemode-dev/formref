import { nativeInvoke } from '../lib/host';
import { $, error, toast } from './editor';

interface EntryStatus { outcome: 'none' | 'added' | 'updated' | 'kept' | 'off' | 'failed'; appimage: boolean; enabled: boolean; path: string }

export function registerDesktopEntry(): void {
  const asked = nativeInvoke<EntryStatus>('desktop_entry_status');
  if (!asked) return;
  const row = $('desktop-entry-row');
  const box = $<HTMLInputElement>('desktop-entry');
  const show = (status: EntryStatus) => {
    row.hidden = !status.appimage;
    box.checked = status.enabled;
  };
  const set = (on: boolean) => nativeInvoke<EntryStatus>('desktop_entry_set', { on })?.then(show).catch(error);
  box.addEventListener('change', () => void set(box.checked));
  void asked.then(status => {
    show(status);
    if (status.outcome === 'added') toast('FormRef was added to your applications menu. You can remove it now or turn this off at any time in Preferences.', { label: 'Remove', run: () => void set(false) });
  }).catch(() => undefined);
}
