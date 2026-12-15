import { icon } from '../icons';
import { keyHeaders } from '../../lib/window-key';

interface Runner { id: string; label: string; available: boolean; path: string; note: string; models?: string[] }
interface AgentSettings { runner: string; ollama_url: string; ollama_model: string; outside_agents: boolean; model: string; confirm_changes: boolean; claude_folder: string; claude_bin: string; claude_first_message: string; codex_bin: string; cursor_bin: string; antigravity_bin: string; grok_bin: string; opencode_bin: string; ollama_bin: string; seal_broken?: boolean }
type AgentEvent =
  | { type: 'confirm'; id: string; summary: string; seconds: number }
  | { type: 'confirm_closed'; id: string; allowed: boolean; reason: string }
  | { type: 'start'; turn_id: string; runner: string }
  | { type: 'text'; text: string }
  | { type: 'tool'; name: string; args: unknown; id: string; ok?: boolean; summary?: string }
  | { type: 'tool_result'; id: string; ok: boolean; summary: string }
  | { type: 'error'; message: string }
  | { type: 'done'; turn_id: string; changed: boolean; stopped: boolean };

export interface AgentHooks {
  boardId(): string | null;
  selection(): string[];
  afterTurn(): void;
  notify(message: string): void;
}

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

export class AgentPanel {
  private readonly runnerSelect = $<HTMLSelectElement>('agent-runner');
  private readonly provider = new ProviderSettings(() => void this.refreshRunners());
  private readonly runnerNote = $('agent-runner-note');
  private readonly log = $('agent-log');
  private readonly input = $<HTMLTextAreaElement>('agent-input');
  private readonly send = $<HTMLButtonElement>('agent-send');
  private readonly stop = $<HTMLButtonElement>('agent-stop');
  private readonly undo = $<HTMLButtonElement>('agent-undo');
  private readonly outside = $<HTMLInputElement>('agent-outside');
  private readonly confirmChanges = $<HTMLInputElement>('agent-confirm');
  private readonly claudeFields = { claude_folder: $<HTMLInputElement>('agent-claude-folder'), claude_bin: $<HTMLInputElement>('agent-claude-bin'), claude_first_message: $<HTMLInputElement>('agent-claude-first'), codex_bin: $<HTMLInputElement>('agent-codex-bin'), cursor_bin: $<HTMLInputElement>('agent-cursor-bin'), antigravity_bin: $<HTMLInputElement>('agent-antigravity-bin'), grok_bin: $<HTMLInputElement>('agent-grok-bin'), opencode_bin: $<HTMLInputElement>('agent-opencode-bin'), ollama_bin: $<HTMLInputElement>('agent-ollama-bin') };
  private readonly claudeStatus = $('agent-claude-status');
  private readonly asks = new Map<string, HTMLElement>();
  private readonly status = $('agent-status');
  private runners: Runner[] = [];
  private settings: AgentSettings | null = null;
  private turnId: string | null = null;
  private lastTurn: string | null = null;
  private busy = false;
  private loaded = false;
  private readonly cards = new Map<string, HTMLElement>();

