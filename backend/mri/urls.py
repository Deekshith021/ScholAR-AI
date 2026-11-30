from django.urls import path
from . import views

urlpatterns = [
    path('mri/upload', views.upload_mri),
]
