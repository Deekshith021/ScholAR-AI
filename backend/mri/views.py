from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import MRIScan
from patients.models import Patient

@api_view(['POST'])
def upload_mri(request):
    patient_id = request.data.get('patient_id')
    file = request.FILES.get('mri_file')

    if not file:
        return Response({'error': 'No file uploaded'}, status=400)
    if not (file.name.endswith('.nii') or file.name.endswith('.nii.gz')):
        return Response({'error': 'Only .nii and .nii.gz files accepted'}, status=400)

    try:
        patient = Patient.objects.get(pk=patient_id, created_by=request.user)
    except Patient.DoesNotExist:
        return Response({'error': 'Patient not found'}, status=404)

    scan = MRIScan.objects.create(patient=patient, file=file, status='uploaded')
    return Response({'scan_id': scan.id, 'status': scan.status}, status=201)
