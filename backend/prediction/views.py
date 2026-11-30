import torch
import os
import sys
import traceback
import warnings
warnings.filterwarnings('ignore', category=UserWarning)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from rest_framework.decorators import api_view
from rest_framework.response import Response
from mri.models import MRIScan
from .models import Prediction
from .model_loader import predict_from_clinical, get_evaluation_metrics

DEVICE = torch.device('cpu')

@api_view(['POST'])
def predict(request):
    scan_id = request.data.get('scan_id')
    if not scan_id:
        return Response({'error': 'scan_id is required'}, status=400)

    try:
        scan    = MRIScan.objects.get(pk=scan_id)
        patient = scan.patient
    except MRIScan.DoesNotExist:
        return Response({'error': 'Scan not found'}, status=404)

    scan.status = 'processing'
    scan.save()

    try:
        # ── 1. Preprocess MRI to get brain metrics ─────────────────
        from preprocessing.mri_pipeline import MRIPreprocessor
        from ai_models.unet import UNet3D

        preprocessor = MRIPreprocessor()
        mri_tensor   = preprocessor.process(scan.file.path).to(DEVICE)

        unet = UNet3D().to(DEVICE).eval()
        hipp_vol, vent_vol, cortical_thick = unet.extract_metrics(mri_tensor)

        brain_metrics = {
            'hippocampus_vol':    hipp_vol,
            'ventricle_vol':      vent_vol,
            'cortical_thickness': cortical_thick,
        }

        # ── 2. Use trained model for accurate prediction ────────────
        result = predict_from_clinical(patient, brain_metrics)

        predicted_class = result['predicted_class']
        confidence      = result['confidence_score']
        probs           = result['probabilities']

        # ── 3. Progression risk (rule-based from trained probs) ─────
        ad_prob  = probs['AD']
        mci_prob = probs['MCI']
        risk_1yr = round(ad_prob * 0.6 + mci_prob * 0.3, 4)
        risk_3yr = round(ad_prob * 0.8 + mci_prob * 0.5, 4)
        risk_5yr = round(min(ad_prob * 1.0 + mci_prob * 0.7, 0.99), 4)

        # ── 4. Grad-CAM heatmap ────────────────────────────────────
        heatmap_rel = ''
        try:
            from ai_models.resnet3d import ResNet3D
            from ai_models.gradcam  import GradCAM3D

            resnet        = ResNet3D().to(DEVICE).eval()
            predicted_idx = ['CN','MCI','AD'].index(predicted_class)
            gradcam       = GradCAM3D(resnet, resnet.layer4[-1])
            cam           = gradcam.generate(mri_tensor, target_class=predicted_idx)
            heatmap_rel   = f'heatmaps/heatmap_scan_{scan_id}.png'
            heatmap_abs   = os.path.join(BASE_DIR, 'media', heatmap_rel)
            os.makedirs(os.path.dirname(heatmap_abs), exist_ok=True)
            gradcam.save_heatmap_slice(cam, heatmap_abs)
        except Exception as cam_err:
            print(f'Grad-CAM skipped: {cam_err}')

        # ── 5. Save metrics to scan ────────────────────────────────
        scan.hippocampus_volume  = hipp_vol
        scan.ventricle_volume    = vent_vol
        scan.cortical_thickness  = cortical_thick
        scan.status = 'processed'
        scan.save()

        # ── 6. Save prediction ─────────────────────────────────────
        pred = Prediction.objects.create(
            patient          = patient,
            mri_scan         = scan,
            predicted_class  = predicted_class,
            confidence_score = confidence,
            cn_probability   = probs['CN'],
            mci_probability  = probs['MCI'],
            ad_probability   = probs['AD'],
            risk_1_year      = risk_1yr,
            risk_3_year      = risk_3yr,
            risk_5_year      = risk_5yr,
            heatmap_path     = heatmap_rel,
        )

        return Response({
            'prediction_id':    pred.id,
            'predicted_class':  predicted_class,
            'confidence_score': confidence,
            'probabilities':    probs,
            'brain_metrics': {
                'hippocampus_volume':  round(hipp_vol,        4),
                'ventricle_volume':    round(vent_vol,         4),
                'cortical_thickness':  round(cortical_thick,   4),
            },
            'progression_risk': {
                '1_year': risk_1yr,
                '3_year': risk_3yr,
                '5_year': risk_5yr,
            },
            'heatmap_url': f'/media/{heatmap_rel}' if heatmap_rel else '',
        })

    except Exception as e:
        scan.status = 'failed'
        scan.save()
        err = traceback.format_exc()
        print('PREDICTION ERROR:\n', err)
        return Response({'error': str(e), 'detail': err}, status=500)


@api_view(['GET'])
def get_metrics(request):
    """Returns model evaluation metrics for the dashboard."""
    metrics = get_evaluation_metrics()
    if not metrics:
        return Response({'error': 'Run evaluate_model.py first'}, status=404)
    return Response(metrics)


@api_view(['GET'])
def get_patient_history(request, patient_id):
    """Returns all predictions for a patient."""
    preds = Prediction.objects.filter(
        patient_id=patient_id,
        patient__created_by=request.user
    ).order_by('-created_at')

    data = []
    for p in preds:
        data.append({
            'id':               p.id,
            'predicted_class':  p.predicted_class,
            'confidence_score': p.confidence_score,
            'cn_probability':   p.cn_probability,
            'mci_probability':  p.mci_probability,
            'ad_probability':   p.ad_probability,
            'risk_1_year':      p.risk_1_year,
            'risk_3_year':      p.risk_3_year,
            'risk_5_year':      p.risk_5_year,
            'heatmap_path':     p.heatmap_path,
            'created_at':       p.created_at.isoformat(),
            'hippocampus_volume':  p.mri_scan.hippocampus_volume,
            'ventricle_volume':    p.mri_scan.ventricle_volume,
            'cortical_thickness':  p.mri_scan.cortical_thickness,
        })
    return Response(data)
