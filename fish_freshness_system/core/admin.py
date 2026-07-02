"""
admin.py — Admin registration for ClassificationResult
"""

from django.contrib import admin
from .models import ClassificationResult


@admin.register(ClassificationResult)
class ClassificationResultAdmin(admin.ModelAdmin):
    list_display = [
        'pk', 'uploaded_at', 'mn_prediction', 'mn_confidence_pct',
        'rn_prediction', 'rn_confidence_pct', 'models_agree', 'saved_to_history'
    ]
    list_filter = ['mn_prediction', 'rn_prediction', 'models_agree', 'saved_to_history']
    readonly_fields = [
        'uploaded_at', 'mn_prediction', 'mn_confidence', 'mn_conf_hf',
        'mn_conf_fr', 'mn_conf_nf', 'mn_inference_ms',
        'rn_prediction', 'rn_confidence', 'rn_conf_hf',
        'rn_conf_fr', 'rn_conf_nf', 'rn_inference_ms', 'models_agree'
    ]
    search_fields = ['mn_prediction', 'rn_prediction']
    date_hierarchy = 'uploaded_at'

    def mn_confidence_pct(self, obj):
        return f"{obj.mn_confidence * 100:.1f}%"
    mn_confidence_pct.short_description = 'Confidence MN'

    def rn_confidence_pct(self, obj):
        return f"{obj.rn_confidence * 100:.1f}%"
    rn_confidence_pct.short_description = 'Confidence RN'
