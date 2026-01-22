from rest_framework import serializers
from .models import SearchHistory

class SearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchHistory
        fields = [
            'id', 
            'user', # Mantenemos user para la respuesta, pero será de solo lectura
            'origin_address', 
            'origin_lat', 
            'origin_lng',
            'destination_address', 
            'destination_lat', 
            'destination_lng', 
            'created_at'
        ]
        # --- CAMBIO CLAVE ---
        # Añadimos 'id' a los campos de solo lectura.
        # Esto le indica al serializer que no espere 'id' en la data de un POST.
        read_only_fields = ['id', 'user', 'created_at']