  constructor(private readonly hooks: AgentHooks) {
    this.send.addEventListener('click', () => void this.submit());
    this.input.addEventListener('keydown', event => {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        void this.submit();
      }
    });
    this.stop.addEventListener('click', () => void this.halt());
    this.undo.addEventListener('click', () => void this.undoTurn());
    this.runnerSelect.addEventListener('change', () => {
      this.showRunner();
      void this.save({ runner: this.runnerSelect.value });
    });
    this.outside.addEventListener('change', () => void this.save({ outside_agents: this.outside.checked }));
    this.confirmChanges.addEventListener('change', () => void this.save({ confirm_changes: this.confirmChanges.checked }));
    for (const [key, field] of Object.entries(this.claudeFields)) field.addEventListener('change', () => void this.save({ [key]: field.value.trim() }).then(() => this.claudeState()));
  }

  private async claudeState() {
    try {
      const response = await fetch('/api/claudecode', { headers: keyHeaders() });
      if (!response.ok) return;
      const data = await response.json() as { installed: boolean; path: string | null; version: string | null; folder: string; binNote: string };
      this.claudeStatus.textContent = data.installed
        ? `Claude Code ${data.version ?? ''} at ${data.path}; starts in ${data.folder}.${data.binNote ? ' ' + data.binNote : ''}`
        : 'Claude Code is not installed. Install it from https://claude.com/claude-code and run claude once to sign in.';
    } catch { }
  }

  async load() {
    if (this.loaded) return;
    this.loaded = true;
    try {
      const response = await fetch('/api/agent/runners');
      const data = await response.json() as { runners: Runner[]; settings: AgentSettings };
      this.runners = data.runners;
      this.settings = data.settings;
      this.fillRunners();
      this.runnerSelect.value = data.settings.runner === 'ollama' ? 'provider' : data.settings.runner;
      void this.provider.load();
      this.outside.checked = data.settings.outside_agents;
      this.confirmChanges.checked = data.settings.confirm_changes;
      if (data.settings.seal_broken) this.setStatus('The saved agent permission was changed outside FormRef, so it is back to Ask.');
      for (const [key, field] of Object.entries(this.claudeFields)) field.value = data.settings[key as keyof typeof this.claudeFields] ?? '';
      void this.claudeState();
      this.showRunner();
    } catch {
      this.loaded = false;
      this.setStatus('The local service did not answer. Start FormRef and reopen this panel.');
    }
  }

  focus(prefill = '') {
    void this.load();
    if (prefill && !this.input.value) this.input.value = prefill;
    this.input.focus({ preventScroll: true });
  }

  private fillRunners() {
    const have = new Map([...this.runnerSelect.options].map(option => [option.value, option]));
    for (const runner of this.runners) {
      const option = have.get(runner.id) ?? this.runnerSelect.appendChild(document.createElement('option'));
      option.value = runner.id;
      const text = runner.available || runner.id === 'provider' ? runner.label : `${runner.label} (not found)`;
      if (option.textContent !== text) option.textContent = text;
    }
  }

  private async refreshRunners() {
    try {
      const response = await fetch('/api/agent/runners');
      if (!response.ok) return;
      this.runners = (await response.json() as { runners: Runner[] }).runners;
      this.fillRunners();
      this.showRunner();
    } catch { }
  }

  private showRunner() {
    const runner = this.runners.find(r => r.id === this.runnerSelect.value);
    this.provider.show(runner?.id === 'provider');
    const note = !runner ? '' : runner.available ? (runner.id === 'provider' ? `Uses ${runner.path} with FormRef's tools attached.` : `Runs ${runner.path} on this computer with FormRef's tools attached.`) : runner.note;
    if (this.runnerNote.textContent !== note) this.runnerNote.textContent = note;
    this.updateButtons();
  }

  private async save(patch: Partial<AgentSettings>) {
    const response = await fetch('/api/agent/settings', { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify(patch) });
    if (!response.ok) this.hooks.notify('Agent settings were not saved.');
    else this.settings = await response.json() as AgentSettings;
  }

  private setStatus(text: string) {
    if (this.status.textContent !== text) this.status.textContent = text;
  }

  private updateButtons() {
    const runner = this.runners.find(r => r.id === this.runnerSelect.value);
    this.send.disabled = this.busy || !runner?.available || !this.hooks.boardId();
    this.stop.disabled = !this.busy;
    this.undo.disabled = this.busy || !this.lastTurn;
    this.runnerSelect.disabled = this.busy;
  }

  private entry(kind: string, text: string): HTMLElement {
    const node = document.createElement('div');
    node.className = `agent-entry ${kind}`;
    node.textContent = text;
    this.log.append(node);
    this.log.scrollTop = this.log.scrollHeight;
    return node;
  }

  private toolCard(event: Extract<AgentEvent, { type: 'tool' }>) {
    const card = document.createElement('div');
    card.className = 'agent-entry agent-call pending';
    const head = document.createElement('div');
    head.className = 'agent-tool-head';
    const name = document.createElement('strong');
    name.textContent = event.name.replace(/^mcp__formref__/, '');
    const state = document.createElement('span');
    state.className = 'agent-tool-state';
    state.textContent = 'running';
    head.append(icon('commands'), name, state);
    const args = document.createElement('code');
    args.textContent = JSON.stringify(event.args);
    const result = document.createElement('p');
    result.className = 'agent-tool-result';
    card.append(head, args, result);
    this.log.append(card);
    this.log.scrollTop = this.log.scrollHeight;
    if (event.id) this.cards.set(event.id, card);
    if (event.ok !== undefined) this.finishCard(card, event.ok, event.summary || '');
  }

  private finishCard(card: HTMLElement, ok: boolean, summary: string) {
    card.classList.remove('pending');
    card.classList.toggle('failed', !ok);
    const state = card.querySelector('.agent-tool-state')!;
    state.textContent = ok ? 'done' : 'failed';
    const result = card.querySelector('.agent-tool-result')!;
    result.textContent = summary.length > 280 ? summary.slice(0, 280) + ' ...' : summary;
  }

  private askCard(event: Extract<AgentEvent, { type: 'confirm' }>) {
    const card = document.createElement('div');
    card.className = 'agent-entry agent-ask';
    card.setAttribute('role', 'alertdialog');
    const head = document.createElement('div');
    head.className = 'agent-tool-head';
    const title = document.createElement('strong');
    title.textContent = 'Confirm';
    const state = document.createElement('span');
    state.className = 'agent-tool-state';
    state.textContent = 'waiting';
    head.append(icon('agent'), title, state);
    const text = document.createElement('p');
    text.className = 'agent-ask-text';
    text.textContent = event.summary;
    const actions = document.createElement('div');
    actions.className = 'agent-ask-actions';
    const make = (label: string, hint: string, allow: boolean, wholeTurn: boolean, primary = false) => {
      const button = document.createElement('button');
      button.className = primary ? 'button compact primary' : 'button compact';
      button.textContent = label;
      button.title = hint;
      button.addEventListener('click', () => void this.reply(event.id, allow, wholeTurn));
      return button;
    };
    actions.append(
      make('Decline', 'Refuse this change; the agent is told not to retry it', false, false),
      make('Allow all', 'Allow this and any further removals or bulk moves until the turn ends', true, true),
      make('Allow', 'Allow this change only', true, false, true),
    );
    text.textContent = `The agent wants to: ${event.summary}`;
    card.append(head, text, actions);
    this.log.append(card);
    this.log.scrollTop = this.log.scrollHeight;
    this.asks.set(event.id, card);
    if (!this.log.offsetParent) this.hooks.notify('An agent is waiting for your answer in the Agent panel.');
    actions.querySelector<HTMLButtonElement>('.primary')?.focus({ preventScroll: true });
  }

  private closeAsk(id: string, allowed: boolean, note = '') {
    const card = this.asks.get(id);
    if (!card) return;
    this.asks.delete(id);
    card.classList.add(allowed ? 'allowed' : 'declined');
    card.querySelectorAll('button').forEach(button => { button.disabled = true; });
    card.querySelector('.agent-tool-state')!.textContent = note || (allowed ? 'allowed' : 'declined');
  }

  private async reply(id: string, allow: boolean, wholeTurn: boolean) {
    const response = await fetch(`/api/agent/confirm/${id}`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ allow, whole_turn: wholeTurn }) });
    const data = response.ok ? await response.json() as { answered: boolean } : { answered: false };
    this.closeAsk(id, allow, data.answered ? (allow ? (wholeTurn ? 'allowed for this turn' : 'allowed') : 'declined') : 'expired');
  }

  private handle(event: AgentEvent) {
    if (event.type === 'confirm') this.askCard(event);
    else if (event.type === 'confirm_closed') this.closeAsk(event.id, event.allowed, event.reason);
    else if (event.type === 'start') {
      this.turnId = event.turn_id;
      this.setStatus(`Working with ${this.runners.find(r => r.id === event.runner)?.label || event.runner}…`);
    } else if (event.type === 'text') this.entry('reply', event.text);
    else if (event.type === 'tool') this.toolCard(event);
    else if (event.type === 'tool_result') {
      const card = this.cards.get(event.id);
      if (card) this.finishCard(card, event.ok, event.summary);
    } else if (event.type === 'error') this.entry('error', event.message);
    else if (event.type === 'done') {
      for (const id of [...this.asks.keys()]) this.closeAsk(id, false, 'turn ended');
      this.lastTurn = event.changed ? event.turn_id : this.lastTurn;
      this.setStatus(event.stopped ? 'Stopped.' : event.changed ? 'Done. Each change is on the undo stack; Undo This Turn reverts all of them.' : 'Done. The board did not change.');
      if (event.changed) this.hooks.afterTurn();
    }
  }

  private async submit() {
    const message = this.input.value.trim();
    const boardId = this.hooks.boardId();
    if (!message || !boardId || this.busy) return;
    const ids = this.hooks.selection();
    const text = ids.length ? `${message}\n\nSelected item ids: ${ids.join(', ')}` : message;
    this.input.value = '';
    this.entry('user', message);
    this.busy = true;
    this.updateButtons();
    try {
      const response = await fetch('/api/agent/turns', { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ board_id: boardId, message: text, runner: this.runnerSelect.value }) });
      if (!response.ok || !response.body) throw new Error(`The agent service answered ${response.status}.`);
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let cut: number;
        while ((cut = buffer.indexOf('\n\n')) >= 0) {
          const block = buffer.slice(0, cut);
          buffer = buffer.slice(cut + 2);
          const data = block.split('\n').find(line => line.startsWith('data: '));
          if (data) this.handle(JSON.parse(data.slice(6)) as AgentEvent);
        }
      }
    } catch (reason) {
      this.entry('error', reason instanceof Error ? reason.message : String(reason));
      this.setStatus('The turn did not finish.');
    } finally {
      this.busy = false;
      this.turnId = null;
      this.updateButtons();
    }
  }

  private async halt() {
    if (!this.turnId) return;
    await fetch(`/api/agent/turns/${this.turnId}/stop`, { method: 'POST', headers: keyHeaders() });
    this.setStatus('Stopping…');
  }

  private async undoTurn() {
    if (!this.lastTurn) return;
    const response = await fetch(`/api/agent/turns/${this.lastTurn}/undo`, { method: 'POST', headers: keyHeaders() });
    const data = response.ok ? await response.json() as { restored: boolean } : { restored: false };
    this.setStatus(data.restored ? 'The board is back to how it was before that turn.' : 'Undo could not reach the earlier board; use Undo to step back further.');
    this.lastTurn = null;
    this.updateButtons();
    this.hooks.afterTurn();
  }

  refresh() {
    this.updateButtons();
  }
}

