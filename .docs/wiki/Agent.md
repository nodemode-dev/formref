# Agent

FormRef has an Agent panel in the right dock (the Agent button in the title bar, or Ask Agent in the right-click menu). Type a request about the open board and an agent edits it through FormRef's own MCP tools while you watch.

## Runners

| Runner | Needs | How FormRef runs it |
| --- | --- | --- |
| Claude Code | `claude` on PATH, signed in | `claude -p` with stream-json output, FormRef's MCP server passed inline and every other tool turned off |
| Codex | `codex` on PATH or in its usual install places (npm's global folder, `~/.local/bin`, Homebrew, the app bundle on a Mac), signed in, this folder trusted in Codex | `codex exec --json`, reading `.codex/config.toml` |
| Cursor | `agent` or `cursor-agent` on PATH or in its usual install places, signed in | `agent -p` with stream-json output and MCP approval, reading `.cursor/mcp.json` |
| Model provider | a provider chosen under Model provider (OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio or your own), a model and, for hosted ones, a key | In-process: FormRef lists its MCP tools, sends them to the model on the provider's own API (chat completions, OpenAI's Responses API for OpenCode's `gpt-` models, or Anthropic's Messages API) and calls the tools the model picks |

The runner list shows which are installed or set up and why one is not. Settings (runner, model, providers) are saved in the data folder's `agent.json`; keys go to the system keychain or, without one, an encrypted file whose key lives in the config folder, and only to their own provider's address. An Ollama runner from 0.48 and earlier becomes the Ollama provider with the same address and model. On Android only the Model provider runner runs; Claude Code, Codex and Cursor live in Termux there.

## A turn

Each turn takes a snapshot of the board, streams text and every tool call with its result into the panel, and ends with a done or error line. Stop ends the turn and kills the runner. Undo This Turn restores the snapshot as one undoable step, so a later Ctrl+Z brings the agent's changes back.

## Asking before big changes

When an agent working in the panel tries to remove items, delete the board, or move, pack, sort, align, distribute, snap or resize 10 or more items in one step, the change waits and a Confirm card appears in the panel saying exactly what it wants to do. Allow lets that one change through, Allow all lets this and any further big changes through until the turn ends, and Decline refuses it; the agent is told nothing changed and not to retry. With no answer in five minutes it is declined. Turn this off with "Ask me before an agent in this panel removes items or moves 10 or more at once" under the panel. Agents in the terminal dock and agents started outside FormRef are not asked about.

## Seeing the board

Models that read images can call `get_board_image` to see the whole board as a picture, with the world rectangle it covers so they can map what they see back to item positions.

## Outside agents

An MCP client started outside FormRef (for example Claude Code in a terminal using `.mcp.json`) cannot change anything until you allow outside agents. On Android it cannot read your boards before that either. Until then its changes are refused with 403 and the code `outside_agents_off`, and the refusal opens a question in the FormRef window that names the program and what it asked to do: choose Always allow all outside agents to let it work (the program then has to ask again), or Deny to keep it out; after Deny the window stays quiet for a minute. The same choice is the "Allow outside agents" box in the panel, and it starts off. FormRef's own command line counts as an outside agent too: `./formref import` and `./formref open` stop with the same refusal until you have allowed outside agents, so allow them first (or answer the prompt) and then run the command. Turns started from the panel carry their own token and are always allowed.

Only the FormRef window can change that choice and the other agent settings. A program on your computer that calls the engine directly to change them, or to change anything beyond what an outside agent is allowed to do, is refused with "Only the FormRef window can do this", because those requests need a key that only the window holds. The saved choice is also sealed with a key kept in the system keychain where there is one. If someone edits the saved agent file outside FormRef, FormRef puts the choice back to Ask (outside agents off, so the prompt appears again) and the panel says so once.

## Source

`backend/app/agent/runners.py` builds each command line and parses its stream; `backend/app/agent/service.py` owns settings, turns, snapshots and the consent counter; `frontend/src/ui/panels/agent.ts` is the panel.
