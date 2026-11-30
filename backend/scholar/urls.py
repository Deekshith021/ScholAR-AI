from django.urls import path
from . import views

urlpatterns = [
    path('scholar/analyze', views.scholar_analyze),
]
