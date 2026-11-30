import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def notices():
    sys.path.insert(0, str(ROOT / "setup"))
    try:
        spec = importlib.util.spec_from_file_location("formref_notices", ROOT / "setup" / "notices.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.path.remove(str(ROOT / "setup"))


def test_the_service_serves_the_full_third_party_notices(client):
    response = client.get("/api/notices")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/plain")
    for line in ("runtime: python ", "python: fastapi 0.143.0", "python: pyinstaller 6.22.3", "python: pywinpty 3.0.5",
                 "npm: @xterm/xterm 6.0.0", "crate: tauri ", "crate: serde_json ", "model: object-cutout pinned"):
        assert line in response.text
    assert "Permission is hereby granted" in response.text and "THE SOFTWARE IS PROVIDED" in response.text


def test_missing_notices_are_reported_not_invented(client, tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "notices_path", lambda: tmp_path / "none.txt")
    assert client.get("/api/notices").status_code == 404


def test_the_check_passes_on_the_committed_file(notices):
    assert notices.check() == []


def test_the_check_names_what_ships_without_a_notice(notices, tmp_path, monkeypatch):
    text = (ROOT / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
    sections = [s for s in notices.parse(text) if (s.kind, s.name) not in {("npm", "splaytree"), ("crate", "serde_json"), ("model", "click-select")}]
    trimmed = tmp_path / "THIRD-PARTY-NOTICES.txt"
    trimmed.write_text(notices.render(sections), encoding="utf-8")
    monkeypatch.setattr(notices, "OUT", str(trimmed))
    problems = notices.check()
    assert any(p.startswith("npm splaytree ") and p.endswith("ships but has no notice") for p in problems)
    assert any(p.startswith("crate serde_json ") for p in problems)
    assert "model click-select pinned ships but has no notice" in problems


def test_the_file_reads_back_to_the_same_text(notices):
    text = (ROOT / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
    assert notices.render(notices.parse(text)) == text


def test_the_desktop_bundle_and_the_frozen_engine_carry_the_notices():
    conf = (ROOT / "src-tauri" / "tauri.conf.json").read_text(encoding="utf-8")
    assert '"../THIRD-PARTY-NOTICES.txt": "THIRD-PARTY-NOTICES.txt"' in conf
    assert '--add-data "$root/THIRD-PARTY-NOTICES.txt:."' in (ROOT / "backend" / "freeze_engine").read_text(encoding="utf-8")
    assert '--add-data "%ROOT%\\THIRD-PARTY-NOTICES.txt;."' in (ROOT / "backend" / "freeze_engine.bat").read_text(encoding="utf-8")


def test_packages_without_a_licence_file_carry_the_kept_text_and_its_source(notices):
    text = (ROOT / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
    sections = {(s.kind, s.name, s.version): s for s in notices.parse(text)}
    kept = notices.notices_texts.available()
    assert kept, "setup/licence_texts holds no texts"
    for kind, entry in kept:
        section = next(s for (k, n, v), s in sections.items() if k == kind and f"{n}-{v}" == entry)
        assert section.files, f"{kind} {entry} has no licence text"
        assert " below " in section.note and (" at " in section.note or "reconstructed from the SPDX" in section.note)
    assert not any("its SPDX licence and repository are given above" in s.note for s in sections.values())
    assert not any(s.note.endswith("its licence is given above.") for s in sections.values())


def test_the_kept_text_names_the_upstream_ref_or_the_spdx_text(notices):
    files, note = notices.notices_texts.vendored("crate", "ndk-sys", "0.6.0+11769913")
    assert [name for name, _ in files] == ["LICENSE-APACHE", "LICENSE-MIT"]
    assert "https://github.com/rust-mobile/ndk (folder ndk-sys) at 49bbbba16c58ff63cb8a0ad0eca5a9fb7ecaec25" in note
    files, note = notices.notices_texts.vendored("crate", "selectors", "0.38.0")
    assert "Mozilla Public License" in files[0][1]
    assert "reconstructed from the SPDX MPL-2.0 text (spdx/license-list-data v3.29.0)" in note
    assert notices.notices_texts.vendored("crate", "serde_json", "0.0.0") is None


def test_the_check_names_a_kept_text_nothing_uses(notices, tmp_path, monkeypatch):
    (tmp_path / "crate" / "gone-1.0.0").mkdir(parents=True)
    monkeypatch.setattr(notices.notices_texts, "ROOT", str(tmp_path))
    assert notices.check() == ["setup/licence_texts/crate/gone-1.0.0 is kept but nothing listed uses it"]
