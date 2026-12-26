import { download, onAndroid, saveFolderToDevice, type Outgoing } from '../lib/android';
import { t } from '../lib/i18n';
import { S, error, toast } from './editor';

/** Answers whether the file went out. On Android that is known only once the person has chosen a place, and only then is it said. */
export async function exportFile(href: string, name = ''): Promise<boolean> {
  try {
    const saved = await download(href, name);
    if (saved) toast(t('Saved {0}.', { 0: saved }));
    return saved !== '';
  } catch (reason) {
    error(reason);
    return false;
  }
}

export async function exportFiles(files: Outgoing[]): Promise<void> {
  if (!onAndroid() || files.length === 1) { for (const file of files) void exportFile(file.href, file.name); return; }
  const saved = await saveFolderToDevice(files, `${S.state?.board.title || 'FormRef'} images`);
  if (!saved) return;
  const missing = saved.of - saved.files;
  const said = saved.files ? [t('Saved {0}.', { 0: saved.name })] : [];
  if (missing) said.push(t('{0} of {1} images could not be downloaded.', { 0: missing, 1: saved.of }));
  toast(said.join(' '));
}
