from rest_framework.decorators import api_view
from rest_framework.response import Response
from prediction.models import Prediction, ScholarReport
from scholar_agent.agent import ScholarAgent

@api_view(['POST'])
def scholar_analyze(request):
    prediction_id = request.data.get('prediction_id')
    if not prediction_id:
        return Response({'error': 'prediction_id required'}, status=400)

    try:
        pred = Prediction.objects.get(pk=prediction_id)
    except Prediction.DoesNotExist:
        return Response({'error': 'Prediction not found'}, status=404)

    prediction_data = {
        'predicted_class':    pred.predicted_class,
        'confidence_score':   pred.confidence_score,
        'hippocampus_volume': pred.mri_scan.hippocampus_volume,
        'ventricle_volume':   pred.mri_scan.ventricle_volume,
        'cortical_thickness': pred.mri_scan.cortical_thickness,
        'cognitive_score':    pred.patient.cognitive_score,
        'memory_score':       pred.patient.memory_score,
        'genetic_marker':     pred.patient.genetic_marker,
        'risk_1_year':        pred.risk_1_year,
        'risk_3_year':        pred.risk_3_year,
        'risk_5_year':        pred.risk_5_year,
    }

    agent  = ScholarAgent()
    report = agent.analyze(prediction_data)

    ScholarReport.objects.update_or_create(
        prediction=pred,
        defaults={'report_json': report}
    )

    return Response(report)
