import asyncio

from ..core import android

PING_SECONDS = 5
GRACE_SECONDS = 20
KEPT = 8
RELAYS: dict[str, "Relay"] = {}


class Relay:
    """One agent turn, kept while it runs so a window whose link went silent can read on from where it stopped."""

    def __init__(self, source):
        self.log: list[dict] = []
        self.done = False
        self.followers = 0
        self.woke = asyncio.Event()
        self.leaving: asyncio.TimerHandle | None = None
        self.task = asyncio.create_task(self._read(source))

    def _wake(self) -> None:
        woke, self.woke = self.woke, asyncio.Event()
        woke.set()

    async def _read(self, source) -> None:
        try:
            async for event in source:
                self.log.append(event)
                if event["type"] == "start":
                    keep(event["turn_id"], self)
                self._wake()
        except Exception as exc:
            self.log.append({"type": "error", "message": str(exc)})
        finally:
            self.done = True
            self._wake()

    async def follow(self, after: int = 0):
        self.followers += 1
        if self.leaving:
            self.leaving.cancel()
            self.leaving = None
        try:
            while True:
                woke = self.woke
                while after < len(self.log):
                    after += 1
                    yield after, self.log[after - 1]
                if self.done:
                    return
                try:
                    await asyncio.wait_for(woke.wait(), PING_SECONDS)
                except asyncio.TimeoutError:
                    yield after, {"type": "ping"}
        finally:
            self.followers -= 1
            if not self.followers and not self.done:
                if android.on_android():
                    self.leaving = asyncio.get_running_loop().call_later(GRACE_SECONDS, self.task.cancel)
                else:
                    self.task.cancel()


def keep(turn_id: str, relay: Relay) -> None:
    ended = [key for key, value in RELAYS.items() if value.done]
    for key in ended[:max(0, len(ended) - KEPT + 1)]:
        del RELAYS[key]
    RELAYS[turn_id] = relay
