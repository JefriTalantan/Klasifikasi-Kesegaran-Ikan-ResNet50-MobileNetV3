"""
urls.py — URL routing untuk core app SiKesik
"""

from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('classify/', views.classify, name='classify'),
    path('result/<int:pk>/', views.result, name='result'),
    path('save/<int:pk>/', views.save_to_history, name='save_to_history'),
    path('history/', views.history, name='history'),
    path('history/<int:pk>/', views.history_detail, name='history_detail'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('about/', views.about, name='about'),
]
