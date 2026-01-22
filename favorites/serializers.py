from rest_framework import serializers
from .models import FavoriteRoute

class FavoriteRouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = FavoriteRoute
        fields = '__all__'
        read_only_fields = ['id', 'user', 'created_at']