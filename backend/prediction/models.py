from django.db import models
from mri.models import MRIScan
from patients.models import Patient

class Prediction(models.Model):
    CLASS_CHOICES = [('CN', 'Cognitively Normal'), ('MCI', 'Mild Cognitive Impairment'), ('AD', 'Alzheimer\'s Disease')]

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='predictions')
    mri_scan = models.ForeignKey(MRIScan, on_delete=models.CASCADE, related_name='predictions')
    predicted_class = models.CharField(max_length=3, choices=CLASS_CHOICES)
    confidence_score = models.FloatField()
    cn_probability = models.FloatField()
    mci_probability = models.FloatField()
    ad_probability = models.FloatField()
    risk_1_year = models.FloatField()
    risk_3_year = models.FloatField()
    risk_5_year = models.FloatField()
    heatmap_path = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'predictions'

class ScholarReport(models.Model):
    prediction = models.OneToOneField(Prediction, on_delete=models.CASCADE, related_name='scholar_report')
    report_json = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'scholar_reports'