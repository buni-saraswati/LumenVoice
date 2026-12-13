"""Mic (16 kHz) and speaker (24 kHz). No echo cancellation: use headphones."""
import asyncio, threading
import sounddevice as sd

class Speaker:
    def __init__(self):
        self._buffer, self._lock = bytearray(), threading.Lock()
        self._stream = sd.RawOutputStream(samplerate=24000, channels=1, dtype="int16", callback=self._fill)
        self._stream.start()

    def _fill(self, out, frames, *_):
        with self._lock:
            chunk = bytes(self._buffer[:len(out)])
            del self._buffer[:len(out)]
        out[:] = chunk.ljust(len(out), b"\0")

    def play(self, data):
        with self._lock:
            self._buffer += data

    def flush(self):
        with self._lock:
            self._buffer.clear()

async def stream_mic(send):
    loop, queue = asyncio.get_running_loop(), asyncio.Queue(maxsize=50)

    def push(data):
        if not queue.full():
            queue.put_nowait(data)

    with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16", blocksize=800,
                           callback=lambda data, *_: loop.call_soon_threadsafe(push, bytes(data))):
        while True:
            await send(await queue.get())
