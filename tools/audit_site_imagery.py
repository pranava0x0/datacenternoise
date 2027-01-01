#!/usr/bin/env python3
"""Export noise-site inputs for GIS review or look up current World Imagery citations."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

BARRIERS = Path(__file__).resolve().parents[1] / "research/datasets/barriers.json"


CITATIONS = "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/4/query"
WAYBACK_CONFIG = "https://s3-us-west-2.amazonaws.com/config.maptiles.arcgis.com/waybackconfig.json"
EQUIPMENT = ("cooling", "roof", "gens", "transformers")


def coordinates(site):
    """Invert the legacy noise-site local metre frame before any model rotation."""
    lat, lon = site["lat"], site["lon"]
    east_scale = 111320 * math.cos(math.radians(lat))

    def lonlat(point):
        east, north = point
        return [round(lon + east / east_scale, 8), round(lat + north / 110540, 8)]

    return lonlat


def equipment_points(row):
    """Expand a row using the same placement for the GIS export and the noise model."""
    if "points" in row:
        return row["points"]
    (x0, z0), (x1, z1), count = row["from"], row["to"], row["count"]
    if type(count) is not int or count < 1:
        raise ValueError(f"{row['label']}: count must be a positive integer")
    return [(x0 + (x1 - x0) * i / max(1, count - 1), z0 + (z1 - z0) * i / max(1, count - 1)) for i in range(count)]


def site_overlay(site):
    """Return only campus geometry, with authored and interpolated locations identified."""
    lonlat = coordinates(site)
    features = []

    def add(feature_id, kind, geometry, coords, **properties):
        features.append({
            "type": "Feature", "id": feature_id,
            "geometry": {"type": geometry, "coordinates": coords},
            "properties": {"feature_id": feature_id, "kind": kind, **properties},
        })

    def polygon(points):
        points = points[:-1] if points[0] == points[-1] else points
        area = sum(x * end[1] - end[0] * z for (x, z), end in zip(points, points[1:] + points[:1]))
        ring = [lonlat(point) for point in (points if area > 0 else points[::-1])]
        return [ring + ring[:1]]

    add("campus", "campus", "Polygon", polygon(site["fence"]))
    for i, building in enumerate(site["buildings"], 1):
        add(f"building-{i}", "building", "Polygon", polygon(building["poly"]),
            label=building["name"], model_height_m=building.get("h", site.get("height_m")))
    a = math.radians(site.get("rotation_deg", 0.0))               # barriers are kept in turned model axes
    for wall in json.loads(BARRIERS.read_text())["sites"].get(site["id"], {}).get("barriers", []):
        if wall["in_model"] and wall.get("pts"):
            add("barrier-" + wall["id"], "screen", "LineString",
                [lonlat((x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a))) for x, z in wall["pts"]],
                label=wall["name"], model_height_m=wall["h"])

    colocated = Counter()
    for kind in EQUIPMENT:
        for row_id, row in enumerate(site.get(kind, []), 1):
            method = "explicit model input" if "points" in row else "interpolated model input"
            for i, point in enumerate(equipment_points(row), 1):
                coord = lonlat(point)
                colocated[tuple(coord)] += 1
                add(f"{kind}-{row_id}-{i}", kind, "Point", coord, label=row["label"],
                    position_method=method, position_basis=row.get("position_basis", "unreviewed"))

    for feature in features:
        geometry = feature["geometry"]
        if geometry["type"] == "Point":
            feature["properties"]["coincident_inputs"] = colocated[tuple(geometry["coordinates"])]
    return {"type": "FeatureCollection", "name": site["id"], "features": features}


def read_json(url):
    with urlopen(url, timeout=20) as response:
        data = json.load(response)
    if "error" in data:
        raise ValueError(data["error"]["message"])
    return data


def citations(site, zoom, release=None):
    lonlat = coordinates(site)
    lons, lats = zip(*(lonlat(point) for point in site["fence"]))
    params = {
        "f": "pjson", "where": f"MinMapLevel <= {zoom} AND MaxMapLevel >= {zoom}",
        "geometry": ",".join(map(str, (min(lons), min(lats), max(lons), max(lats)))),
        "geometryType": "esriGeometryEnvelope", "inSR": 4326,
        "outFields": "OBJECTID,SRC_DATE,SRC_RES,SRC_ACC,SRC_DESC,NICE_NAME,NICE_DESC,DrawOrder",
        "returnGeometry": "false", "orderByFields": "DrawOrder DESC,OBJECTID",
    }
    query = CITATIONS
    frame = {}
    if release is not None:
        if not 10 <= zoom <= 23:
            raise ValueError("Wayback metadata is available for zoom levels 10 to 23")
        edition = read_json(WAYBACK_CONFIG)[str(release)]
        query = f"{edition['metadataLayerUrl']}/{23 - zoom}/query"
        center = urlencode({"active": release, "mapCenter": f"{site['lon']},{site['lat']},{zoom}"})
        frame = {"release": release, "title": edition["itemTitle"],
                 "tile_url": edition["itemURL"].replace("{level}", "{z}").replace("{row}", "{y}").replace("{col}", "{x}"),
                 "viewer_url": "https://livingatlas.arcgis.com/wayback/#" + center}

    url = query + "?" + urlencode(params)
    result = read_json(url)
    if result.get("exceededTransferLimit"):
        raise ValueError("citation response was truncated")
    sources = []
    for item in result["features"]:
        attrs = item["attributes"]
        raw_date = str(attrs["SRC_DATE"])
        try:
            acquired = datetime.strptime(raw_date, "%Y%m%d").date().isoformat() if len(raw_date) == 8 else None
        except ValueError:
            acquired = None
        sources.append({
            "id": attrs["OBJECTID"], "provider": attrs["NICE_DESC"],
            "collection": attrs["NICE_NAME"], "description": attrs["SRC_DESC"],
            "acquired": acquired, "draw_order": attrs["DrawOrder"],
            "native_resolution_m": attrs["SRC_RES"] if attrs["SRC_RES"] != 99999 else None,
            "provider_accuracy_m": attrs["SRC_ACC"] if attrs["SRC_ACC"] != 99999 else None,
        })
    return {
        "site": site["id"], "observed_on": datetime.now(timezone.utc).date().isoformat(),
        "zoom": zoom, **frame, "metadata_url": url, "intersecting_citations": sources,
        "scope": "Imagery citations intersecting the campus envelope. Confirm which pixels each citation covers.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("overlay", "metadata"))
    parser.add_argument("site", help="site input JSON path, or - to read it from stdin")
    parser.add_argument("--zoom", type=int, choices=range(24), default=19, metavar="0-23",
                        help="World Imagery cache level for metadata (default: 19)")
    parser.add_argument("--release", type=int, help="Wayback release ID for an archived imagery citation")
    args = parser.parse_args()
    try:
        site = json.load(sys.stdin) if args.site == "-" else json.loads(Path(args.site).read_text(encoding="utf-8"))
        data = site_overlay(site) if args.command == "overlay" else citations(site, args.zoom, args.release)
        print(json.dumps(data, indent=2, allow_nan=False))
    except (KeyError, ValueError, TypeError, IndexError, OSError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
