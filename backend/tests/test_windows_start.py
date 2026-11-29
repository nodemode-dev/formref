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


@pytest.mark.parametrize("word", [PROMPT, "two\nlines", "tab\there\x01", "100%", 'say "hi"', "wow!", "a&b", "a|b", "a>b", "a^b", "(a)"])
def test_a_plain_cmd_refuses_words_the_interpreter_would_read(plain_cmd, word):
    with pytest.raises(ValueError):
        agent_lookup.start_argv([plain_cmd, "-p", word], ENV, "win32")


@pytest.mark.parametrize("word", ["--version", "status", "a & b", "C:\\Program Files (x86)\\x", ""])
def test_a_plain_cmd_takes_plain_or_quoted_words(plain_cmd, word):
    assert agent_lookup.start_argv([plain_cmd, word], ENV, "win32") == [ENV["COMSPEC"], "/c", plain_cmd, word]


def test_a_shim_whose_script_is_missing_falls_back_to_the_checked_interpreter(shim):
    path, script = shim
    script.unlink()
    with pytest.raises(ValueError):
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


@pytest.mark.parametrize("word", ["a & b", "x (y)", "p | q"])
def test_a_cmd_in_a_folder_with_a_space_refuses_command_characters_in_any_word(spaced_cmd, word):
    with pytest.raises(ValueError):
        agent_lookup.start_argv([spaced_cmd, word], ENV, "win32")


def test_a_cmd_in_a_folder_with_a_space_takes_plain_words(spaced_cmd):
    assert agent_lookup.start_argv([spaced_cmd, "--version", "two words"], ENV, "win32") == [ENV["COMSPEC"], "/c", spaced_cmd, "--version", "two words"]


@pytest.mark.parametrize("suffix", [".cmd.", ".CMD ", ".Bat", ".bat. ."])
def test_a_batch_name_with_any_case_or_trailing_dots_goes_through_the_check(tmp_path, suffix):
    program = str(tmp_path / ("tool" + suffix))
    with pytest.raises(ValueError):
        agent_lookup.start_argv([program, "-p", PROMPT], ENV, "win32")
