"""
ml_utils.py — Fungsi load model & inferensi untuk SiKesik
Arsitektur model identik dengan notebook training (fish_freshness_v2.ipynb)
"""

import time
import torch
import torch.nn as nn
from torchvision import transforms
from torchvision.models import mobilenet_v3_large, MobileNet_V3_Large_Weights
from torchvision.models import resnet50, ResNet50_Weights
from PIL import Image
from django.conf import settings

# ============================================================
# Global model containers (singleton pattern)
# ============================================================
_mobilenet_model = None
_resnet_model = None
_device = None


def get_device():
    """Deteksi device: GPU jika tersedia, else CPU."""
    global _device
    if _device is None:
        _device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    return _device


def build_mobilenetv3(num_classes=3):
    """
    Build arsitektur MobileNetV3-Large — identik dengan notebook training.
    Custom classifier head: 1024 hidden + Hardswish + Dropout(0.5)
    """
    model = mobilenet_v3_large(weights=None)  # no pretrained, kita load weights sendiri

    in_features = model.classifier[0].in_features
    model.classifier = nn.Sequential(
        nn.Linear(in_features, 1024),
        nn.Hardswish(),
        nn.Dropout(p=0.5),
        nn.Linear(1024, num_classes)
    )
    return model


def build_resnet50(num_classes=3):
    """
    Build arsitektur ResNet50 — identik dengan notebook training.
    Custom FC head: 1024 hidden + ReLU + Dropout(0.5)
    """
    model = resnet50(weights=None)  # no pretrained

    in_features = model.fc.in_features
    model.fc = nn.Sequential(
        nn.Linear(in_features, 1024),
        nn.ReLU(),
        nn.Dropout(p=0.5),
        nn.Linear(1024, num_classes)
    )
    return model


def load_models():
    """
    Load kedua model dari file .pth yang sudah ditrain.
    Dipanggil sekali saat server start via AppConfig.ready().
    """
    global _mobilenet_model, _resnet_model

    device = get_device()

    # Load MobileNetV3
    print(f"[SiKesik] Loading MobileNetV3-Large from {settings.MOBILENET_MODEL_PATH}...")
    _mobilenet_model = build_mobilenetv3(num_classes=settings.NUM_CLASSES)
    state_dict = torch.load(
        settings.MOBILENET_MODEL_PATH,
        map_location=device,
        weights_only=True
    )
    _mobilenet_model.load_state_dict(state_dict)
    _mobilenet_model.to(device)
    _mobilenet_model.eval()
    print("[SiKesik] [OK] MobileNetV3-Large loaded successfully!")

    # Load ResNet50
    print(f"[SiKesik] Loading ResNet50 from {settings.RESNET_MODEL_PATH}...")
    _resnet_model = build_resnet50(num_classes=settings.NUM_CLASSES)
    state_dict = torch.load(
        settings.RESNET_MODEL_PATH,
        map_location=device,
        weights_only=True
    )
    _resnet_model.load_state_dict(state_dict)
    _resnet_model.to(device)
    _resnet_model.eval()
    print("[SiKesik] [OK] ResNet50 loaded successfully!")

    print(f"[SiKesik] Both models loaded on device: {device}")


def get_transform():
    """
    Transform untuk inferensi — identik dengan val_test_tf di notebook.
    Resize 224x224, ToTensor, Normalize ImageNet.
    """
    return transforms.Compose([
        transforms.Resize((settings.IMG_SIZE, settings.IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(mean=settings.IMAGENET_MEAN, std=settings.IMAGENET_STD)
    ])


def predict_single(image_path):
    """
    Jalankan inferensi pada satu gambar menggunakan kedua model.

    Args:
        image_path: Path ke file gambar

    Returns:
        dict dengan hasil prediksi dari kedua model:
        {
            'mobilenet': {
                'prediction': str,       # 'Highly Fresh' / 'Fresh' / 'Not Fresh'
                'confidence': float,     # 0-1, confidence kelas terprediksi
                'conf_hf': float,        # confidence Highly Fresh
                'conf_fr': float,        # confidence Fresh
                'conf_nf': float,        # confidence Not Fresh
                'inference_ms': float,   # waktu inferensi (ms)
            },
            'resnet': { ... same structure ... },
            'models_agree': bool,
        }
    """
    global _mobilenet_model, _resnet_model

    if _mobilenet_model is None or _resnet_model is None:
        raise RuntimeError("Model belum di-load! Pastikan server sudah start dengan benar.")

    device = get_device()
    transform = get_transform()

    # Load dan preprocess gambar
    img = Image.open(image_path).convert('RGB')
    img_tensor = transform(img).unsqueeze(0).to(device)  # [1, 3, 224, 224]

    results = {}

    # --- Inferensi MobileNetV3 ---
    with torch.no_grad():
        start_time = time.perf_counter()
        output_mn = _mobilenet_model(img_tensor)
        mn_time = (time.perf_counter() - start_time) * 1000  # ms

    probs_mn = torch.softmax(output_mn, dim=1)[0]  # [3]
    pred_idx_mn = torch.argmax(probs_mn).item()

    results['mobilenet'] = {
        'prediction': settings.CLASS_NAMES[pred_idx_mn],
        'confidence': probs_mn[pred_idx_mn].item(),
        'conf_hf': probs_mn[0].item(),
        'conf_fr': probs_mn[1].item(),
        'conf_nf': probs_mn[2].item(),
        'inference_ms': round(mn_time, 2),
    }

    # --- Inferensi ResNet50 ---
    with torch.no_grad():
        start_time = time.perf_counter()
        output_rn = _resnet_model(img_tensor)
        rn_time = (time.perf_counter() - start_time) * 1000  # ms

    probs_rn = torch.softmax(output_rn, dim=1)[0]  # [3]
    pred_idx_rn = torch.argmax(probs_rn).item()

    results['resnet'] = {
        'prediction': settings.CLASS_NAMES[pred_idx_rn],
        'confidence': probs_rn[pred_idx_rn].item(),
        'conf_hf': probs_rn[0].item(),
        'conf_fr': probs_rn[1].item(),
        'conf_nf': probs_rn[2].item(),
        'inference_ms': round(rn_time, 2),
    }

    # Cek kesepakatan model
    results['models_agree'] = (results['mobilenet']['prediction'] == results['resnet']['prediction'])

    return results
