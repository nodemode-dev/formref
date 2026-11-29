import { t } from '../lib/i18n';

const base = (import.meta as unknown as { env: Record<string, string> }).env.VITE_API_BASE || '';

async function noticesText(): Promise<string> {
  const response = await fetch(`${base}/api/notices`);
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return response.text();
}

/** Settings > About: the full third-party licence texts, read from the engine the first time the section is opened. */
export function registerNotices(): void {
  const section = document.querySelector<HTMLDetailsElement>('#third-party-notices');
  const text = section?.querySelector<HTMLElement>('.prefs-notices-text');
  if (!section || !text) return;
  let asked = false;
  section.addEventListener('toggle', () => {
    if (!section.open || asked) return;
    asked = true;
    text.textContent = t('Loading the licence texts...');
    noticesText()
      .then(body => { text.textContent = body; })
      .catch(() => {
        asked = false;
        text.textContent = t('The licence texts could not be loaded. THIRD-PARTY-NOTICES.txt beside the app holds the same text.');
      });
  });
}
