from django.db import models
from users.models import User

class FavoriteRoute(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorite_routes')
    
    origin_address = models.CharField(max_length=255)
    origin_lat = models.FloatField()
    origin_lng = models.FloatField()

    destination_address = models.CharField(max_length=255)
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()
    
    # Un campo opcional para darle un nombre personalizado, ej: "Casa al Trabajo"
    nickname = models.CharField(max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Favorite for {self.user.email}: {self.origin_address} -> {self.destination_address}"

    class Meta:
        db_table = 'favorite_routes'
        ordering = ['-created_at']
        # Evitar duplicados exactos para el mismo usuario
        unique_together = ('user', 'origin_lat', 'origin_lng', 'destination_lat', 'destination_lng')
