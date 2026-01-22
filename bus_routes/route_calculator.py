import googlemaps
from django.conf import settings
from django.contrib.gis.geos import Point, LineString
from bus_routes.models import BusRoute
from math import radians, cos, sin, asin, sqrt
import time
from django.db.models import Q

gmaps = googlemaps.Client(key=settings.GOOGLE_MAPS_API_KEY)

class RouteCalculator:
    # --- PARÁMETROS Y REGLAS DE CÁLCULO ---
    STRICT_MAX_WALK_METERS = 700
    STRICT_MAX_TRANSFER_WALK_METERS = 500
    FLEXIBLE_MAX_WALK_METERS = 2000
    FLEXIBLE_MAX_TRANSFER_WALK_METERS = 1500
    SUGGEST_WALK_ONLY_IF_LESS_THAN_METERS = 800
    MIN_BUS_RIDE_METERS = 500
    MIN_BUS_RIDE_DURATION_SECONDS = 120
    BUS_AVG_SPEED_MPS = 5.5
    WALK_DURATION_PENALTY_FACTOR = 1.8
    TRANSFER_FIXED_PENALTY_SECONDS = 900
    CANDIDATE_AREA_BUFFER = 0.02

    def __init__(self, origin: Point, destination: Point):
        self.origin = origin
        self.destination = destination
        self.candidate_routes = self._get_candidate_routes()

    def _get_candidate_routes(self):
        origin_buffer = self.origin.buffer(self.CANDIDATE_AREA_BUFFER)
        dest_buffer = self.destination.buffer(self.CANDIDATE_AREA_BUFFER)
        candidate_query = Q(polyline__intersects=origin_buffer) | Q(polyline__intersects=dest_buffer)
        return list(BusRoute.objects.select_related('company').filter(candidate_query))

    def find_optimal_journey(self):
        start_time = time.time()
        walk_only_journey = self._get_walk_only_journey()
        if walk_only_journey and walk_only_journey['segments'][0]['distance'] < self.SUGGEST_WALK_ONLY_IF_LESS_THAN_METERS:
            print(f"Cálculo finalizado en {time.time() - start_time:.2f}s. Se sugiere solo caminar.")
            return {"journeys": [], "walk_only_journey": walk_only_journey}

        print("Iniciando Fase 1: Búsqueda Estricta")
        all_journeys = self._calculate_all_single_bus_journeys(max_walk=self.STRICT_MAX_WALK_METERS)
        all_journeys.extend(self._calculate_all_transfer_journeys(
            max_walk=self.STRICT_MAX_WALK_METERS, 
            max_transfer_walk=self.STRICT_MAX_TRANSFER_WALK_METERS
        ))
        if all_journeys:
            all_journeys.sort(key=lambda x: x['cost'])
            print(f"Cálculo finalizado en {time.time() - start_time:.2f}s. Se encontró ruta en Fase Estricta.")
            return {"journeys": [all_journeys[0]], "walk_only_journey": walk_only_journey}

        print("Fase 1 no encontró nada. Iniciando Fase 2: Búsqueda Flexible")
        all_journeys = self._calculate_all_single_bus_journeys(max_walk=self.FLEXIBLE_MAX_WALK_METERS)
        all_journeys.extend(self._calculate_all_transfer_journeys(
            max_walk=self.FLEXIBLE_MAX_WALK_METERS, 
            max_transfer_walk=self.FLEXIBLE_MAX_TRANSFER_WALK_METERS
        ))
        if not all_journeys:
            print(f"Cálculo finalizado en {time.time() - start_time:.2f}s. No se encontraron rutas de bus.")
            return {"journeys": [], "walk_only_journey": walk_only_journey}

        all_journeys.sort(key=lambda x: x['cost'])
        print(f"Cálculo finalizado en {time.time() - start_time:.2f}s. Se encontró ruta en Fase Flexible.")
        return {"journeys": [all_journeys[0]], "walk_only_journey": walk_only_journey}

    def _get_walk_only_journey(self):
        walk_details = self._get_walking_route_details(self.origin, self.destination)
        if not walk_details: return None
        segments = [{'type': 'WALK_FINAL', **walk_details}]
        self._force_visual_connection_walk_only(segments)
        return {"cost": self._calculate_journey_cost(segments), "segments": segments}

    def _calculate_all_single_bus_journeys(self, max_walk: int):
        journeys = []
        for route in self.candidate_routes:
            walk_to_data, boarding_point = self._find_best_connection_point(self.origin, route.polyline)
            if not walk_to_data or walk_to_data['distance'] > max_walk: continue
            walk_from_data, alighting_point = self._find_best_connection_point(self.destination, route.polyline)
            if not walk_from_data or walk_from_data['distance'] > max_walk: continue

            origin_proj, dest_proj = route.polyline.project(boarding_point), route.polyline.project(alighting_point)
            if origin_proj >= dest_proj: continue

            bus_ls = self._extract_sub_polyline(route.polyline, origin_proj, dest_proj)
            if bus_ls.num_points < 2: continue

            bus_dist = self._calculate_linestring_distance_meters(bus_ls)
            bus_dur = bus_dist / self.BUS_AVG_SPEED_MPS
            if bus_dist < self.MIN_BUS_RIDE_METERS or bus_dur < self.MIN_BUS_RIDE_DURATION_SECONDS: continue

            bus_pts = self._geos_to_dicts(bus_ls)
            self._force_visual_connection(self.origin, walk_to_data, bus_pts, self.destination, walk_from_data)
            segments = [{'type': 'WALK_INITIAL', **walk_to_data}, {'type': 'BUS_RIDE', 'points': bus_pts, 'distance': bus_dist, 'duration': bus_dur, 'busInfo': self._get_bus_info(route)}, {'type': 'WALK_FINAL', **walk_from_data}]
            journeys.append({"cost": self._calculate_journey_cost(segments), "segments": segments})
        return journeys

    def _calculate_all_transfer_journeys(self, max_walk: int, max_transfer_walk: int):
        journeys = []
        for r1 in self.candidate_routes:
            for r2 in self.candidate_routes:
                if r1.id == r2.id: continue

                walk_to_data, boarding_r1 = self._find_best_connection_point(self.origin, r1.polyline)
                if not walk_to_data or walk_to_data['distance'] > max_walk: continue
                
                walk_from_data, alighting_r2 = self._find_best_connection_point(self.destination, r2.polyline)
                if not walk_from_data or walk_from_data['distance'] > max_walk: continue
                
                alighting_r1, boarding_r2 = self._get_optimal_transfer_points(r1.polyline, r2.polyline, boarding_r1)
                if not alighting_r1 or not boarding_r2: continue

                walk_transfer_data = self._get_walking_route_details(alighting_r1, boarding_r2)
                if not walk_transfer_data or walk_transfer_data['distance'] > max_transfer_walk: continue

                proj_board_r1, proj_alight_r1 = r1.polyline.project(boarding_r1), r1.polyline.project(alighting_r1)
                proj_board_r2, proj_alight_r2 = r2.polyline.project(boarding_r2), r2.polyline.project(alighting_r2)
                if not (proj_board_r1 < proj_alight_r1 and proj_board_r2 < proj_alight_r2): continue

                bus1_ls, bus2_ls = self._extract_sub_polyline(r1.polyline, proj_board_r1, proj_alight_r1), self._extract_sub_polyline(r2.polyline, proj_board_r2, proj_alight_r2)
                if bus1_ls.num_points < 2 or bus2_ls.num_points < 2: continue
                
                bus1_dist, bus2_dist = self._calculate_linestring_distance_meters(bus1_ls), self._calculate_linestring_distance_meters(bus2_ls)
                if bus1_dist < self.MIN_BUS_RIDE_METERS or bus2_dist < self.MIN_BUS_RIDE_METERS: continue
                
                bus1_dur, bus2_dur = bus1_dist / self.BUS_AVG_SPEED_MPS, bus2_dist / self.BUS_AVG_SPEED_MPS
                if bus1_dur < self.MIN_BUS_RIDE_DURATION_SECONDS or bus2_dur < self.MIN_BUS_RIDE_DURATION_SECONDS: continue
                
                bus1_pts, bus2_pts = self._geos_to_dicts(bus1_ls), self._geos_to_dicts(bus2_ls)
                self._force_visual_connection_transfer(self.origin, walk_to_data, bus1_pts, walk_transfer_data, bus2_pts, self.destination, walk_from_data)
                segments = [{'type': 'WALK_INITIAL', **walk_to_data}, {'type': 'BUS_RIDE', 'points': bus1_pts, 'distance': bus1_dist, 'duration': bus1_dur, 'busInfo': self._get_bus_info(r1)}, {'type': 'WALK_TRANSFER', **walk_transfer_data}, {'type': 'BUS_RIDE', 'points': bus2_pts, 'distance': bus2_dist, 'duration': bus2_dur, 'busInfo': self._get_bus_info(r2)}, {'type': 'WALK_FINAL', **walk_from_data}]
                journeys.append({"cost": self._calculate_journey_cost(segments), "segments": segments})
        return journeys

    def _calculate_journey_cost(self, segments: list) -> float:
        total_duration, walk_duration, transfers = 0, 0, 0
        for s in segments:
            duration = s.get('duration', 0)
            total_duration += duration
            if 'WALK' in s['type']: walk_duration += duration
            if 'WALK_TRANSFER' in s['type']: transfers += 1
        cost = total_duration + (walk_duration * (self.WALK_DURATION_PENALTY_FACTOR - 1)) + (transfers * self.TRANSFER_FIXED_PENALTY_SECONDS)
        return cost

    def _find_best_connection_point(self, person_location: Point, bus_polyline: LineString):
        projected_point = bus_polyline.interpolate(bus_polyline.project(person_location))
        walk_details = self._get_walking_route_details(person_location, projected_point)
        return (walk_details, projected_point) if walk_details else (None, None)

    def _get_optimal_transfer_points(self, polyline_from: LineString, polyline_to: LineString, start_point_r1: Point):
        min_dist, best_p_from, best_p_to = float('inf'), None, None
        start_proj = polyline_from.project(start_point_r1)
        step_dist = (polyline_from.length - start_proj) / 30
        if step_dist <= 0: return None, None
        for i in range(1, 31):
            p_from = polyline_from.interpolate(start_proj + i * step_dist)
            p_to = polyline_to.interpolate(polyline_to.project(p_from))
            dist = p_from.distance(p_to)
            if dist < min_dist:
                min_dist, best_p_from, best_p_to = dist, p_from, p_to
        return best_p_from, best_p_to
    
    def _get_walking_route_details(self, start: Point, end: Point) -> dict | None:
        try:
            if start.distance(end) * 100000 < 1: return {'points': [], 'distance': 0.0, 'duration': 0.0}
            res = gmaps.directions((start.y, start.x), (end.y, end.x), mode="walking")
            if res and res[0]['legs']:
                leg = res[0]['legs'][0]
                points = googlemaps.convert.decode_polyline(res[0]['overview_polyline']['points'])
                return {'points': [{'latitude': p['lat'], 'longitude': p['lng']} for p in points], 
                        'distance': leg['distance']['value'], 'duration': leg['duration']['value']}
            return None
        except Exception as e:
            print(f"Error en Google Directions API: {e}")
            return None

    def _force_visual_connection(self, origin, walk_to, bus_pts, destination, walk_from):
        origin_coords = {'latitude': origin.y, 'longitude': origin.x}
        dest_coords = {'latitude': destination.y, 'longitude': destination.x}
        if walk_to and walk_to.get('points'):
            walk_to['points'].insert(0, origin_coords)
            walk_to['points'].append(bus_pts[0])
        else:
            if walk_to is None: walk_to = {}
            walk_to['points'] = [origin_coords, bus_pts[0]]
        if walk_from and walk_from.get('points'):
            walk_from['points'].insert(0, bus_pts[-1])
            walk_from['points'].append(dest_coords)
        else:
            if walk_from is None: walk_from = {}
            walk_from['points'] = [bus_pts[-1], dest_coords]

    def _force_visual_connection_walk_only(self, segments):
        walk = segments[0]
        origin_coords = {'latitude': self.origin.y, 'longitude': self.origin.x}
        dest_coords = {'latitude': self.destination.y, 'longitude': self.destination.x}
        if walk and walk.get('points'):
            walk['points'].insert(0, origin_coords)
            walk['points'].append(dest_coords)
        else:
            if walk is None: walk = {'points': []}
            walk['points'] = [origin_coords, dest_coords]

    def _force_visual_connection_transfer(self, origin, walk_to, bus1_pts, walk_transfer, bus2_pts, destination, walk_from):
        origin_coords = {'latitude': origin.y, 'longitude': origin.x}
        dest_coords = {'latitude': destination.y, 'longitude': destination.x}
        if walk_to and walk_to.get('points'):
            walk_to['points'].insert(0, origin_coords)
            walk_to['points'].append(bus1_pts[0])
        else:
            if walk_to is None: walk_to = {}
            walk_to['points'] = [origin_coords, bus1_pts[0]]
        if walk_transfer and walk_transfer.get('points'):
            walk_transfer['points'].insert(0, bus1_pts[-1])
            walk_transfer['points'].append(bus2_pts[0])
        else:
            if walk_transfer is None: walk_transfer = {}
            walk_transfer['points'] = [bus1_pts[-1], bus2_pts[0]]
        if walk_from and walk_from.get('points'):
            walk_from['points'].insert(0, bus2_pts[-1])
            walk_from['points'].append(dest_coords)
        else:
            if walk_from is None: walk_from = {}
            walk_from['points'] = [bus2_pts[-1], dest_coords]

    def _geos_to_dicts(self, linestring: LineString) -> list:
        return [{'latitude': p[1], 'longitude': p[0]} for p in linestring.coords]

    def _extract_sub_polyline(self, polyline: LineString, start_dist: float, end_dist: float) -> LineString:
        if not (start_dist < end_dist): return LineString()
        coords = [polyline.interpolate(start_dist).coords]
        for p_coords in polyline.coords:
            p_proj = polyline.project(Point(p_coords, srid=polyline.srid))
            if start_dist < p_proj < end_dist:
                coords.append(p_coords)
        coords.append(polyline.interpolate(end_dist).coords)
        unique_coords = [coords[0]]
        for i in range(1, len(coords)):
            if coords[i] != coords[i-1]:
                unique_coords.append(coords[i])
        return LineString(unique_coords, srid=polyline.srid) if len(unique_coords) >= 2 else LineString()

    def _get_bus_info(self, route: BusRoute) -> dict:
        return {'color': route.vehicle_color, 'identifier': route.vehicle_identifier, 
                'description': route.vehicle_description, 'companyName': route.company.name}

    def _calculate_linestring_distance_meters(self, linestring: LineString) -> float:
        dist = 0.0
        points = linestring.coords
        for i in range(len(points) - 1):
            p1, p2 = points[i], points[i+1]
            lon1, lat1, lon2, lat2 = map(radians, [p1[0], p1[1], p2[0], p2[1]])
            a = sin((lat2 - lat1) / 2)**2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2)**2
            dist += 2 * asin(sqrt(a)) * 6371 * 1000
        return dist