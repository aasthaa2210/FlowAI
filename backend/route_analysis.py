import math
import requests
from config import ORS_API_KEY


def _ors_route(source_coords, dest_coords):
    """Primary: OpenRouteService. Returns (distance_km, duration_min, geometry)."""
    url = "https://api.openrouteservice.org/v2/directions/driving-car/geojson"
    headers = {"Authorization": ORS_API_KEY, "Content-Type": "application/json"}
    body = {"coordinates": [source_coords, dest_coords]}

    response = requests.post(url, json=body, headers=headers, timeout=12)
    data = response.json()  # raises ValueError if the body isn't JSON
    if response.status_code != 200 or not data.get("features"):
        raise Exception(f"ORS error {response.status_code}")

    feature = data["features"][0]
    summary = feature["properties"]["summary"]
    return (
        round(summary["distance"] / 1000, 2),
        round(summary["duration"] / 60, 1),
        feature["geometry"]["coordinates"],
    )


def _osrm_route(source_coords, dest_coords):
    """Backup: public OSRM server (free, no API key)."""
    url = (
        "https://router.project-osrm.org/route/v1/driving/"
        f"{source_coords[0]},{source_coords[1]};{dest_coords[0]},{dest_coords[1]}"
        "?overview=full&geometries=geojson"
    )
    response = requests.get(url, timeout=12)
    data = response.json()
    if response.status_code != 200 or not data.get("routes"):
        raise Exception(f"OSRM error {response.status_code}")

    route = data["routes"][0]
    return (
        round(route["distance"] / 1000, 2),
        round(route["duration"] / 60, 1),
        route["geometry"]["coordinates"],
    )


def _estimate_route(source_coords, dest_coords):
    """Last resort: straight-line distance x 1.35 road factor, ~30 km/h city speed."""
    lng1, lat1 = source_coords
    lng2, lat2 = dest_coords
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    straight_km = 2 * r * math.asin(math.sqrt(a))
    distance_km = round(straight_km * 1.35, 2)
    duration_min = round(distance_km / 30 * 60, 1)
    return distance_km, duration_min, [source_coords, dest_coords]


def get_route(source_coords, dest_coords):
    """
    source_coords = [longitude, latitude]
    dest_coords   = [longitude, latitude]
    Tries ORS, then OSRM, then a local estimate, so a route always comes back.
    """
    distance_km = duration_min = geometry = None
    data_source = None

    for name, fn in (
        ("openrouteservice", _ors_route),
        ("osrm", _osrm_route),
        ("estimate", _estimate_route),
    ):
        try:
            distance_km, duration_min, geometry = fn(source_coords, dest_coords)
            data_source = name
            break
        except Exception as e:
            print(f"[route_analysis] {name} failed: {e}")

    # Congestion index (same formula as before)
    expected_min = max((distance_km / 40) * 60, 0.1)  # assuming 40km/h free flow
    congestion_index = round((duration_min / expected_min) * 5, 1)
    congestion_index = min(congestion_index, 10)

    if congestion_index <= 3:
        level = "LOW 🟢"
        advice = "Good to go. Clear roads."
    elif congestion_index <= 6:
        level = "MEDIUM 🟡"
        advice = "Moderate traffic. Allow extra time."
    elif congestion_index <= 8:
        level = "HIGH 🟠"
        advice = "Heavy traffic. Consider alternate route."
    else:
        level = "VERY HIGH 🔴"
        advice = "Avoid this route. Major congestion."

    return {
        "distance_km": distance_km,
        "duration_min": duration_min,
        "congestion_index": congestion_index,
        "traffic_level": level,
        "advice": advice,
        "geometry": geometry,        # list of [lng, lat] pairs, for the map
        "data_source": data_source,  # which provider answered
    }


if __name__ == "__main__":
    result = get_route([72.5714, 23.0395], [72.6019, 22.9961])  # Satellite -> Maninagar
    print("=== FlowAI Route Analysis ===")
    for k in ("distance_km", "duration_min", "congestion_index", "traffic_level", "advice", "data_source"):
        print(f"{k:17}: {result[k]}")
