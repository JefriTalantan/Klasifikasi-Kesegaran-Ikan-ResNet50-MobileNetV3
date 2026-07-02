"""
views.py — Logika upload, prediksi, riwayat, dan dashboard SiKesik
"""

import os
import uuid
import json
from datetime import timedelta

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.conf import settings
from django.utils import timezone
from django.db.models import Count, Avg, Q
from django.contrib import messages

from .models import ClassificationResult
from .ml_utils import predict_single


def index(request):
    """Halaman utama — upload foto ikan."""
    return render(request, 'index.html')


def classify(request):
    """
    Handle POST upload foto, validasi, inferensi, simpan ke DB.
    Redirect ke halaman result.
    """
    if request.method != 'POST':
        return redirect('index')

    # Validasi file ada
    if 'image' not in request.FILES:
        messages.error(request, 'Silakan pilih foto ikan terlebih dahulu.')
        return redirect('index')

    uploaded_file = request.FILES['image']

    # Validasi ekstensi
    _, ext = os.path.splitext(uploaded_file.name)
    if ext.lower() not in settings.ALLOWED_IMAGE_EXTENSIONS:
        messages.error(request, 'Format file tidak didukung. Gunakan JPG atau PNG.')
        return redirect('index')

    # Validasi ukuran
    if uploaded_file.size > settings.MAX_UPLOAD_SIZE:
        messages.error(request, 'Ukuran file melebihi 10 MB.')
        return redirect('index')

    # Validasi magic bytes (cek header file bukan hanya ekstensi)
    header = uploaded_file.read(8)
    uploaded_file.seek(0)  # Reset file pointer

    valid_signatures = [
        b'\xff\xd8\xff',           # JPEG
        b'\x89PNG\r\n\x1a\n',     # PNG
    ]
    is_valid_image = any(header.startswith(sig) for sig in valid_signatures)
    if not is_valid_image:
        messages.error(request, 'File bukan gambar yang valid. Gunakan JPG atau PNG.')
        return redirect('index')

    # Simpan gambar ke media/uploads/ dengan nama unik
    unique_name = f"{uuid.uuid4().hex}_{uploaded_file.name}"
    upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, unique_name)

    with open(file_path, 'wb+') as dest:
        for chunk in uploaded_file.chunks():
            dest.write(chunk)

    try:
        # Jalankan inferensi kedua model
        results = predict_single(file_path)

        # Simpan ke database
        classification = ClassificationResult.objects.create(
            image=f'uploads/{unique_name}',
            mn_prediction=results['mobilenet']['prediction'],
            mn_confidence=results['mobilenet']['confidence'],
            mn_conf_hf=results['mobilenet']['conf_hf'],
            mn_conf_fr=results['mobilenet']['conf_fr'],
            mn_conf_nf=results['mobilenet']['conf_nf'],
            mn_inference_ms=results['mobilenet']['inference_ms'],
            rn_prediction=results['resnet']['prediction'],
            rn_confidence=results['resnet']['confidence'],
            rn_conf_hf=results['resnet']['conf_hf'],
            rn_conf_fr=results['resnet']['conf_fr'],
            rn_conf_nf=results['resnet']['conf_nf'],
            rn_inference_ms=results['resnet']['inference_ms'],
            models_agree=results['models_agree'],
        )

        return redirect('result', pk=classification.pk)

    except RuntimeError as e:
        messages.error(request, f'Error saat klasifikasi: {str(e)}')
        # Hapus file yang sudah diupload jika gagal
        if os.path.exists(file_path):
            os.remove(file_path)
        return redirect('index')

    except Exception as e:
        messages.error(request, f'Terjadi kesalahan: {str(e)}')
        if os.path.exists(file_path):
            os.remove(file_path)
        return redirect('index')


def result(request, pk):
    """Halaman hasil klasifikasi side-by-side."""
    classification = get_object_or_404(ClassificationResult, pk=pk)

    context = {
        'c': classification,
        'badge_colors': {
            'Highly Fresh': '#27AE60',
            'Fresh': '#F39C12',
            'Not Fresh': '#E74C3C',
        },
        'badge_icons': {
            'Highly Fresh': '🟢',
            'Fresh': '🟡',
            'Not Fresh': '🔴',
        },
    }
    return render(request, 'result.html', context)


