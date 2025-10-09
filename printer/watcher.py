import time
import threading
import asyncio
import sys
from .status import get_print_stats
from telegram import Bot
from config import BOT_TOKEN, ALLOWED_CHAT_ID

class PrintWatcher:
    def __init__(self):
        self.bot = Bot(token=BOT_TOKEN)
        self.last_state = None
        self.last_filename = None
        self._stop_event = threading.Event()

    def send_telegram(self, text: str):
        if not ALLOWED_CHAT_ID:
            return

        try:
            if sys.platform == "win32":
                asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(
                    self.bot.send_message(
                        chat_id=ALLOWED_CHAT_ID,
                        text=text,
                        parse_mode="HTML"
                    )
                )
            finally:
                loop.close()
                asyncio.set_event_loop(None)

            print(f"[Telegram] {text}")
        except Exception as e:
            print(f"[Telegram Error] {e}")

    def run(self):
        print("🔍 Запуск HTTP-наблюдателя за печатью...")
        while not self._stop_event.is_set():
            try:
                ps = get_print_stats()
                state = ps.get("state", "unknown")
                filename = ps.get("filename", "").strip()

                if state == "printing" and filename:
                    if self.last_state != "printing" or self.last_filename != filename:
                        self.send_telegram(f"🖨️ Началась печать: <b>{filename}</b>")
                        self.last_state = "printing"
                        self.last_filename = filename

                elif state == "complete":
                    if self.last_state == "printing":
                        msg = f"✅ Печать завершена: <b>{self.last_filename}</b>" if self.last_filename else "✅ Печать завершена!"
                        self.send_telegram(msg)
                        self.last_state = "complete"

                elif state in ("error", "cancelled"):
                    if self.last_state == "printing":
                        msg = f"⚠️ Печать прервана: <b>{self.last_filename}</b>" if self.last_filename else "⚠️ Печать прервана!"
                        self.send_telegram(msg)
                        self.last_state = state

                elif state == "standby":
                    if self.last_state in ("complete", "error", "cancelled"):
                        self.last_state = "standby"
                        self.last_filename = None

            except Exception as e:
                print(f"[Watcher] Ошибка: {e}")

            self._stop_event.wait(timeout=0.8)

    def stop(self):
        self._stop_event.set()