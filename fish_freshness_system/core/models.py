"""
models.py — ClassificationResult model sesuai PRD Section 9
"""

from django.db import models


class ClassificationResult(models.Model):
    """
    Menyimpan hasil klasifikasi dari kedua model (MobileNetV3 & ResNet50).
    Schema sesuai PRD Section 9.
    """

    # Foto ikan yang diupload
    image = models.ImageField(upload_to='uploads/')

    # Waktu upload
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # --- Hasil MobileNetV3 ---
    mn_prediction = models.CharField(max_length=20, verbose_name='Prediksi MobileNetV3')
    mn_confidence = models.FloatField(verbose_name='Confidence MobileNetV3')
    mn_conf_hf = models.FloatField(verbose_name='Confidence Highly Fresh (MN)')
    mn_conf_fr = models.FloatField(verbose_name='Confidence Fresh (MN)')
    mn_conf_nf = models.FloatField(verbose_name='Confidence Not Fresh (MN)')
    mn_inference_ms = models.FloatField(verbose_name='Waktu Inferensi MobileNetV3 (ms)')

    # --- Hasil ResNet50 ---
    rn_prediction = models.CharField(max_length=20, verbose_name='Prediksi ResNet50')
    rn_confidence = models.FloatField(verbose_name='Confidence ResNet50')
    rn_conf_hf = models.FloatField(verbose_name='Confidence Highly Fresh (RN)')
    rn_conf_fr = models.FloatField(verbose_name='Confidence Fresh (RN)')
    rn_conf_nf = models.FloatField(verbose_name='Confidence Not Fresh (RN)')
    rn_inference_ms = models.FloatField(verbose_name='Waktu Inferensi ResNet50 (ms)')

    # Kesepakatan model
    models_agree = models.BooleanField(verbose_name='Model Sepakat')

    # Flag apakah sudah disimpan ke riwayat oleh user
    saved_to_history = models.BooleanField(default=False, verbose_name='Disimpan ke Riwayat')

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'Hasil Klasifikasi'
        verbose_name_plural = 'Hasil Klasifikasi'

    def __str__(self):
        return f"Klasifikasi #{self.pk} — MN:{self.mn_prediction} | RN:{self.rn_prediction} ({self.uploaded_at:%d/%m/%Y %H:%M})"

    @property
    def mn_confidence_pct(self):
        return round(self.mn_confidence * 100, 1)

    @property
    def rn_confidence_pct(self):
        return round(self.rn_confidence * 100, 1)

    @property
    def mn_conf_hf_pct(self):
        return round(self.mn_conf_hf * 100, 1)

    @property
    def mn_conf_fr_pct(self):
        return round(self.mn_conf_fr * 100, 1)

    @property
    def mn_conf_nf_pct(self):
        return round(self.mn_conf_nf * 100, 1)

    @property
    def rn_conf_hf_pct(self):
        return round(self.rn_conf_hf * 100, 1)

    @property
    def rn_conf_fr_pct(self):
        return round(self.rn_conf_fr * 100, 1)

    @property
    def rn_conf_nf_pct(self):
        return round(self.rn_conf_nf * 100, 1)

    @property
    def agreement_label(self):
        return "Sepakat" if self.models_agree else "Berbeda"