def save_to_history(request, pk):
    """Tandai hasil klasifikasi untuk disimpan ke riwayat."""
    classification = get_object_or_404(ClassificationResult, pk=pk)
    classification.saved_to_history = True
    classification.save()
    messages.success(request, 'Hasil klasifikasi berhasil disimpan ke riwayat!')
    return redirect('result', pk=pk)


def history(request):
    """Halaman riwayat klasifikasi dengan filter dan sorting."""
    queryset = ClassificationResult.objects.filter(saved_to_history=True)

    # Filter by kelas
    filter_class = request.GET.get('filter', 'all')
    if filter_class == 'highly_fresh':
        queryset = queryset.filter(
            Q(mn_prediction='Highly Fresh') | Q(rn_prediction='Highly Fresh')
        )
    elif filter_class == 'fresh':
        queryset = queryset.filter(
            Q(mn_prediction='Fresh') | Q(rn_prediction='Fresh')
        )
    elif filter_class == 'not_fresh':
        queryset = queryset.filter(
            Q(mn_prediction='Not Fresh') | Q(rn_prediction='Not Fresh')
        )

    # Filter by kesepakatan model
    filter_agree = request.GET.get('agreement', 'all')
    if filter_agree == 'agree':
        queryset = queryset.filter(models_agree=True)
    elif filter_agree == 'disagree':
        queryset = queryset.filter(models_agree=False)

    # Sorting
    sort_by = request.GET.get('sort', 'newest')
    if sort_by == 'oldest':
        queryset = queryset.order_by('uploaded_at')
    else:
        queryset = queryset.order_by('-uploaded_at')

    context = {
        'results': queryset,
        'filter_class': filter_class,
        'filter_agree': filter_agree,
        'sort_by': sort_by,
        'total_count': queryset.count(),
        'badge_icons': {
            'Highly Fresh': '🟢',
            'Fresh': '🟡',
            'Not Fresh': '🔴',
        },
    }
    return render(request, 'history.html', context)


def history_detail(request, pk):
    """Detail lengkap satu hasil klasifikasi dari riwayat."""
    classification = get_object_or_404(ClassificationResult, pk=pk)
    context = {
        'c': classification,
        'badge_colors': {
            'Highly Fresh': '#27AE60',
            'Fresh': '#F39C12',
            'Not Fresh': '#E74C3C',
        },
        'badge_icons': {
            'Highly Fresh': '🟢',
            'Fresh': '🟡',
            'Not Fresh': '🔴',
        },
    }
    return render(request, 'result.html', context)


def dashboard(request):
    """Dashboard statistik penggunaan."""
    all_results = ClassificationResult.objects.filter(saved_to_history=True)
    total = all_results.count()

    # 4 Kartu Statistik
    if total > 0:
        # Kelas terbanyak (berdasarkan MobileNetV3)
        class_counts = all_results.values('mn_prediction').annotate(
            count=Count('mn_prediction')
        ).order_by('-count')
        most_common_class = class_counts[0]['mn_prediction'] if class_counts else '-'
        most_common_pct = round(class_counts[0]['count'] / total * 100, 1) if class_counts else 0

        # Rata-rata confidence
        avg_mn_conf = all_results.aggregate(avg=Avg('mn_confidence'))['avg'] or 0
        avg_rn_conf = all_results.aggregate(avg=Avg('rn_confidence'))['avg'] or 0
    else:
        most_common_class = '-'
        most_common_pct = 0
        avg_mn_conf = 0
        avg_rn_conf = 0

    # Distribusi kelas (untuk pie chart) — berdasarkan MobileNetV3
    distribution = {
        'Highly Fresh': all_results.filter(mn_prediction='Highly Fresh').count(),
        'Fresh': all_results.filter(mn_prediction='Fresh').count(),
        'Not Fresh': all_results.filter(mn_prediction='Not Fresh').count(),
    }

    # Tren 7 hari terakhir (untuk bar chart)
    today = timezone.now().date()
    daily_counts = []
    daily_labels = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        count = all_results.filter(
            uploaded_at__date=day
        ).count()
        daily_counts.append(count)
        daily_labels.append(day.strftime('%d/%m'))

    context = {
        'total': total,
        'most_common_class': most_common_class,
        'most_common_pct': most_common_pct,
        'avg_mn_conf': round(avg_mn_conf * 100, 1),
        'avg_rn_conf': round(avg_rn_conf * 100, 1),
        'distribution': json.dumps(distribution),
        'daily_labels': json.dumps(daily_labels),
        'daily_counts': json.dumps(daily_counts),
        'model_performance': settings.MODEL_PERFORMANCE,
        'badge_icons': {
            'Highly Fresh': '🟢',
            'Fresh': '🟡',
            'Not Fresh': '🔴',
        },
    }
    return render(request, 'dashboard.html', context)


