import asyncio
import threading
from telegram import Bot

class Notifier:
    def __init__(self, token: str, chat_id: str, loop: asyncio.AbstractEventLoop = None):
        self.chat_id = chat_id
        self.bot = Bot(token=token) if token else None
        # Если loop не передан, создадим собственный loop в потоке (как в watcher)
        if loop is None:
            self.loop = asyncio.new_event_loop()
            threading.Thread(target=self._start_loop, daemon=True).start()
        else:
            self.loop = loop

    def _start_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def send_photo(self, path: str, caption: str = ""):
        if not self.bot or not self.chat_id:
            return
        async def _send():
            try:
                with open(path, 'rb') as f:
                    await self.bot.send_photo(chat_id=self.chat_id, photo=f, caption=caption)
            except Exception as e:
                print("[Notifier] error:", e)
        asyncio.run_coroutine_threadsafe(_send(), self.loop)
