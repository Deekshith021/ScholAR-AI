from django.db import models
from django.conf import settings

class Patient(models.Model):
    GENDER_CHOICES = [('M', 'Male'), ('F', 'Female'), ('O', 'Other')]
    EDUCATION_CHOICES = [
        ('primary', 'Primary'), ('secondary', 'Secondary'),
        ('graduate', 'Graduate'), ('postgraduate', 'Postgraduate'),
    ]
    GENETIC_CHOICES = [
        ('APOE4_negative', 'APOE4 Negative'),
        ('APOE4_heterozygous', 'APOE4 Heterozygous'),
        ('APOE4_homozygous', 'APOE4 Homozygous'),
    ]

    name = models.CharField(max_length=200)
    age = models.IntegerField()
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    education_level = models.CharField(max_length=20, choices=EDUCATION_CHOICES)
    cognitive_score = models.FloatField(help_text='MMSE score 0-30')
    memory_score = models.FloatField(help_text='Memory test score 0-100')
    genetic_marker = models.CharField(max_length=30, choices=GENETIC_CHOICES)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'patients'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} (age {self.age})"