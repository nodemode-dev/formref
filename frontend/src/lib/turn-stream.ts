const QUIET_MS = 8000;
const TICK_MS = 1000;
const LATE_MS = 2000;
const TRIES = 5;

class Refused extends Error {}

/** Reads an agent turn's events. A link that breaks or goes silent is replaced and reading goes on after the last event. */
export async function readTurn<T extends { type: string }>(begin: () => Promise<Response>, follow: (after: number, signal: AbortSignal) => Promise<Response>, take: (event: T) => void): Promise<boolean> {
  let seen = 0;
  let tries = 0;
  for (;;) {
    const cut = new AbortController();
    let watch = 0;
    try {
      let response = seen ? null : await begin();
      let heard = performance.now();
      let tick = heard;
      let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
      watch = window.setInterval(() => {
        const now = performance.now();
        if (now - tick > LATE_MS) heard = now;
        tick = now;
        if (document.visibilityState !== 'visible' || now - heard <= QUIET_MS) return;
        cut.abort();
        void reader?.cancel().catch(() => undefined);
      }, TICK_MS);
      response ??= await follow(seen, cut.signal);
      if (!response.ok || !response.body) throw new Refused(`The agent service answered ${response.status}.`);
      reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (cut.signal.aborted) throw new Error('The turn did not finish.');
        if (done) return false;
        heard = performance.now();
        buffer += decoder.decode(value, { stream: true });
        let at: number;
        while ((at = buffer.indexOf('\n\n')) >= 0) {
          const lines = buffer.slice(0, at).split('\n');
          buffer = buffer.slice(at + 2);
          const data = lines.find(line => line.startsWith('data: '));
          if (!data) continue;
          const event = JSON.parse(data.slice(6)) as T;
          if (event.type === 'ping') continue;
          seen = Number(lines.find(line => line.startsWith('id: '))?.slice(4)) || seen + 1;
          tries = 0;
          take(event);
          if (event.type === 'done') return true;
        }
      }
    } catch (reason) {
      if (!seen || reason instanceof Refused || ++tries > TRIES) throw reason;
    } finally {
      window.clearInterval(watch);
    }
    await new Promise(done => window.setTimeout(done, 300 * tries));
  }
}
