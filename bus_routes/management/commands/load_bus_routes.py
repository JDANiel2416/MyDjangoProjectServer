import json
from django.core.management.base import BaseCommand
from django.contrib.gis.geos import LineString
from bus_routes.models import BusRoute, BusCompany
from django.db import transaction

class Command(BaseCommand):
    help = 'Carga las rutas de buses desde un archivo JSON a la base de datos'

    def add_arguments(self, parser):
        parser.add_argument('json_file', type=str, help='El path al archivo JSON con los datos de las rutas')

    @transaction.atomic
    def handle(self, *args, **kwargs):
        json_file_path = kwargs['json_file']
        self.stdout.write(self.style.SUCCESS(f'Iniciando carga desde {json_file_path}'))

        try:
            with open(json_file_path, 'r', encoding='utf-8') as f:
                data_object = json.load(f)
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'Error: El archivo {json_file_path} no fue encontrado.'))
            return
        except json.JSONDecodeError as e:
            self.stdout.write(self.style.ERROR(f'Error: El archivo {json_file_path} no es un JSON válido. Detalle: {e}'))
            return

        try:
            routes_list = data_object['busRoutes']
        except (KeyError, TypeError):
            self.stdout.write(self.style.ERROR('Error: El JSON debe ser un objeto que contenga una clave "busRoutes" con la lista de rutas.'))
            return

        if not isinstance(routes_list, list):
            self.stdout.write(self.style.ERROR('Error: La clave "busRoutes" no contiene una lista.'))
            return

        BusRoute.objects.all().delete()
        self.stdout.write(self.style.WARNING('Rutas de buses existentes eliminadas.'))

        for route_data in routes_list:
            if not isinstance(route_data, dict):
                self.stdout.write(self.style.WARNING(f'Elemento omitido, no es un diccionario: {route_data}'))
                continue

            company_name = route_data.get('companyName')
            if not company_name:
                self.stdout.write(self.style.WARNING(f'Ruta sin companyName, omitiendo: {route_data.get("routeId")}'))
                continue
            
            company, created = BusCompany.objects.get_or_create(name=company_name)
            if created:
                self.stdout.write(f'  -> Compañía creada: {company_name}')

            points = route_data.get('polylinePoints', [])
            if len(points) < 2:
                self.stdout.write(self.style.ERROR(f'  -> Ruta {route_data["routeId"]} tiene menos de 2 puntos. Omitiendo.'))
                continue
            
            try:
                line_coords = [(p['longitude'], p['latitude']) for p in points]
                line_string = LineString(line_coords, srid=4326)
            except (KeyError, TypeError):
                self.stdout.write(self.style.ERROR(f'  -> Error en el formato de polylinePoints para la ruta {route_data["routeId"]}. Omitiendo.'))
                continue

            vehicle_info = route_data.get('vehicleInfo', {})
            BusRoute.objects.create(
                id=route_data['routeId'],
                company=company,
                vehicle_color=vehicle_info.get('color', ''),
                vehicle_identifier=vehicle_info.get('identifier', ''),
                vehicle_description=vehicle_info.get('description', ''),
                polyline=line_string
            )
            self.stdout.write(f'  -> Ruta creada: {route_data["routeId"]}')

        self.stdout.write(self.style.SUCCESS('\n¡Carga de rutas completada exitosamente!'))