interface ProviderRow { id: string; kind: 'preset' | 'custom'; name: string; base_url: string; model: string; key_ref: string }
interface ProviderData { active: string; list: ProviderRow[] }
interface ProviderKey { id: string; present: boolean; last4: string | null; error?: string }
interface ProviderAnswer { providers: ProviderData; keys: ProviderKey[]; where: string }

/** The Model provider runner's settings (CONTRACTS.md C2): every preset and providers of your own; keys go to the engine's key store and never come back. */
class ProviderSettings {
  private readonly box = $('agent-provider');
  private readonly pick = $<HTMLSelectElement>('agent-provider-pick');
  private readonly name = $<HTMLInputElement>('agent-provider-name');
  private readonly url = $<HTMLInputElement>('agent-provider-url');
  private readonly model = $<HTMLInputElement>('agent-provider-model');
  private readonly models = $<HTMLDataListElement>('agent-provider-models');
  private readonly key = $<HTMLInputElement>('agent-provider-key');
  private readonly forget = $<HTMLButtonElement>('agent-provider-forget');
  private readonly status = $('agent-provider-status');
  private readonly where = $('agent-provider-where');
  private data: ProviderData | null = null;
  private keys: ProviderKey[] = [];

  constructor(private readonly changed: () => void) {
    this.pick.addEventListener('change', () => { if (this.data) { this.data.active = this.pick.value; this.fill(); void this.store(); } });
    $('agent-provider-save').addEventListener('click', () => void this.saveAll());
    $('agent-provider-list').addEventListener('click', () => void this.listModels());
    $('agent-provider-add').addEventListener('click', () => this.add());
    this.forget.addEventListener('click', () => void this.clearKey());
  }

