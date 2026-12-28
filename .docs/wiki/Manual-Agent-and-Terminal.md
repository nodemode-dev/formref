# Manual: the Agent Panel, the Terminal and Outside Agents

Asking an agent to arrange your board, the terminal dock, and agents started outside FormRef. Back to [[User-Manual]].

## The Agent panel

**Window > Open Agent** (or the Agent button in the title bar, or Ask Agent in the right-click menu) opens the Agent panel in the right panel. Type a request about the open board, and an agent edits it through FormRef's own tools while you watch.

1. Choose a runner: **Claude Code**, **Codex** or **Cursor** (each needs the program installed and signed in on this computer), or **Model provider**.
2. For Model provider, pick OpenCode, OpenCode Go, Anthropic, OpenAI, xAI, Google, OpenRouter, Ollama, LM Studio or one of your own (a name, an OpenAI-compatible address, a key and a model; List models fills the list), and paste the key.
3. Type the request and send it. The panel shows the agent's text and every tool it calls, with the result.
4. **Stop** ends the turn. **Undo This Turn** puts the board back as it was before the turn, as one undo step.

The runner list says which runners are ready and why one is not. Keys go to your system's password store (or an encrypted file only your account can read) and only to their own provider.

**Asking before big changes.** When an agent working in the Agent panel tries to remove items, delete the board, or move, pack, sort, align, distribute, snap or resize 10 or more items in one step, a Confirm card shows what it wants to do: **Allow** lets that one change through, **Allow all** lets the rest of the turn's big changes through, **Decline** refuses it. With no answer in five minutes it is declined. The box "Ask me before an agent in this panel removes items or moves 10 or more at once" under the panel turns this off. Agents in the terminal dock and agents started outside FormRef are not asked about: once they may edit, their changes go straight through.

## The terminal dock

**Window > Show Terminal** (Ctrl+J, Cmd+J on a Mac) opens the dock at the bottom or on the right.

| Tab | What it is |
| --- | --- |
| Terminal | A shell; Window > New Terminal opens another |
| Claude Code | Window > Claude Code (Ctrl+Shift+J), connected to the board's tools |
| Chat | Window > Chat with Claude (Ctrl+Alt+J) |
| Codex, OpenCode, Grok Build, Cursor, Antigravity | Each when installed, connected to the board's tools |
| Ollama | Runs the model chosen for the Ollama provider |

A program that is not installed has an Install button (and an Install command in Commands) that runs its maker's install command in a terminal tab, with the command shown, and opens the program when it is done.

## Outside agents

An agent started outside FormRef (Claude Code in a terminal with this repository's `.mcp.json`, for example) cannot change anything until you allow outside agents. Its first refused change opens a question in the FormRef window naming the program: **Always allow** all outside agents, or **Deny** (the window then stays quiet for a minute). The same choice is the **Allow outside agents** box in the Agent panel; it starts off. Only the FormRef window can change it.

FormRef's own command line counts as an outside agent: `./formref import <folder>` (a folder of pictures becomes a board) and `./formref open <board>` stop with `outside_agents_off` until you allow outside agents.

How each program connects is on [[Agents-and-MCP]].

## On Android

Only the Model provider runner works in the Agent panel. The dock has a Termux tab that starts Claude Code, Codex, OpenCode or Grok Build inside Termux, and Ollama is reached by its address ([[Manual-Android-and-Touch]]).

## Related

[[Agent]] · [[MCP]] · [[Agents-and-MCP]]
