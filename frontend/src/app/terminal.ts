import { Dock } from '../dock/dock';
import { dockIcon } from '../dock/icons';
import { formrefDock, outsideAgents, type FormrefKind } from '../dock-adapter';
import { showPanel } from '../ui/dock';
import { onAndroid } from '../lib/android';
import { OLLAMA, TERMUX, mountOllama, mountTermux } from '../ui/termux';
import { S, consent, drawCamera, error, selection, setSelection, toast } from './editor';
import { onTourAgain, setDockTourSeen, tourAgain } from './dock-tour';
import { commandForKey } from './keys';
import { registry, type CommandDef } from './registry';

let dock: Dock<FormrefKind> | null = null;
let bare = false;

function context(): string {
  const board = S.state?.board;
  if (!board) return 'formref window: no board open';
  const where = `formref window: board id ${board.id}`;
  const ids = [...selection];
  if (!ids.length) return where;
  return `${where}; selection: item ${ids.length === 1 ? 'id' : 'ids'} ${ids.slice(0, 200).join(', ')}${ids.length > 200 ? ` and ${ids.length - 200} more` : ''}`;
}

export function mountDock(): Dock<FormrefKind> {
  if (dock) return dock;
  const made = new Dock(formrefDock({
    context: () => (bare ? '' : context()), fail: toast,
    note: () => { const n = selection.size; return n ? `with ${n} selected ${n === 1 ? 'item' : 'items'}` : ''; },
    claude: (prompt, resume) => { void made.claude(prompt, resume); },
    select: ids => { if (ids.length) setSelection(ids); },
    exists: id => !!S.state?.board.items.some(item => item.id === id),
    openSettings: () => { showPanel('agent'); document.getElementById('agent-outside')?.focus(); },
    passes: event => ['terminal', 'claude-code'].includes(commandForKey(event)?.id ?? ''),
    android: onAndroid,
    firstRun: () => {
      if (S.home || onAndroid() || document.querySelector('dialog[open]')) return false;
      setDockTourSeen(true);
      return true;
    },
    ownTabs: () => onAndroid() ? [
      { id: TERMUX.id, label: TERMUX.label, icon: dockIcon('terminal', 16), mount: mountTermux },
      { id: OLLAMA.id, label: OLLAMA.label, icon: dockIcon('agent', 16), mount: (host: HTMLElement) => mountOllama(host, () => showPanel('agent')) },
    ] : [],
  }));
  let wasOpen = made.isOpen();
  made.onChange = () => {
    const open = made.isOpen();
    drawCamera();
    if (wasOpen && !open) document.querySelector<HTMLElement>('.stage')?.focus();
    wasOpen = open;
  };
  made.onResize = () => drawCamera();
  consent.ask = data => outsideAgents.refused(data);
  outsideAgents.onAllowed(() => {
    const box = document.getElementById('agent-outside');
    if (box instanceof HTMLInputElement) box.checked = true;
    toast('Outside agents may now edit boards. Turn this off in the Agent panel.');
  });
  made.mount(document.querySelector<HTMLElement>('.editor')!, document.querySelector('.editor > .statusbar'));
  dock = made;
  offerTourAgain(made);
  return made;
}

function offerTourAgain(made: Dock<FormrefKind>): void {
  const row = document.getElementById('dock-tour-row')!, note = document.getElementById('dock-tour-note')!;
  const preferences = document.getElementById('preferences-dialog') as HTMLDialogElement;
  if (onAndroid()) { row.hidden = true; return; }
  onTourAgain(() => {
    if (!made.isOpen() || S.home) return false;
    setDockTourSeen(true);
    preferences.close();
    void made.guide();
    return true;
  });
  document.getElementById('dock-tour-again')!.addEventListener('click', () => {
    if (!tourAgain()) note.textContent = 'The tour starts the next time you open the agent dock.';
  });
  preferences.addEventListener('close', () => { if (note.textContent !== '\u00a0') note.textContent = '\u00a0'; });
}

export function dockOpen(): boolean {
  return dock ? dock.isOpen() : document.documentElement.getAttribute('data-ft-dock') === 'open';
}

export async function toggleTerminal(): Promise<void> {
  mountDock().toggle();
}

export async function newTerminal(): Promise<void> {
  await mountDock().newTerminal();
}

export async function openClaudeCode(prompt?: string): Promise<void> {
  bare = !!prompt;
  try { await mountDock().claude(prompt); } finally { bare = false; }
}

export async function openChat(): Promise<void> {
  await mountDock().show('chat');
}

export async function installAgent(kind: 'claude' | 'codex' | 'cursor' | FormrefKind): Promise<void> {
  await mountDock().install(kind);
}

const INSTALLS = [['claude', 'Install Claude Code'], ['codex', 'Install Codex'], ['opencode', 'Install OpenCode'], ['grok', 'Install Grok Build'], ['cursor', 'Install Cursor'], ['antigravity', 'Install Antigravity'], ['ollama', 'Install Ollama']] as const;

export function registerTerminal(): void {
  registry.add(...INSTALLS.map(([kind, label]): CommandDef => ({
    group: 'Terminal', id: `install-${kind}`, label, icon: 'import', agent: 'window-only', mutates: false, run: () => installAgent(kind).catch(error),
    description: `Runs the maker's install command for ${label.slice(8)} on this computer in a new terminal tab in the dock, with the command shown; when it finishes FormRef looks for the program again and opens it.`,
  })));
  registry.add(
    { group: 'Terminal', id: 'chat', label: 'Chat with Claude', icon: 'comment', keys: ['mod+alt+j'], agent: 'window-only', mutates: false, run: () => openChat().catch(error), description: 'Opens the Chat tab in the terminal dock: Claude answers in formatted text, working on the board through FormRef\'s tools, with every tool call shown.' },
    { group: 'Terminal', id: 'terminal', label: 'Show Terminal', icon: 'terminal', keys: ['mod+j'], checked: dockOpen, agent: 'window-only', mutates: false, run: () => toggleTerminal().catch(error), description: 'Shows or hides the terminal dock under the canvas; its shells keep running while hidden.' },
    { group: 'Terminal', id: 'new-terminal', label: 'New Terminal', icon: 'plus', agent: 'window-only', mutates: false, run: () => newTerminal().catch(error), description: 'Opens another login shell tab in the terminal dock.' },
    { group: 'Terminal', id: 'claude-code', label: 'Claude Code', icon: 'agent', keys: ['mod+shift+j'], agent: 'window-only', mutates: false, run: params => openClaudeCode(typeof params?.prompt === 'string' ? params.prompt : undefined).catch(error), params: { prompt: { type: 'string', description: 'a first message for the session' } }, description: 'Starts the person\'s own Claude Code in a dock tab, connected to FormRef\'s tools.' },
  );
}
