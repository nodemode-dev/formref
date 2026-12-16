import { ask, bridge } from '../lib/android';
import { keyHeaders } from '../lib/window-key';

export const TERMUX = { id: 'termux', label: 'Termux' } as const;
export const OLLAMA = { id: 'ollama-server', label: 'Ollama' } as const;

const TX = {
  lead: 'Claude Code, Codex, OpenCode and Grok Build run on this device inside Termux. Each one Termux has gets a Start button here and opens in a Termux session. The Agent panel works without Termux, with a model provider.',
  checking: 'Asking Termux which agents it has.',
  none: 'Termux answered, and none of Claude Code, Codex, OpenCode or Grok Build is installed in it. Install one inside Termux (for example pkg install nodejs, then npm install -g @anthropic-ai/claude-code), then Check again.',
  noTermux: 'Termux is not installed. Install it from F-Droid or GitHub, then come back.',
  noBridge: 'This window is not inside FormRef for Android.',
};

interface Agent { id: string; program: string; label: string }
interface State { installed: boolean; permitted: boolean; answered: boolean; agents: Agent[]; steps: string[]; note: string }

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

function say(node: HTMLElement, text: string): void {
  if (node.textContent !== text) node.textContent = text;
}

/** Keeps a list's rows and changes only what differs, so the tab never redraws as a whole. */
function syncList<T>(parent: HTMLElement, items: T[], key: (item: T) => string, make: (item: T) => HTMLElement): void {
  const have = new Map([...parent.children].map(n => [(n as HTMLElement).dataset.key ?? '', n as HTMLElement]));
  let at = parent.firstElementChild;
  const keep = new Set<string>();
  for (const item of items) {
    const k = key(item);
    keep.add(k);
    let node = have.get(k);
    if (!node) { node = make(item); node.dataset.key = k; }
    if (node === at) at = at.nextElementSibling;
    else parent.insertBefore(node, at);
  }
  for (const [k, node] of have) if (!keep.has(k)) node.remove();
}

/** The dock's Termux tab on Android: the agents Termux reports, each with Start, or Termux's two setup steps. */
export function mountTermux(host: HTMLElement): void {
  const box = el('div', 'android-tab');
  const said = el('p', 'muted', ' ');
  said.setAttribute('role', 'status');
  const steps = el('ol', 'android-steps');
  steps.hidden = true;
  const acts = el('div', 'android-acts');
  const allow = el('button', 'button compact', 'Allow running commands in Termux');
  allow.type = 'button';
  allow.hidden = true;
  const again = el('button', 'button compact', 'Check again');
  again.type = 'button';
  acts.append(allow, again);
  const list = el('div', 'android-acts');
  box.append(el('p', 'muted', TX.lead), said, steps, acts, list);
  host.append(box);
  const b = bridge();

  const paint = (st: State | null): void => {
    if (!st) { say(said, b ? TX.checking : TX.noBridge); return; }
    say(said, !st.installed ? TX.noTermux : st.note ? st.note : st.answered && !st.agents.length ? TX.none : ' ');
    steps.hidden = !st.installed || !st.steps.length;
    syncList(steps, st.steps, s => s, s => el('li', '', s));
    allow.hidden = !st.installed || st.permitted;
    syncList(list, st.agents, a => a.id, a => {
      const go = el('button', 'button compact primary', `Start ${a.label}`);
      go.type = 'button';
      go.addEventListener('click', () => {
        if (b) void ask(token => b.termuxStart(token, a.id), 20000).then(ok => say(said, ok ? `${a.label} opened in Termux.` : `Termux did not start ${a.label}.`));
      });
      return go;
    });
  };

  const probe = (): void => {
    paint(null);
    if (!b) return;
    void ask(token => b.termuxProbe(token), 20000).then(text => {
      try { paint(JSON.parse(text) as State); } catch { paint({ installed: true, permitted: true, answered: false, agents: [], steps: [], note: 'Termux did not answer the check.' }); }
    });
  };
  allow.addEventListener('click', () => { if (b) void ask(token => b.termuxAllow(token)).then(probe); });
  again.addEventListener('click', probe);
  probe();
}

/** The dock's Ollama tab on Android: Ollama is reached by its address, on another computer or in Termux on this device. */
export function mountOllama(host: HTMLElement, openPanel: () => void): void {
  const box = el('div', 'android-tab');
  const said = el('p', 'muted', ' ');
  said.setAttribute('role', 'status');
  const acts = el('div', 'android-acts');
  const check = el('button', 'button compact', 'Check the address');
  const use = el('button', 'button compact', 'Use Ollama in the Agent panel');
  const open = el('button', 'button compact', 'Open the Agent panel');
  for (const button of [check, use, open]) { button.type = 'button'; acts.append(button); }
  box.append(el('p', 'muted', 'Ollama is reached by its address: a server on another computer on your network, or in Termux on this device. Set the address and the model under Model provider in the Agent panel, with Ollama chosen.'), said, acts);
  host.append(box);
  const look = async (): Promise<void> => {
    say(said, 'Asking the Ollama address for its models.');
    const response = await fetch('/api/agent/providers/ollama/models', { headers: keyHeaders() }).catch(() => null);
    const body = response ? await response.json().catch(() => ({})) as { models?: unknown[]; detail?: string } : {};
    say(said, response?.ok && body.models ? `Ollama answers with ${body.models.length} models.` : body.detail || 'No Ollama server answers at the address set for it.');
  };
  check.addEventListener('click', () => void look());
  open.addEventListener('click', openPanel);
  use.addEventListener('click', () => {
    use.disabled = true;
    void (async () => {
      const read = await fetch('/api/agent/providers', { headers: keyHeaders() });
      const data = await read.json() as { providers: { active: string } };
      data.providers.active = 'ollama';
      await fetch('/api/agent/providers', { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ providers: data.providers }) });
      await fetch('/api/agent/settings', { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ runner: 'provider' }) });
      say(said, 'The Agent panel uses Ollama from its next turn.');
    })().catch(() => say(said, 'Not saved.')).finally(() => { use.disabled = false; });
  });
  void look();
}
