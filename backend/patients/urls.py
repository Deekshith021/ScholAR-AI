from django.urls import path
from . import views

urlpatterns = [
    path('patients/create', views.create_patient),
    path('patients/list', views.list_patients),
    path('patients/<int:pk>', views.get_patient),
]