  show(on: boolean) { this.box.hidden = !on; }

  private say(text: string) { if (this.status.textContent !== text) this.status.textContent = text; }

  private current(): ProviderRow | undefined { return this.data?.list.find(p => p.id === this.data?.active); }

  async load() {
    const response = await fetch('/api/agent/providers', { headers: keyHeaders() });
    if (!response.ok) { this.say('The provider settings could not be read.'); return; }
    this.take(await response.json() as ProviderAnswer);
  }

  private take(answer: Partial<ProviderAnswer>) {
    if (answer.providers) this.data = answer.providers;
    if (answer.keys) this.keys = answer.keys;
    if (answer.where && this.where.textContent !== answer.where) this.where.textContent = answer.where;
    this.fill();
  }

  private fill() {
    if (!this.data) return;
    const have = new Map([...this.pick.options].map(option => [option.value, option]));
    for (const row of this.data.list) {
      const option = have.get(row.id) ?? this.pick.appendChild(document.createElement('option'));
      option.value = row.id;
      if (option.textContent !== row.name) option.textContent = row.name || row.id;
      have.delete(row.id);
    }
    for (const gone of have.values()) gone.remove();
    this.pick.value = this.data.active;
    const row = this.current();
    if (!row) return;
    this.name.value = row.name;
    this.name.disabled = row.kind === 'preset';
    this.url.value = row.base_url;
    this.model.value = row.model;
    const key = this.keys.find(k => k.id === row.id);
    this.key.value = '';
    this.key.placeholder = key?.present ? `Saved key ending ${key.last4 ?? '****'}; paste a new one to replace it` : 'Paste a key to save it';
    this.forget.disabled = !key?.present;
    this.say(key?.error ?? '');
  }

