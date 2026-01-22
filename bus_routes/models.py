from django.db import models
from django.contrib.gis.db import models as gis_models

class BusCompany(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name

    class Meta:
        db_table = 'bus_companies'
        verbose_name_plural = "Bus Companies"

class BusRoute(models.Model):
    id = models.CharField(primary_key=True, max_length=100) # e.g., 'ICARO_D_TRUJILLO_IDA'
    company = models.ForeignKey(BusCompany, on_delete=models.CASCADE, related_name='routes')
    vehicle_color = models.CharField(max_length=20) # e.g., '#FF1212'
    vehicle_identifier = models.CharField(max_length=50) # e.g., 'D'
    vehicle_description = models.CharField(max_length=255)
    polyline = gis_models.LineStringField(srid=4326, null=True, blank=True)

    def __str__(self):
        return self.id

    class Meta:
        db_table = 'bus_routes'
