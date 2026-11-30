from django.urls import path
from . import views

urlpatterns = [
    path('predict',                        views.predict),
    path('metrics',                        views.get_metrics),
    path('patients/<int:patient_id>/history', views.get_patient_history),
]
