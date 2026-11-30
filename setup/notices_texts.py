"""Licence texts kept in the repo for packages whose published form carries no licence file.

Each package has a folder setup/licence_texts/<python|npm|crate>/<name>-<version>/ with the licence files
under their upstream names and a SOURCE.txt saying where they came from: the upstream file at the
published commit or tag, or the SPDX standard text when the project has no licence file at all.
"""

import os
from typing import Dict, List, Optional, Set, Tuple

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "licence_texts")
SOURCE = "SOURCE.txt"
CARRIER = {"python": "distribution", "npm": "package", "crate": "published crate"}


def folder(kind: str, name: str, version: str) -> str:
    return os.path.join(ROOT, kind, f"{name}-{version}")


def available() -> Set[Tuple[str, str]]:
    """Every (kind, name-version) folder kept here."""
    found: Set[Tuple[str, str]] = set()
    for kind in sorted(CARRIER):
        base = os.path.join(ROOT, kind)
        if os.path.isdir(base):
            found.update((kind, entry) for entry in os.listdir(base) if os.path.isdir(os.path.join(base, entry)))
    return found


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def _fields(text: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition(": ")
        if sep and not line.startswith(" ") and key not in fields:
            fields[key] = value.strip()
    return fields


def _note(kind: str, names: List[str], source: str) -> str:
    fields = _fields(source)
    carrier = CARRIER[kind]
    listed = " and ".join(names)
    verb, noun = ("are", "files") if len(names) > 1 else ("is", "file")
    if source.startswith("reconstructed"):
        holders = fields.get("Copyright holders named in the metadata", "none named")
        return (f"The {carrier} carries no licence file and none exists upstream; {listed} below {verb} reconstructed "
                f"from the SPDX {fields.get('Declared licence', 'standard')} text (spdx/license-list-data "
                f"{fields.get('Standard text', '').replace('spdx/license-list-data ', '')}), holders: {holders}.")
    where = fields.get("Package folder in the repository")
    place = f" (folder {where})" if where else ""
    later = " (added to the repository after this version)" if "later" in source.split("\n", 1)[0] else ""
    return (f"The {carrier} carries no licence file; {listed} below {verb} the upstream {noun} from "
            f"{fields.get('Repository', 'its repository')}{place} at {fields.get('Ref', 'an unrecorded ref')}{later}.")


def vendored(kind: str, name: str, version: str) -> Optional[Tuple[List[Tuple[str, str]], str]]:
    """The kept licence files and a one-line note naming their source, or None when none are kept."""
    path = folder(kind, name, version)
    if kind not in CARRIER or not os.path.isfile(os.path.join(path, SOURCE)):
        return None
    names = sorted(entry for entry in os.listdir(path) if entry != SOURCE and os.path.isfile(os.path.join(path, entry)))
    if not names:
        return None
    files = [(entry, _read(os.path.join(path, entry))) for entry in names]
    return files, _note(kind, names, _read(os.path.join(path, SOURCE)))
