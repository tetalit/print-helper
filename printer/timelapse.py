import os
import time
import threading
from typing import Optional
from PIL import Image
import cv2
from .detector.camera import fetch_snapshot
from config.config import BOT_TOKEN, ALLOWED_CHAT_ID
from telegram import Bot
import asyncio
import tempfile
import shutil


class TimelapseRecorder:
    def __init__(self):
        self.bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None
        self.chat_id = ALLOWED_CHAT_ID
        self.current_print_filename = None
        self.captured_images = []
        self.last_progress_checkpoint = 0
        self.progress_interval = 5  # Capture every 5%
        self.timelapse_dir = os.path.join(os.getcwd(), "timelapse_images")
        os.makedirs(self.timelapse_dir, exist_ok=True)
        
        # Create temporary directory for current print
        self.temp_dir = None
        
        # Create event loop for async operations
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run_loop, daemon=True).start()
    
    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()
    
    def _cleanup_temp_dir(self):
        """Remove temporary directory for current print"""
        if self.temp_dir and os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
                print(f"[Timelapse] Cleaned up temp directory: {self.temp_dir}")
            except Exception as e:
                print(f"[Timelapse] Error cleaning up temp directory: {e}")
    
    def start_recording(self, filename: str):
        """Start a new timelapse recording for a print job"""
        self.current_print_filename = filename
        self.captured_images = []
        self.last_progress_checkpoint = 0
        
        # Create temporary directory for this print job
        self._cleanup_temp_dir()
        timestamp = int(time.time())
        self.temp_dir = os.path.join(self.timelapse_dir, f"print_{timestamp}_{filename.replace('/', '_').replace('.', '_')}")
        os.makedirs(self.temp_dir, exist_ok=True)
        
        print(f"[Timelapse] Started recording for: {filename} in {self.temp_dir}")
    
    def capture_frame(self, progress: float):
        """Capture a frame if progress threshold is reached"""
        if not self.current_print_filename or progress < 0.01:  # Skip if no print or very early
            return False
            
        # Check if we've reached the next checkpoint
        next_checkpoint = ((int(progress * 100) // self.progress_interval) * self.progress_interval)
        
        if next_checkpoint > self.last_progress_checkpoint:
            # Capture image at each 5% increment
            for checkpoint in range(self.last_progress_checkpoint + self.progress_interval, next_checkpoint + 1, self.progress_interval):
                if checkpoint > self.last_progress_checkpoint:
                    self._capture_single_frame(progress, checkpoint)
                    self.last_progress_checkpoint = checkpoint
                    print(f"[Timelapse] Captured frame at {checkpoint}% progress")
        
        return len(self.captured_images) > 0
    
    def _capture_single_frame(self, current_progress: float, target_progress: int):
        """Actually capture a single frame and save it"""
        try:
            # Fetch snapshot from camera
            img = fetch_snapshot()
            
            if img is not None:
                # Generate filename with progress info
                timestamp = int(time.time())
                filename = f"frame_{target_progress:03d}_{timestamp}.jpg"
                filepath = os.path.join(self.temp_dir, filename)
                
                # Save the image
                success = cv2.imwrite(filepath, img)
                if success:
                    self.captured_images.append(filepath)
                    print(f"[Timelapse] Saved frame: {filepath}")
                else:
                    print(f"[Timelapse] Failed to save frame: {filepath}")
            else:
                print("[Timelapse] Failed to capture snapshot")
        except Exception as e:
            print(f"[Timelapse] Error capturing frame: {e}")
    
    def stop_recording(self):
        """Stop recording and return path to created GIF"""
        if not self.current_print_filename:
            return None
            
        gif_path = None
        if len(self.captured_images) > 0:
            print(f"[Timelapse] Creating GIF from {len(self.captured_images)} images...")
            gif_path = self._create_gif()
        
        print(f"[Timelapse] Stopped recording for: {self.current_print_filename}")
        self.current_print_filename = None
        self.captured_images = []
        
        return gif_path
    
    def _create_gif(self):
        """Create a GIF from captured images"""
        if not self.captured_images:
            return None
            
        # Sort images by filename to ensure correct order
        sorted_images = sorted(self.captured_images, key=lambda x: os.path.basename(x))
        
        try:
            # Load all images
            pil_images = []
            for img_path in sorted_images:
                try:
                    pil_img = Image.open(img_path)
                    # Resize if too large to reduce GIF size
                    if pil_img.width > 800 or pil_img.height > 600:
                        pil_img.thumbnail((800, 600), Image.Resampling.LANCZOS)
                    pil_images.append(pil_img.copy())  # Use copy() to avoid issues with image closing
                except Exception as e:
                    print(f"[Timelapse] Error loading image {img_path}: {e}")
            
            if not pil_images:
                print("[Timelapse] No valid images to create GIF")
                return None
            
            # Create GIF
            timestamp = int(time.time())
            gif_filename = f"timelapse_{timestamp}_{self.current_print_filename.replace('/', '_').replace('.', '_')}.gif"
            gif_path = os.path.join(self.timelapse_dir, gif_filename)
            
            if pil_images:
                # Save as GIF with reasonable duration and loop
                pil_images[0].save(
                    gif_path,
                    save_all=True,
                    append_images=pil_images[1:],
                    duration=500,  # 500ms per frame
                    loop=0,  # Infinite loop
                    optimize=True
                )
                
                print(f"[Timelapse] Created GIF: {gif_path} with {len(pil_images)} frames")
                return gif_path
            
        except Exception as e:
            print(f"[Timelapse] Error creating GIF: {e}")
            import traceback
            traceback.print_exc()
        
        return None
    
    def send_gif_to_telegram(self, gif_path: str, caption: str = ""):
        """Send the created GIF to Telegram"""
        if not self.bot or not self.chat_id or not gif_path or not os.path.exists(gif_path):
            print(f"[Timelapse] Cannot send GIF - bot: {bool(self.bot)}, chat_id: {bool(self.chat_id)}, path exists: {bool(gif_path) and os.path.exists(gif_path)}")
            return
            
        async def _send_gif():
            try:
                with open(gif_path, 'rb') as gif_file:
                    await self.bot.send_animation(
                        chat_id=self.chat_id,
                        animation=gif_file,
                        caption=caption,
                        parse_mode="HTML"
                    )
                print(f"[Timelapse] Sent GIF to Telegram: {gif_path}")
            except Exception as e:
                print(f"[Timelapse] Error sending GIF to Telegram: {e}")
        
        asyncio.run_coroutine_threadsafe(_send_gif(), self.loop)
    
    def cleanup(self):
        """Clean up resources"""
        self._cleanup_temp_dir()
        if self.loop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self.loop.stop)