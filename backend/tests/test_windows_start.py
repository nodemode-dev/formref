import pytest

from app.agent import agent_lookup

NPM_SHIM = (
    '@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n\r\n'
    'IF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n'
    '  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & '
    '"%_prog%"  "%dp0%\\node_modules\\@openai\\codex\\bin\\codex.js" %*\r\n'
)
ENV = {"COMSPEC": "C:\\Windows\\system32\\cmd.exe", "PATH": ""}
PROMPT = 'Rules\n\nmake a "hero" & tidy notes'


@pytest.fixture
def shim(tmp_path):
    script = tmp_path / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
    script.parent.mkdir(parents=True)
    script.write_text("")
    path = tmp_path / "codex.cmd"
    path.write_text(NPM_SHIM)
    return path, script


def test_an_npm_shim_runs_its_script_with_the_node_beside_it(shim):
    path, script = shim
    node = path.parent / "node.exe"
    node.write_text("")
    argv = agent_lookup.start_argv([str(path), "exec", "--json", PROMPT], ENV, "win32")
    assert argv == [str(node), str(script), "exec", "--json", PROMPT]


def test_an_npm_shim_runs_its_script_with_the_node_on_the_path(shim, tmp_path):
    path, script = shim
    bin_dir = tmp_path / "nodejs"
    bin_dir.mkdir()
    node = bin_dir / "node"
    node.write_text("")
    node.chmod(0o755)
    argv = agent_lookup.start_argv([str(path), "exec", PROMPT], {**ENV, "PATH": str(bin_dir)}, "win32")
    assert argv == [str(node), str(script), "exec", PROMPT]


@pytest.fixture
def plain_cmd(tmp_path):
    path = tmp_path / "tool.cmd"
    path.write_text("@echo off\r\nsomething.exe %*\r\n")
    return str(path)


REFUSED_WORDS = [PROMPT, "two\nlines", "tab\there", "nul\x00", "bell\x07", "del\x7f", "100%", 'say "hi"', "wow!",
                 "a&b", "a|b", "a<b", "a>b", "a^b", "(a)", "a)", "a & b", "x (y)", "p | q", "C:\\Program Files (x86)\\x"]


@pytest.mark.parametrize("word", REFUSED_WORDS)
def test_a_plain_cmd_refuses_every_word_with_a_character_the_interpreter_reads(plain_cmd, word):
    with pytest.raises(agent_lookup.CommandLineRefused, match="standard input or a file"):
        agent_lookup.start_argv([plain_cmd, "-p", word], ENV, "win32")


@pytest.mark.parametrize("word", ["--version", "status", "two words", "--model=gpt,fast;x", "C:\\Program Files\\x", ""])
def test_a_plain_cmd_takes_plain_words(plain_cmd, word):
    assert agent_lookup.start_argv([plain_cmd, word], ENV, "win32") == [ENV["COMSPEC"], "/c", plain_cmd, word]


def test_a_plain_cmd_whose_own_path_holds_a_command_character_is_refused(tmp_path):
    folder = tmp_path / "tools (x86)"
    folder.mkdir()
    path = folder / "tool.cmd"
    path.write_text("@echo off\r\nsomething.exe %*\r\n")
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(path), "--version"], ENV, "win32")


def test_an_exe_shim_runs_the_exe_it_wraps_with_an_argv_list(tmp_path):
    exe = tmp_path / "node_modules" / "tool" / "bin" / "tool.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    path = tmp_path / "tool.cmd"
    path.write_text('@ECHO off\r\nGOTO start\r\n:start\r\n"%dp0%\\node_modules\\tool\\bin\\tool.exe"   %*\r\n')
    argv = agent_lookup.start_argv([str(path), "-p", PROMPT], ENV, "win32")
    assert argv == [str(exe), "-p", PROMPT]
    assert ENV["COMSPEC"] not in argv


def test_an_npm_shim_never_goes_through_the_interpreter(shim):
    path, script = shim
    (path.parent / "node.exe").write_text("")
    argv = agent_lookup.start_argv([str(path), "exec", "100% & (done) ^ | <x> !"], ENV, "win32")
    assert ENV["COMSPEC"] not in argv and argv[1] == str(script)


def test_a_shim_whose_script_is_missing_falls_back_to_the_checked_interpreter(shim):
    path, script = shim
    script.unlink()
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(path), "exec", PROMPT], ENV, "win32")


def test_an_exe_is_started_directly(tmp_path):
    exe = str(tmp_path / "codex.exe")
    assert agent_lookup.start_argv([exe, "exec", PROMPT], ENV, "win32") == [exe, "exec", PROMPT]


@pytest.fixture
def spaced_cmd(tmp_path):
    folder = tmp_path / "Program Files"
    folder.mkdir()
    path = folder / "tool.cmd"
    path.write_text("@echo off\r\nsomething.exe %*\r\n")
    return str(path)


@pytest.mark.parametrize("word", ["a & b", "x (y)", "p | q", "plain^"])
def test_a_cmd_in_a_folder_with_a_space_refuses_command_characters_in_any_word(spaced_cmd, word):
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([spaced_cmd, word], ENV, "win32")


def test_a_cmd_in_a_folder_with_a_space_takes_plain_words(spaced_cmd):
    assert agent_lookup.start_argv([spaced_cmd, "--version", "status"], ENV, "win32") == [ENV["COMSPEC"], "/c", spaced_cmd, "--version", "status"]


