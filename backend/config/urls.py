from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('authentication.urls')),
    path('api/', include('patients.urls')),
    path('api/', include('mri.urls')),
    path('api/', include('prediction.urls')),
    path('api/', include('scholar.urls')),
    path('api/', include('reports.urls')),
    path('', TemplateView.as_view(template_name='index.html'), name='home'),
    path('dashboard/', TemplateView.as_view(template_name='dashboard.html')),
    path('patient/', TemplateView.as_view(template_name='patient.html')),
    path('results/', TemplateView.as_view(template_name='results.html')),
    path('history/', TemplateView.as_view(template_name='history.html')),
    path('metrics/', TemplateView.as_view(template_name='metrics.html')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
