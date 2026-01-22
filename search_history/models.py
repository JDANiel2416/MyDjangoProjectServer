from django.db import models
from users.models import User
from bus_routes.models import BusRoute

class SearchHistory(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='search_history')
    
    origin_address = models.CharField(max_length=255)
    
    origin_lat = models.FloatField()
    origin_lng = models.FloatField()

    destination_address = models.CharField(max_length=255)
    
    destination_lat = models.FloatField()
    destination_lng = models.FloatField()

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Search by {self.user.email} from {self.origin_address} to {self.destination_address}"

    class Meta:
        db_table = 'search_history'
        ordering = ['-created_at']