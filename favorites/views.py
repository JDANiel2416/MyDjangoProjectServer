from rest_framework import generics, permissions, status
from rest_framework.response import Response
from .models import FavoriteRoute
from .serializers import FavoriteRouteSerializer
from rest_framework.exceptions import ValidationError

class FavoriteRouteListCreateView(generics.ListCreateAPIView):
    serializer_class = FavoriteRouteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return FavoriteRoute.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        try:
            serializer.save(user=self.request.user)
        except Exception:
            raise ValidationError({"detail": "Este viaje ya está en tus favoritos."})


class FavoriteRouteDestroyView(generics.DestroyAPIView):
    serializer_class = FavoriteRouteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return FavoriteRoute.objects.filter(user=self.request.user)
# Create your views here.
