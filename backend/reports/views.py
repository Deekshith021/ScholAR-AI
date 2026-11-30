import os
import io
import json
from datetime import datetime
from django.http import HttpResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from patients.models import Patient
from prediction.models import Prediction

# ── Color palette ─────────────────────────────────────────────────────────────
BLUE    = colors.HexColor('#2563eb')
PURPLE  = colors.HexColor('#7c3aed')
GREEN   = colors.HexColor('#16a34a')
AMBER   = colors.HexColor('#d97706')
RED     = colors.HexColor('#dc2626')
GRAY    = colors.HexColor('#64748b')
LIGHT   = colors.HexColor('#f8fafc')
BORDER  = colors.HexColor('#e2e8f0')

CLASS_COLORS = {'CN': GREEN, 'MCI': AMBER, 'AD': RED}

@api_view(['GET'])
def generate_pdf_report(request, patient_id):
    try:
        patient = Patient.objects.get(pk=patient_id, created_by=request.user)
    except Patient.DoesNotExist:
        return Response({'error': 'Patient not found'}, status=404)

    predictions = Prediction.objects.filter(
        patient=patient
    ).order_by('-created_at')

    if not predictions.exists():
        return Response({'error': 'No predictions found for this patient'}, status=404)

    latest = predictions.first()

    # ── Build PDF ─────────────────────────────────────────────────
    buffer = io.BytesIO()
    doc    = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm,   bottomMargin=2*cm,
    )

    styles  = getSampleStyleSheet()
    story   = []

    # ── Header ────────────────────────────────────────────────────
    header_style = ParagraphStyle(
        'Header',
        fontSize=22, fontName='Helvetica-Bold',
        textColor=BLUE, alignment=TA_CENTER, spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        'Sub',
        fontSize=11, fontName='Helvetica',
        textColor=GRAY, alignment=TA_CENTER, spaceAfter=2,
    )
    story.append(Paragraph('NeuroScan AI', header_style))
    story.append(Paragraph('Alzheimer Detection Platform — Clinical Report', sub_style))
    story.append(Paragraph(f'Generated: {datetime.now().strftime("%d %B %Y, %H:%M")}', sub_style))
    story.append(HRFlowable(width='100%', thickness=2, color=BLUE, spaceAfter=16))

    # ── Section title helper ───────────────────────────────────────
    def section(text):
        return Paragraph(text, ParagraphStyle(
            'Sec', fontSize=13, fontName='Helvetica-Bold',
            textColor=BLUE, spaceBefore=14, spaceAfter=6,
        ))

    def body(text):
        return Paragraph(text, ParagraphStyle(
            'Body', fontSize=10, fontName='Helvetica',
            textColor=colors.black, leading=16,
        ))

    # ── Patient Info ──────────────────────────────────────────────
    story.append(section('1. Patient Information'))

    gender_map  = {'M': 'Male', 'F': 'Female', 'O': 'Other'}
    edu_map     = {'primary': 'Primary', 'secondary': 'Secondary',
                   'graduate': 'Graduate', 'postgraduate': 'Postgraduate'}
    genetic_map = {
        'APOE4_negative':     'APOE4 Negative',
        'APOE4_heterozygous': 'APOE4 Heterozygous',
        'APOE4_homozygous':   'APOE4 Homozygous',
    }

    pat_data = [
        ['Field', 'Value'],
        ['Name',           patient.name],
        ['Age',            str(patient.age) + ' years'],
        ['Gender',         gender_map.get(patient.gender, patient.gender)],
        ['Education',      edu_map.get(patient.education_level, patient.education_level)],
        ['Cognitive Score (MMSE)', f'{patient.cognitive_score} / 30'],
        ['Memory Score',   f'{patient.memory_score} / 100'],
        ['Genetic Marker', genetic_map.get(patient.genetic_marker, patient.genetic_marker)],
        ['Registered',     patient.created_at.strftime('%d %b %Y') if patient.created_at else '—'],
    ]

    pat_table = Table(pat_data, colWidths=[6*cm, 11*cm])
    pat_table.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,0), BLUE),
        ('TEXTCOLOR',   (0,0), (-1,0), colors.white),
        ('FONTNAME',    (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',    (0,0), (-1,-1), 10),
        ('BACKGROUND',  (0,1), (-1,-1), LIGHT),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, LIGHT]),
        ('GRID',        (0,0), (-1,-1), 0.5, BORDER),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING',(0,0), (-1,-1), 10),
        ('TOPPADDING',  (0,0), (-1,-1), 7),
        ('BOTTOMPADDING',(0,0), (-1,-1), 7),
        ('FONTNAME',    (0,1), (0,-1), 'Helvetica-Bold'),
    ]))
    story.append(pat_table)

    # ── Latest Prediction ─────────────────────────────────────────
    story.append(section('2. Latest AI Prediction'))

    cls_color = CLASS_COLORS.get(latest.predicted_class, GRAY)
    cls_labels = {'CN': 'Cognitively Normal', 'MCI': 'Mild Cognitive Impairment', 'AD': "Alzheimer's Disease"}

    pred_data = [
        ['Metric', 'Value'],
        ['Predicted Class',  f'{latest.predicted_class} — {cls_labels.get(latest.predicted_class, "")}'],
        ['Confidence Score', f'{latest.confidence_score*100:.1f}%'],
        ['CN Probability',   f'{latest.cn_probability*100:.1f}%'],
        ['MCI Probability',  f'{latest.mci_probability*100:.1f}%'],
        ['AD Probability',   f'{latest.ad_probability*100:.1f}%'],
        ['Analysis Date',    latest.created_at.strftime('%d %b %Y, %H:%M')],
    ]

    pred_table = Table(pred_data, colWidths=[6*cm, 11*cm])
    pred_table.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,0), PURPLE),
        ('TEXTCOLOR',   (0,0), (-1,0), colors.white),
        ('FONTNAME',    (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',    (0,0), (-1,-1), 10),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, LIGHT]),
        ('GRID',        (0,0), (-1,-1), 0.5, BORDER),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING',(0,0), (-1,-1), 10),
        ('TOPPADDING',  (0,0), (-1,-1), 7),
        ('BOTTOMPADDING',(0,0), (-1,-1), 7),
        ('FONTNAME',    (0,1), (0,-1), 'Helvetica-Bold'),
        ('TEXTCOLOR',   (1,1), (1,1), cls_color),
        ('FONTNAME',    (1,1), (1,1), 'Helvetica-Bold'),
        ('FONTSIZE',    (1,1), (1,1), 11),
    ]))
    story.append(pred_table)

    # ── Brain Metrics ─────────────────────────────────────────────
    story.append(section('3. MRI Brain Segmentation Metrics'))

    scan = latest.mri_scan
    brain_data = [
        ['Metric', 'Value', 'Reference Range', 'Status'],
        ['Hippocampus Volume',
         f'{scan.hippocampus_volume:.2f} cm³' if scan.hippocampus_volume else '—',
         '6.5 – 8.0 cm³',
         'Normal' if scan.hippocampus_volume and scan.hippocampus_volume >= 6.0 else 'Reduced'],
        ['Ventricle Volume',
         f'{scan.ventricle_volume:.2f} cm³' if scan.ventricle_volume else '—',
         '15 – 25 cm³',
         'Normal' if scan.ventricle_volume and scan.ventricle_volume <= 28 else 'Enlarged'],
        ['Cortical Thickness',
         f'{scan.cortical_thickness:.2f} mm' if scan.cortical_thickness else '—',
         '4.2 – 5.2 mm',
         'Normal' if scan.cortical_thickness and scan.cortical_thickness >= 4.0 else 'Thinned'],
    ]

    brain_table = Table(brain_data, colWidths=[5*cm, 4*cm, 4*cm, 4*cm])
    brain_table.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,0), colors.HexColor('#0891b2')),
        ('TEXTCOLOR',   (0,0), (-1,0), colors.white),
        ('FONTNAME',    (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',    (0,0), (-1,-1), 10),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, LIGHT]),
        ('GRID',        (0,0), (-1,-1), 0.5, BORDER),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING',  (0,0), (-1,-1), 7),
        ('BOTTOMPADDING',(0,0), (-1,-1), 7),
        ('FONTNAME',    (0,1), (0,-1), 'Helvetica-Bold'),
    ]))
    story.append(brain_table)

    # ── Progression Risk ──────────────────────────────────────────
    story.append(section('4. Progression Risk Assessment'))

    risk_data = [
        ['Time Period', 'Risk Level', 'Percentage'],
        ['1-Year Risk',  risk_label(latest.risk_1_year), f'{latest.risk_1_year*100:.1f}%'],
        ['3-Year Risk',  risk_label(latest.risk_3_year), f'{latest.risk_3_year*100:.1f}%'],
        ['5-Year Risk',  risk_label(latest.risk_5_year), f'{latest.risk_5_year*100:.1f}%'],
    ]

    risk_table = Table(risk_data, colWidths=[5*cm, 5*cm, 7*cm])
    risk_table.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,0), colors.HexColor('#854d0e')),
        ('TEXTCOLOR',   (0,0), (-1,0), colors.white),
        ('FONTNAME',    (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',    (0,0), (-1,-1), 10),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, LIGHT]),
        ('GRID',        (0,0), (-1,-1), 0.5, BORDER),
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING',  (0,0), (-1,-1), 7),
        ('BOTTOMPADDING',(0,0), (-1,-1), 7),
    ]))
    story.append(risk_table)

    # ── Heatmap ───────────────────────────────────────────────────
    if latest.heatmap_path:
        heatmap_abs = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'media', latest.heatmap_path
        )
        if os.path.exists(heatmap_abs):
            story.append(section('5. Grad-CAM Explainability Heatmap'))
            story.append(body(
                'The heatmap below highlights brain regions most influential '
                'in the AI classification decision.'
            ))
            story.append(Spacer(1, 8))
            story.append(Image(heatmap_abs, width=8*cm, height=8*cm))

    # ── Prediction History ────────────────────────────────────────
    if predictions.count() > 1:
        story.append(section('6. Prediction History'))
        hist_data = [['Date', 'Class', 'Confidence', 'AD Risk (1yr)']]
        for p in predictions[:10]:
            hist_data.append([
                p.created_at.strftime('%d %b %Y'),
                p.predicted_class,
                f'{p.confidence_score*100:.1f}%',
                f'{p.risk_1_year*100:.1f}%',
            ])
        hist_table = Table(hist_data, colWidths=[4.5*cm, 3*cm, 4.5*cm, 5*cm])
        hist_table.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,0), GRAY),
            ('TEXTCOLOR',   (0,0), (-1,0), colors.white),
            ('FONTNAME',    (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',    (0,0), (-1,-1), 9),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, LIGHT]),
            ('GRID',        (0,0), (-1,-1), 0.5, BORDER),
            ('LEFTPADDING', (0,0), (-1,-1), 10),
            ('TOPPADDING',  (0,0), (-1,-1), 6),
            ('BOTTOMPADDING',(0,0), (-1,-1), 6),
        ]))
        story.append(hist_table)

    # ── Disclaimer ────────────────────────────────────────────────
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width='100%', thickness=1, color=BORDER))
    story.append(Paragraph(
        '<font size="8" color="grey">DISCLAIMER: This report is generated by an AI system for '
        'research and clinical support purposes only. It does not constitute a medical diagnosis. '
        'All findings must be interpreted by a qualified neurologist or physician. '
        'NeuroScan AI — Confidential Clinical Document.</font>',
        ParagraphStyle('Disc', alignment=TA_CENTER, spaceBefore=8)
    ))

    doc.build(story)
    buffer.seek(0)

    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="neuroscan_report_{patient.name.replace(" ","_")}_{datetime.now().strftime("%Y%m%d")}.pdf"'
    )
    return response

def risk_label(risk):
    if risk > 0.6:   return 'HIGH'
    if risk > 0.35:  return 'MODERATE'
    return 'LOW'