@pytest.mark.parametrize("word", ["two words", ""])
def test_a_cmd_in_a_folder_with_a_space_refuses_a_word_that_needs_quotes_unless_it_has_a_short_name(spaced_cmd, word):
    short = agent_lookup.short_name(spaced_cmd)
    if short == spaced_cmd:
        with pytest.raises(agent_lookup.CommandLineRefused, match="drop its quotes"):
            agent_lookup.start_argv([spaced_cmd, "--version", word], ENV, "win32")
    else:
        assert agent_lookup.start_argv([spaced_cmd, "--version", word], ENV, "win32") == [ENV["COMSPEC"], "/c", short, "--version", word]


def test_a_cmd_in_a_folder_with_a_space_and_an_at_sign_is_refused_unless_it_has_a_short_name(tmp_path):
    folder = tmp_path / "me@work tools"
    folder.mkdir()
    path = folder / "tool.cmd"
    path.write_text("@echo off\r\nsomething.exe %*\r\n")
    short = agent_lookup.short_name(str(path))
    if short == str(path):
        with pytest.raises(agent_lookup.CommandLineRefused):
            agent_lookup.start_argv([str(path), "--version"], ENV, "win32")
    else:
        assert agent_lookup.start_argv([str(path), "--version"], ENV, "win32") == [ENV["COMSPEC"], "/c", short, "--version"]


def test_the_refusal_is_an_os_error_the_callers_already_catch():
    assert issubclass(agent_lookup.CommandLineRefused, OSError)


@pytest.mark.parametrize("name", ["tool.cmd::$DATA", "tool.CMD::$data", "tool.Bat::$DATA"])
def test_a_batch_name_with_a_stream_name_goes_through_the_check(tmp_path, name):
    assert agent_lookup.batch_file(tmp_path / name)
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(tmp_path / name), "-p", PROMPT], ENV, "win32")


PNPM_SHIM = ('@SETLOCAL\r\n@IF NOT DEFINED NODE_PATH (\r\n  @SET "NODE_PATH=C:\\pnpm\\global\\5\\node_modules"\r\n) ELSE (\r\n'
             '  @SET "NODE_PATH=%NODE_PATH%;C:\\pnpm\\global\\5\\node_modules"\r\n)\r\n@IF EXIST "%~dp0\\node.exe" (\r\n'
             '  "%~dp0\\node.exe"  "%~dp0\\global\\5\\node_modules\\@anthropic-ai\\claude-code\\cli.js" %*\r\n) ELSE (\r\n'
             '  @SET PATHEXT=%PATHEXT:;.JS;=;%\r\n  node  "%~dp0\\global\\5\\node_modules\\@anthropic-ai\\claude-code\\cli.js" %*\r\n)\r\n')


def test_a_pnpm_shim_runs_its_script_with_node_and_does_not_carry_node_path(tmp_path):
    script = tmp_path / "global" / "5" / "node_modules" / "@anthropic-ai" / "claude-code" / "cli.js"
    script.parent.mkdir(parents=True)
    script.write_text("")
    path = tmp_path / "claude.CMD"
    path.write_text(PNPM_SHIM)
    node = tmp_path / "node.exe"
    node.write_text("")
    argv = agent_lookup.start_argv([str(path), "-p", PROMPT], ENV, "win32")
    assert argv == [str(node), str(script), "-p", PROMPT]
    assert not any("NODE_PATH" in word for word in argv)


def test_a_bun_shim_runs_its_script_with_the_bun_beside_it(tmp_path):
    script = tmp_path / "install" / "global" / "node_modules" / "tool" / "cli.js"
    script.parent.mkdir(parents=True)
    script.write_text("")
    path = tmp_path / "tool.cmd"
    path.write_text('@"%~dp0\\bun.exe" "%~dp0\\install\\global\\node_modules\\tool\\cli.js" %*\r\n')
    bun = tmp_path / "bun.exe"
    bun.write_text("")
    assert agent_lookup.start_argv([str(path), PROMPT], ENV, "win32") == [str(bun), str(script), PROMPT]


def test_a_shim_whose_lines_use_different_runners_is_not_followed(tmp_path):
    (tmp_path / "cli.js").write_text("")
    (tmp_path / "node.exe").write_text("")
    path = tmp_path / "tool.cmd"
    path.write_text('"%~dp0\\node.exe" "%~dp0\\cli.js" %*\r\nbun "%~dp0\\cli.js" %*\r\n')
    assert agent_lookup.shim_target(str(path), ENV) is None
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([str(path), PROMPT], ENV, "win32")


def test_the_service_reports_a_refused_command_line_as_a_plain_422(client, monkeypatch):
    from app.agent import claude_code

    def refuse(*_args, **_kwargs):
        raise agent_lookup.CommandLineRefused("A word for this program has one of the characters. " + agent_lookup.REFUSAL)

    monkeypatch.setattr(claude_code, "open_tab", refuse)
    response = client.post("/api/claudecode", json={})
    assert response.status_code == 422
    assert response.json()["code"] == "command_line_refused"
    assert "standard input or a file" in response.json()["detail"]


@pytest.mark.parametrize("suffix", [".cmd.", ".CMD ", ".Bat", ".bat. ."])
def test_a_batch_name_with_any_case_or_trailing_dots_goes_through_the_check(tmp_path, suffix):
    program = str(tmp_path / ("tool" + suffix))
    with pytest.raises(agent_lookup.CommandLineRefused):
        agent_lookup.start_argv([program, "-p", PROMPT], ENV, "win32")