  private async store(): Promise<boolean> {
    const response = await fetch('/api/agent/providers', { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ providers: this.data }) });
    const body = await response.json().catch(() => ({})) as Partial<ProviderAnswer> & { detail?: string };
    if (!response.ok) { this.say(body.detail || 'The provider settings were not saved.'); return false; }
    this.take(body);
    this.changed();
    return true;
  }

  private async saveAll() {
    const row = this.current();
    if (!row || !this.data) return;
    row.name = row.kind === 'custom' ? this.name.value.trim() : row.name;
    row.base_url = this.url.value.trim();
    row.model = this.model.value.trim();
    const typed = this.key.value.trim();
    if (!await this.store()) return;
    if (typed) {
      const response = await fetch(`/api/agent/providers/${encodeURIComponent(row.id)}/key`, { method: 'POST', headers: { 'Content-Type': 'application/json', ...keyHeaders() }, body: JSON.stringify({ key: typed }) });
      const body = await response.json().catch(() => ({})) as Partial<ProviderAnswer> & { detail?: string };
      if (!response.ok) { this.say(body.detail || 'The key was not saved.'); return; }
      this.take(body);
    }
    this.say('Saved.');
  }

  private async clearKey() {
    const row = this.current();
    if (!row) return;
    const response = await fetch(`/api/agent/providers/${encodeURIComponent(row.id)}/key`, { method: 'DELETE', headers: keyHeaders() });
    const body = await response.json().catch(() => ({})) as Partial<ProviderAnswer> & { detail?: string };
    if (!response.ok) { this.say(body.detail || 'The key was not removed.'); return; }
    this.take(body);
    this.say('The key was removed.');
  }

  private async listModels() {
    const row = this.current();
    if (!row) return;
    this.say('Asking the provider for its models.');
    const response = await fetch(`/api/agent/providers/${encodeURIComponent(row.id)}/models`, { headers: keyHeaders() });
    const body = await response.json().catch(() => ({})) as { models?: { id: string }[]; detail?: string };
    if (!response.ok || !body.models) { this.say(body.detail || 'The provider did not list its models.'); return; }
    const want = body.models.map(m => m.id);
    const have = new Map([...this.models.options].map(option => [option.value, option]));
    for (const id of want) if (!have.has(id)) { const option = document.createElement('option'); option.value = id; this.models.append(option); }
    for (const [id, option] of have) if (!want.includes(id)) option.remove();
    this.say(`${want.length} models listed. Pick one in Model, then Save.`);
  }

  private add() {
    if (!this.data) return;
    let n = 1;
    while (this.data.list.some(p => p.id === `custom-${n}`)) n++;
    const id = `custom-${n}`;
    this.data.list.push({ id, kind: 'custom', name: `My provider ${n}`, base_url: '', model: '', key_ref: `provider:${id}` });
    this.data.active = id;
    this.fill();
    this.say('Give it a name, its address and a model, then Save.');
    this.name.focus();
  }
}
