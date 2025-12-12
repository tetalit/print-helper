import threading
import asyncio
import sys
from .status import get_print_stats, get_display_status
from .timelapse import TimelapseRecorder
from telegram import Bot
from config.config import BOT_TOKEN, ALLOWED_CHAT_ID

class PrintWatcher:
    def __init__(self):
        self.bot = Bot(token=BOT_TOKEN)
        self.last_state = None
        self.last_filename = None
        self.last_progress = 0
        self._stop_event = threading.Event()
        self.timelapse_recorder = TimelapseRecorder()

        # Создаём отдельный event loop для отправки Telegram сообщений
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run_loop, daemon=True).start()

    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def send_telegram(self, text: str):
        if not ALLOWED_CHAT_ID:
            return

        async def _send():
            try:
                await self.bot.send_message(
                    chat_id=ALLOWED_CHAT_ID,
                    text=text,
                    parse_mode="HTML"
                )
                print(f"[Telegram] {text}")
            except Exception as e:
                print(f"[Telegram Error] {e}")

        asyncio.run_coroutine_threadsafe(_send(), self.loop)

    def run(self):
        print("🔍 Запуск наблюдателя за печатью...")
        notified_complete = False

        while not self._stop_event.is_set():
            try:
                ps = get_print_stats()
                ds = get_display_status()

                state = ps.get("state", "unknown")
                filename = ps.get("filename", "").strip()
                progress = ds.get("progress", 0)

                print(f"[Watcher] state={state}, progress={progress:.2f}, file={filename}")

                if state == "printing" and filename:
                    if self.last_state != "printing" or self.last_filename != filename:
                        self.send_telegram(f"Началась печать: <b>{filename}</b>")
                        self.last_state = "printing"
                        self.last_filename = filename
                        notified_complete = False
                        # Start timelapse recording
                        self.timelapse_recorder.start_recording(filename)

                    # Capture frame for timelapse every 5% progress
                    if self.last_progress != progress:
                        self.timelapse_recorder.capture_frame(progress)

                elif state == "complete" and not notified_complete:
                    if self.last_state == "printing":
                        # Stop timelapse recording and create GIF
                        gif_path = self.timelapse_recorder.stop_recording()
                        
                        msg = (
                            f"✅Печать завершена: <b>{self.last_filename}</b>"
                            if self.last_filename else
                            "Печать завершена!"
                        )
                        self.send_telegram(msg)
                        
                        # Send timelapse GIF if available
                        if gif_path:
                            caption = f"Таймлапс завершенной печати: <b>{self.last_filename}</b>"
                            self.timelapse_recorder.send_gif_to_telegram(gif_path, caption)
                        
                        notified_complete = True
                        self.last_state = "complete"
                        self.last_filename = None

                elif state in ("error", "cancelled"):
                    if self.last_state == "printing":
                        # Stop timelapse recording if print was cancelled/error
                        gif_path = self.timelapse_recorder.stop_recording()
                        
                        msg = (
                            f"❌Печать прервана: <b>{self.last_filename}</b>"
                            if self.last_filename else
                            "Печать прервана!"
                        )
                        self.send_telegram(msg)
                        
                        # Send timelapse GIF if available (partial timelapse)
                        if gif_path:
                            caption = f"Таймлапс прерванной печати: <b>{self.last_filename}</b>"
                            self.timelapse_recorder.send_gif_to_telegram(gif_path, caption)
                        
                        self.last_state = state
                        self.last_filename = None
                        notified_complete = False

                # === СБРОС ФЛАГА после возврата в idle ===
                elif state in ("standby", "idle") and self.last_state in ("complete", "error", "cancelled"):
                    self.last_state = "idle"
                    self.last_filename = None
                    notified_complete = False

                self.last_progress = progress

            except Exception as e:
                print(f"[Watcher] Ошибка: {e}")

            self._stop_event.wait(timeout=1.5)

    def stop(self):
        self._stop_event.set()
        self.timelapse_recorder.cleanup()
        self.loop.call_soon_threadsafe(self.loop.stop)
