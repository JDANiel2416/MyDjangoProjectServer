from rest_framework import serializers
from .models import BusRoute

class BusRouteSerializer(serializers.ModelSerializer):
    routeId = serializers.CharField(source='id', read_only=True)
    companyName = serializers.CharField(source='company.name', read_only=True)
    vehicleInfo = serializers.SerializerMethodField()
    polylinePoints = serializers.SerializerMethodField()
    
    class Meta:
        model = BusRoute
        fields = [
            'routeId', 
            'companyName', 
            'vehicleInfo', 
            'polylinePoints'
        ]

    def get_vehicleInfo(self, obj):
        return {
            "color": obj.vehicle_color,
            "identifier": obj.vehicle_identifier,
            "description": obj.vehicle_description
        }
        
    def get_polylinePoints(self, obj):
        if obj.polyline and hasattr(obj.polyline, 'coords'):
            return [{'latitude': lat, 'longitude': lon} for lon, lat in obj.polyline.coords]
        return []