def about(request):
    """Halaman tentang — informasi sistem dan dataset."""
    context = {
        'model_performance': settings.MODEL_PERFORMANCE,
    }
    return render(request, 'about.html', context)


# ============================================================
# Live Camera Views
# ============================================================

def livecam(request):
    """Halaman live camera — deteksi real-time via browser camera."""
    return render(request, 'livecam.html')


def livecam_start(request):
    """Start live camera processor (AI threads)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)

    from .live_camera import live_processor
    live_processor.start()
    return JsonResponse({'status': 'started'})


def livecam_stop(request):
    """Stop live camera processor."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)

    from .live_camera import live_processor
    live_processor.stop()
    return JsonResponse({'status': 'stopped'})


def livecam_frame(request):
    """
    Terima frame dari browser (Thread 1 role).
    Browser mengirim frame sebagai JPEG blob via POST.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)

    frame_file = request.FILES.get('frame')
    if not frame_file:
        return JsonResponse({'error': 'No frame'}, status=400)

    from .live_camera import live_processor
    frame_bytes = frame_file.read()
    live_processor.submit_frame(frame_bytes)

    return JsonResponse({'status': 'ok'})


def livecam_results(request):
    """
    Return latest AI results as JSON.
    Dipanggil oleh browser via polling AJAX.
    """
    from .live_camera import live_processor
    results = live_processor.get_latest_results()

    if results is None:
        return JsonResponse({'results': None})

    return JsonResponse({'results': results})


def livecam_capture(request):
    """
    Capture frame saat ini + hasil AI → simpan ke riwayat.
    Browser mengirim frame dengan bounding box sebagai JPEG.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)

    image_file = request.FILES.get('image')
    if not image_file:
        return JsonResponse({'error': 'No image'}, status=400)

    from .live_camera import live_processor
    results = live_processor.get_latest_results()

    if results is None:
        return JsonResponse({'error': 'No AI results available'}, status=400)

    if not results.get('is_fish_detected', False):
        return JsonResponse({'error': 'Tidak ada ikan terdeteksi'}, status=400)

    # Simpan gambar
    unique_name = f"livecam_{uuid.uuid4().hex}.jpg"
    upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, unique_name)

    with open(file_path, 'wb+') as dest:
        for chunk in image_file.chunks():
            dest.write(chunk)

    # Simpan ke database — langsung saved_to_history=True
    classification = ClassificationResult.objects.create(
        image=f'uploads/{unique_name}',
        mn_prediction=results['mobilenet']['prediction'],
        mn_confidence=results['mobilenet']['confidence'] / 100.0,
        mn_conf_hf=results['mobilenet']['conf_hf'] / 100.0,
        mn_conf_fr=results['mobilenet']['conf_fr'] / 100.0,
        mn_conf_nf=results['mobilenet']['conf_nf'] / 100.0,
        mn_inference_ms=results['mobilenet']['inference_ms'],
        rn_prediction=results['resnet']['prediction'],
        rn_confidence=results['resnet']['confidence'] / 100.0,
        rn_conf_hf=results['resnet']['conf_hf'] / 100.0,
        rn_conf_fr=results['resnet']['conf_fr'] / 100.0,
        rn_conf_nf=results['resnet']['conf_nf'] / 100.0,
        rn_inference_ms=results['resnet']['inference_ms'],
        models_agree=results['models_agree'],
        saved_to_history=True,
    )

    return JsonResponse({
        'success': True,
        'id': classification.pk,
        'image_url': classification.image.url,
        'mn_prediction': results['mobilenet']['prediction'],
        'rn_prediction': results['resnet']['prediction'],
    })
