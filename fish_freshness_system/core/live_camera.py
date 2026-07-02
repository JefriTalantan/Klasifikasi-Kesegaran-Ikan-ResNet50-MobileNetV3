"""
live_camera.py — Multi-threaded AI processing pipeline untuk Live Camera SiKesik

Arsitektur 3 Thread:
  Thread 1 (FrameBuffer)  : Menerima frame dari browser, maintain latest frame
  Thread 2 (AIWorker)     : Proses inferensi MobileNetV3 + ResNet50 secara kontinu
  Thread 3 (FPSTracker)   : Hitung FPS inferensi dan maintain statistik

Kamera diakses via browser getUserMedia (support laptop + HP).
Frame dikirim ke server via AJAX, diproses oleh AI, hasil dikembalikan sebagai JSON.
"""

import io
import time
import threading
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import torch
from torchvision import transforms
from django.conf import settings

from .ml_utils import (
    _mobilenet_model, _resnet_model, get_device
)

# Confidence threshold — jika kedua model di bawah ini, dianggap bukan ikan
CONFIDENCE_THRESHOLD = 55.0  # persen


class LiveProcessor:
    """
    Singleton multi-threaded processor untuk live camera frames.

    Thread 1 — Frame Buffer:
        Menerima frame dari web request, simpan latest frame.
        Drop frame lama agar AI selalu proses frame terbaru.

    Thread 2 — AI Worker:
        Loop kontinu: ambil latest frame, jalankan inferensi kedua model,
        simpan hasil ke shared state.

    Thread 3 — FPS Tracker:
        Hitung inference FPS setiap detik, maintain statistik.
    """

    _instance = None
    _init_lock = threading.Lock()

    def __new__(cls):
        """Singleton pattern — hanya satu instance LiveProcessor."""
        with cls._init_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # Shared state — protected by locks
        self._frame_lock = threading.Lock()
        self._result_lock = threading.Lock()
        self._fps_lock = threading.Lock()

        self._latest_frame = None          # PIL Image terbaru dari browser
        self._latest_results = None        # Dict hasil AI terbaru
        self._frame_event = threading.Event()  # Signal ada frame baru
        self._stop_event = threading.Event()   # Signal stop

        # Threads
        self._ai_thread = None
        self._fps_thread = None
        self._running = False

        # FPS tracking
        self._inference_count = 0
        self._inference_fps = 0.0
        self._last_inference_time = 0.0

        # Transform — sama dengan inferensi normal
        self._transform = transforms.Compose([
            transforms.Resize((settings.IMG_SIZE, settings.IMG_SIZE)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=settings.IMAGENET_MEAN,
                std=settings.IMAGENET_STD
            )
        ])

    def start(self):
        """Start AI worker dan FPS tracker threads."""
        if self._running:
            return

        self._stop_event.clear()
        self._running = True

        # Thread 2 — AI Worker
        self._ai_thread = threading.Thread(
            target=self._ai_worker_loop,
            name="SiKesik-AIWorker",
            daemon=True
        )
        self._ai_thread.start()

        # Thread 3 — FPS Tracker
        self._fps_thread = threading.Thread(
            target=self._fps_tracker_loop,
            name="SiKesik-FPSTracker",
            daemon=True
        )
        self._fps_thread.start()

        print("[SiKesik LiveCam] Started — AI Worker + FPS Tracker threads running")

    def stop(self):
        """Stop semua threads."""
        self._stop_event.set()
        self._frame_event.set()  # Unblock waiting AI thread
        self._running = False

        if self._ai_thread and self._ai_thread.is_alive():
            self._ai_thread.join(timeout=3)
        if self._fps_thread and self._fps_thread.is_alive():
            self._fps_thread.join(timeout=3)

        # Reset state
        with self._frame_lock:
            self._latest_frame = None
        with self._result_lock:
            self._latest_results = None
        with self._fps_lock:
            self._inference_count = 0
            self._inference_fps = 0.0

        print("[SiKesik LiveCam] Stopped")

    @property
    def is_running(self):
        return self._running

    # ==========================================================
    # Thread 1 — Frame Buffer (called from Django view thread)
    # ==========================================================
    def submit_frame(self, frame_bytes):
        """
        Menerima frame dari browser (JPEG bytes), decode ke PIL Image,
        simpan sebagai latest frame. Drop frame lama.
        """
        try:
            img = Image.open(io.BytesIO(frame_bytes)).convert('RGB')
            with self._frame_lock:
                self._latest_frame = img
            self._frame_event.set()  # Signal AI thread
        except Exception as e:
            print(f"[SiKesik LiveCam] Error decoding frame: {e}")

    # ==========================================================
    # Thread 2 — AI Worker
    # ==========================================================
    def _ai_worker_loop(self):
        """
        Loop kontinu: tunggu frame baru, jalankan inferensi kedua model,
        simpan hasil. Selalu proses frame terbaru (skip frame lama).
        """
        device = get_device()

        while not self._stop_event.is_set():
            # Tunggu signal ada frame baru (max 0.5s timeout)
            self._frame_event.wait(timeout=0.5)
            self._frame_event.clear()

            if self._stop_event.is_set():
                break

            # Ambil frame terbaru
            with self._frame_lock:
                frame = self._latest_frame

            if frame is None:
                continue

            try:
                # Preprocess
                img_tensor = self._transform(frame).unsqueeze(0).to(device)

                # --- Inferensi MobileNetV3 ---
                t0 = time.perf_counter()
                with torch.no_grad():
                    output_mn = _mobilenet_model(img_tensor)
                mn_time = (time.perf_counter() - t0) * 1000

                probs_mn = torch.softmax(output_mn, dim=1)[0]
                pred_idx_mn = torch.argmax(probs_mn).item()

                # --- Inferensi ResNet50 ---
                t0 = time.perf_counter()
                with torch.no_grad():
                    output_rn = _resnet_model(img_tensor)
                rn_time = (time.perf_counter() - t0) * 1000

                probs_rn = torch.softmax(output_rn, dim=1)[0]
                pred_idx_rn = torch.argmax(probs_rn).item()

                mn_conf = round(probs_mn[pred_idx_mn].item() * 100, 1)
                rn_conf = round(probs_rn[pred_idx_rn].item() * 100, 1)

                # Cek apakah confidence cukup tinggi (ada ikan)
                is_fish = (
                    mn_conf >= CONFIDENCE_THRESHOLD or
                    rn_conf >= CONFIDENCE_THRESHOLD
                )

                results = {
                    'mobilenet': {
                        'prediction': settings.CLASS_NAMES[pred_idx_mn],
                        'confidence': mn_conf,
                        'conf_hf': round(probs_mn[0].item() * 100, 1),
                        'conf_fr': round(probs_mn[1].item() * 100, 1),
                        'conf_nf': round(probs_mn[2].item() * 100, 1),
                        'inference_ms': round(mn_time, 1),
                    },
                    'resnet': {
                        'prediction': settings.CLASS_NAMES[pred_idx_rn],
                        'confidence': rn_conf,
                        'conf_hf': round(probs_rn[0].item() * 100, 1),
                        'conf_fr': round(probs_rn[1].item() * 100, 1),
                        'conf_nf': round(probs_rn[2].item() * 100, 1),
                        'inference_ms': round(rn_time, 1),
                    },
                    'is_fish_detected': is_fish,
                    'models_agree': (
                        settings.CLASS_NAMES[pred_idx_mn] ==
                        settings.CLASS_NAMES[pred_idx_rn]
                    ) if is_fish else False,
                    'timestamp': time.time(),
                    'total_inference_ms': round(mn_time + rn_time, 1),
                }

                with self._result_lock:
                    self._latest_results = results

                with self._fps_lock:
                    self._inference_count += 1
                    self._last_inference_time = time.time()

            except Exception as e:
                print(f"[SiKesik LiveCam] AI inference error: {e}")

    # ==========================================================
    # Thread 3 — FPS Tracker
    # ==========================================================
    def _fps_tracker_loop(self):
        """Hitung inference FPS setiap detik."""
        while not self._stop_event.is_set():
            with self._fps_lock:
                count_start = self._inference_count

            time.sleep(1.0)

            if self._stop_event.is_set():
                break

            with self._fps_lock:
                count_end = self._inference_count
                self._inference_fps = count_end - count_start

    # ==========================================================
    # Public API
    # ==========================================================
    def get_latest_results(self):
        """Ambil hasil AI terbaru (dipanggil dari view thread)."""
        with self._result_lock:
            results = self._latest_results
        with self._fps_lock:
            fps = self._inference_fps

        if results:
            results = dict(results)  # shallow copy
            results['inference_fps'] = fps
        return results

    def get_latest_frame(self):
        """Ambil frame PIL Image terbaru."""
        with self._frame_lock:
            return self._latest_frame

    def capture_with_bbox(self):
        """
        Capture frame saat ini dengan bounding box overlay.
        Returns: (PIL Image with bbox, results dict) or (None, None)
        """
        frame = self.get_latest_frame()
        results = self.get_latest_results()

        if frame is None or results is None:
            return None, None

        # Draw bounding box pada copy frame
        img_with_bbox = frame.copy()
        draw = ImageDraw.Draw(img_with_bbox)

        w, h = img_with_bbox.size

        # Bounding box: center 70% of frame
        box_margin_x = int(w * 0.15)
        box_margin_y = int(h * 0.10)
        x1, y1 = box_margin_x, box_margin_y
        x2, y2 = w - box_margin_x, h - box_margin_y

        # Warna berdasarkan prediksi (gunakan ResNet50 sebagai primary)
        prediction = results['resnet']['prediction']
        if prediction == 'Highly Fresh':
            color = (39, 174, 96)     # Green
        elif prediction == 'Fresh':
            color = (243, 156, 18)    # Amber
        else:
            color = (231, 76, 60)     # Red

        # Draw bounding box (3px thick)
        for i in range(3):
            draw.rectangle(
                [x1 - i, y1 - i, x2 + i, y2 + i],
                outline=color
            )

        # Label background
        mn_pred = results['mobilenet']['prediction']
        mn_conf = results['mobilenet']['confidence']
        rn_pred = results['resnet']['prediction']
        rn_conf = results['resnet']['confidence']

        label_mn = f"MN: {mn_pred} ({mn_conf}%)"
        label_rn = f"RN: {rn_pred} ({rn_conf}%)"

        # Draw label backgrounds
        try:
            font = ImageFont.truetype("arial.ttf", max(14, int(h * 0.03)))
        except (IOError, OSError):
            font = ImageFont.load_default()

        # MobileNetV3 label (top-left of box)
        bbox_mn = draw.textbbox((x1, y1 - 40), label_mn, font=font)
        draw.rectangle(
            [bbox_mn[0] - 2, bbox_mn[1] - 2, bbox_mn[2] + 2, bbox_mn[3] + 2],
            fill=color
        )
        draw.text((x1, y1 - 40), label_mn, fill=(255, 255, 255), font=font)

        # ResNet50 label (below MobileNetV3 label)
        bbox_rn = draw.textbbox((x1, y1 - 20), label_rn, font=font)
        draw.rectangle(
            [bbox_rn[0] - 2, bbox_rn[1] - 2, bbox_rn[2] + 2, bbox_rn[3] + 2],
            fill=color
        )
        draw.text((x1, y1 - 20), label_rn, fill=(255, 255, 255), font=font)

        return img_with_bbox, results


# Singleton instance
live_processor = LiveProcessor()
