"""
apps.py — Load model saat server start menggunakan AppConfig.ready()
"""

import os
from django.apps import AppConfig
from django.conf import settings


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = 'SiKesik Core'

    def ready(self):
        """
        Load kedua model (MobileNetV3 & ResNet50) saat Django server start.
        Model hanya di-load sekali dan disimpan di memory (singleton pattern).
        """
        # Hindari double-load saat auto-reload Django dev server
        import sys
        if 'runserver' in sys.argv and os.environ.get('RUN_MAIN') != 'true':
            return

        # Cek apakah file model ada
        if not os.path.exists(settings.MOBILENET_MODEL_PATH):
            print(f"[SiKesik] [WARN] MobileNetV3 model tidak ditemukan: {settings.MOBILENET_MODEL_PATH}")
            print("[SiKesik] [WARN] Sistem akan berjalan tanpa model. Upload foto tidak akan berfungsi.")
            return

        if not os.path.exists(settings.RESNET_MODEL_PATH):
            print(f"[SiKesik] [WARN] ResNet50 model tidak ditemukan: {settings.RESNET_MODEL_PATH}")
            print("[SiKesik] [WARN] Sistem akan berjalan tanpa model. Upload foto tidak akan berfungsi.")
            return

        try:
            from core.ml_utils import load_models
            load_models()
        except Exception as e:
            print(f"[SiKesik] [ERROR] Error loading models: {e}")
            print("[SiKesik] [WARN] Sistem akan berjalan tanpa model.")
