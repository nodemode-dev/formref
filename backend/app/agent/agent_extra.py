"""The agent programs FormRef lists beyond the shared finder's own table (OpenCode and Ollama), added to it at run time so
agent_lookup.py stays the family's copy, unchanged and hash-checked. Grok shows as Grok Build, xAI's name for it.
Imported by agent/claude_code.py before any lookup."""

TITLES = {"claude": "Claude Code", "codex": "Codex", "opencode": "OpenCode", "grok": "Grok Build", "cursor": "Cursor", "antigravity": "Antigravity", "ollama": "Ollama"}


def register(lookup) -> None:
    if "opencode" not in lookup.PROGRAMS:
        lookup.register("opencode", "OpenCode", ("opencode",), setting="opencodeBin", install="curl -fsSL https://opencode.ai/install | bash",
                        install_windows="npm install -g opencode-ai", home=(".opencode/bin",), windows=("home:.opencode/bin",))
    if "ollama" not in lookup.PROGRAMS:
        lookup.register("ollama", "Ollama", ("ollama",), setting="ollamaBin", install="curl -fsSL https://ollama.com/install.sh | sh",
                        install_windows="irm https://ollama.com/install.ps1 | iex", windows=("local:Programs/Ollama",),
                        mac_files=("Ollama.app/Contents/Resources/ollama",))
    lookup.PROGRAMS["grok"]["title"] = TITLES["grok"]
