from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import BusRoute
from .serializers import BusRouteSerializer
from rest_framework.permissions import AllowAny
from django.contrib.gis.geos import Point
from django.contrib.gis.db.models.functions import Distance
from .route_calculator import RouteCalculator 

class BusRoutesListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        routes = BusRoute.objects.select_related('company').all()
        serializer = BusRouteSerializer(routes, many=True)
        response_data = {
            'busRoutes': serializer.data
        }
        return Response(response_data, status=status.HTTP_200_OK)
    
class CalculateJourneyView(APIView):
    permission_classes = [AllowAny] # O IsAuthenticated si quieres que solo usuarios logueados la usen

    def post(self, request, *args, **kwargs):
        origin_lat = request.data.get('origin_lat')
        origin_lng = request.data.get('origin_lng')
        dest_lat = request.data.get('destination_lat')
        dest_lng = request.data.get('destination_lng')

        if not all([origin_lat, origin_lng, dest_lat, dest_lng]):
            return Response(
                {"error": "Faltan coordenadas de origen o destino."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            origin_point = Point(float(origin_lng), float(origin_lat), srid=4326)
            destination_point = Point(float(dest_lng), float(dest_lat), srid=4326)
        except (ValueError, TypeError):
            return Response(
                {"error": "Coordenadas inválidas."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Instanciamos nuestro nuevo servicio de cálculo
        calculator = RouteCalculator(origin_point, destination_point)
        best_journey_data = calculator.find_optimal_journey()

        # --- ¡LÓGICA CORREGIDA PARA EVITAR EL 404! ---
        if not best_journey_data:
            # Si el calculador no encontró NADA, devolvemos una respuesta exitosa pero vacía.
            empty_response = {
                "journeys": [],
                "walk_only_journey": None
            }
            return Response(empty_response, status=status.HTTP_200_OK)

        # Si encontró algo, lo devolvemos.
        return Response(best_journey_data, status=status.HTTP_200_OK)
    
    
