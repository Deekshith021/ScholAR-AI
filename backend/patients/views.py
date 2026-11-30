from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Patient

@api_view(['POST'])
def create_patient(request):
    data = request.data
    patient = Patient.objects.create(
        name=data['name'],
        age=data['age'],
        gender=data['gender'],
        education_level=data['education_level'],
        cognitive_score=float(data['cognitive_score']),
        memory_score=float(data['memory_score']),
        genetic_marker=data['genetic_marker'],
        created_by=request.user,
    )
    return Response({'id': patient.id, 'name': patient.name}, status=201)

@api_view(['GET'])
def list_patients(request):
    patients = Patient.objects.filter(created_by=request.user).values(
        'id', 'name', 'age', 'gender', 'cognitive_score', 'memory_score',
        'genetic_marker', 'created_at'
    )
    return Response(list(patients))

@api_view(['GET'])
def get_patient(request, pk):
    try:
        p = Patient.objects.get(pk=pk, created_by=request.user)
        return Response({
            'id': p.id, 'name': p.name, 'age': p.age, 'gender': p.gender,
            'education_level': p.education_level, 'cognitive_score': p.cognitive_score,
            'memory_score': p.memory_score, 'genetic_marker': p.genetic_marker,
        })
    except Patient.DoesNotExist:
        return Response({'error': 'Not found'}, status=404)
