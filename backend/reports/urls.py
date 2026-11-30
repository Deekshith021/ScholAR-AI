from django.urls import path
from . import views

urlpatterns = [
    path('patients/<int:patient_id>/report', views.generate_pdf_report),
]
