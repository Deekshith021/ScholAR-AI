from django.db import models
from patients.models import Patient

class MRIScan(models.Model):
    STATUS_CHOICES = [
        ('uploaded', 'Uploaded'),
        ('processing', 'Processing'),
        ('processed', 'Processed'),
        ('failed', 'Failed'),
    ]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='mri_scans')
    file = models.FileField(upload_to='mri_scans/')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='uploaded')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    # Segmentation outputs
    hippocampus_volume = models.FloatField(null=True, blank=True)
    ventricle_volume = models.FloatField(null=True, blank=True)
    cortical_thickness = models.FloatField(null=True, blank=True)

    class Meta:
        db_table = 'mri_scans'