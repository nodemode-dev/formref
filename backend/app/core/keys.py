"""FormRef's keys through the family's shared store (core/form_secrets.py, CONTRACTS.md C5).

start() runs once when the engine starts, before any key is read: on the desktop from the engine's lifespan, on Android
from formref_android.start with the data key the Android Keystore unwrapped. Provider keys and the cloud sign-ins live
here; the settings seal (core/seal.py) is a separate thing and stays where it is.
"""

import os

from . import form_secrets, key_index
from .config import settings

APP_ID = "formref"
SecretsError = form_secrets.SecretsError
_started = {"done": False}


def on_android() -> bool:
    return os.environ.get("FORMREF_PLATFORM") == "android"


def start(android_key=None) -> None:
    form_secrets.configure(APP_ID, settings.data_dir, android_key=android_key)
    _started["done"] = True


def started() -> bool:
    return _started["done"]


def _ready() -> None:
    if _started["done"]:
        return
    if on_android():
        raise SecretsError("the engine was started without its Android data key, so keys cannot be opened")
    start()


def get(name: str) -> str | None:
    _ready()
    return key_index.get(name) or None


def put(name: str, value: str) -> None:
    _ready()
    key_index.put(name, value)


def delete(name: str) -> None:
    _ready()
    key_index.delete(name)


def summary(name: str) -> tuple[bool, str]:
    _ready()
    return key_index.summary(name)


def adopt() -> None:
    _ready()
    try:
        key_index.adopt()
    except (SecretsError, OSError):
        return


def seal_plain(name: str, value: str) -> None:
    _ready()
    form_secrets.migrate_plain(name, value)
    if not key_index.summary(name)[0]:
        key_index.get(name)


def where() -> dict:
    _ready()
    found = {"store": key_index.store()}
    if found["store"] == "system":
        return {**found, "message": "Keys are kept in this computer's password store."}
    if on_android():
        return {**found, "message": "Keys are kept in an encrypted file in FormRef's own storage, its key held by the Android Keystore."}
    return {**found, "message": "No system password store answers here, so keys are kept in an encrypted file in the FormRef data folder, readable only by your account, with its key in your config folder."}
