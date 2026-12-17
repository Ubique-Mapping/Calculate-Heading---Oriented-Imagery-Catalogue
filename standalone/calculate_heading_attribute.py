#!/usr/bin/env python3
"""Calculate Heading Attribute (standalone).

Fills a camera heading field for a series of image locations without needing
ArcGIS Pro. Images are put in acquisition-date order and each one is given the
bearing (0-360 degrees, clockwise from true north) to the next image. The last
image has no next image, so it copies the heading of the image before it.

Reads and writes CSV or GeoJSON point files in WGS84 (longitude/latitude in
degrees). Uses only the Python standard library (Python 3.8 or later).

    python calculate_heading_attribute.py images.csv
    python calculate_heading_attribute.py images.geojson --date-field CaptureTime
"""
import argparse
import csv
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

__version__ = "1.0.0"

LON_NAMES = ("lon", "long", "lng", "longitude", "x")
LAT_NAMES = ("lat", "latitude", "y")
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def bearing(lon1, lat1, lon2, lat2):
    """Initial great-circle bearing from point 1 to point 2, in degrees clockwise
    from true north (0 to 360). Returns None if both points are at the same place."""
    if lon1 == lon2 and lat1 == lat2:
        return None
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta = math.radians(lon2 - lon1)
    x = math.sin(delta) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta)
    return math.degrees(math.atan2(x, y)) % 360


def parse_date(value, date_format=None):
    """Return the date as seconds since 1970 (UTC), or None if the value is blank.

    Accepts ISO 8601 text (2025-05-20 or 2025-05-20T11:59:00Z) and plain numbers
    as epoch seconds or milliseconds (ArcGIS exports use milliseconds). Text without
    a time zone is treated as UTC. Pass date_format (strptime codes) for anything else.
    Raises ValueError if the value cannot be read."""
    text = "" if value is None else str(value).strip()
    if not text:
        return None
    if date_format:
        parsed = datetime.strptime(text, date_format)
    else:
        try:
            number = float(text)
        except ValueError:
            if text[-1] in "Zz":
                text = text[:-1] + "+00:00"
            parsed = datetime.fromisoformat(text)
        else:
            if not math.isfinite(number):
                raise ValueError(f"not a date: {text!r}")
            return number / 1000 if abs(number) >= 1e11 else number
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return (parsed - EPOCH).total_seconds()


def calculate_headings(points):
    """points: list of (feature number, longitude, latitude, timestamp).

    Returns (headings, notes). headings maps feature number to a heading in degrees.
    notes is a list of (level, message) where level is "info" or "warning".
    Raises ValueError if there are fewer than two points."""
    if len(points) < 2:
        raise ValueError("At least two features with a location and an acquisition date are needed.")

    ordered = sorted(points, key=lambda p: p[3])  # stable: ties keep file order
    headings, notes = {}, []
    for (n, lon, lat, _), (_, next_lon, next_lat, _) in zip(ordered, ordered[1:]):
        heading = bearing(lon, lat, next_lon, next_lat)
        if heading is None:
            notes.append(("warning", f"Feature {n}: same location as the next point, heading not updated."))
            continue
        headings[n] = heading
        notes.append(("info", f"Feature {n}: camera heading = {heading:.2f} degrees"))

    # The last point has no next point, so it takes the same heading as the one before it
    last, previous = ordered[-1][0], ordered[-2][0]
    if previous in headings:
        headings[last] = headings[previous]
        notes.append(
            (
                "info",
                f"Feature {last}: last in the sequence, using the same heading as feature "
                f"{previous} ({headings[last]:.2f} degrees). "
                "Manually change to a known heading if required or if not accurate.",
            )
        )
    else:
        notes.append(
            (
                "warning",
                f"Feature {last}: last in the sequence and feature {previous} has no heading "
                "to copy, set its heading manually.",
            )
        )
    return headings, notes


def is_blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def build_points(entries, date_format=None):
    """entries: (feature number, longitude, latitude, date) for every feature in the file.
    Returns (points, skipped), leaving out features with no location or date."""
    points, skipped = [], 0
    for n, lon, lat, raw_date in entries:
        if is_blank(lon) or is_blank(lat) or is_blank(raw_date):
            skipped += 1
            continue
        try:
            lon, lat = float(lon), float(lat)
        except (TypeError, ValueError):
            raise ValueError(f"Feature {n}: longitude and latitude must be numbers.")
        if not (abs(lon) <= 180 and abs(lat) <= 90):
            raise ValueError(
                f"Feature {n}: ({lon}, {lat}) is not a WGS84 longitude and latitude in degrees. "
                "Reproject the points to WGS84 (EPSG:4326) first."
            )
        try:
            timestamp = parse_date(raw_date, date_format)
        except ValueError:
            raise ValueError(
                f"Feature {n}: cannot read the date {raw_date!r}. Use an ISO date such as "
                "2025-05-20T11:59:00, or set --date-format (for example '%d/%m/%Y %H:%M')."
            )
        points.append((n, lon, lat, timestamp))
    return points, skipped


def find_name(names, wanted):
    """Match a field name ignoring case. Returns the name as it is spelled in the file."""
    for name in names:
        if name.lower() == wanted.lower():
            return name
    return None


def find_location_name(names, requested, candidates, label):
    if requested:
        found = find_name(names, requested)
        if not found:
            raise ValueError(f"Field {requested!r} not found. Fields in the file: {', '.join(names)}")
        return found
    for candidate in candidates:
        found = find_name(names, candidate)
        if found:
            return found
    raise ValueError(f"Could not find a {label} field. Fields in the file: {', '.join(names)}. Set it with --{label[:3]}-field.")


def heading_value(heading, decimals):
    return round(heading, decimals) % 360


def process_csv(source, destination, args):
    with open(source, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    if not fields:
        raise ValueError("The CSV file has no header row.")

    lon_name = find_location_name(fields, args.lon_field, LON_NAMES, "longitude")
    lat_name = find_location_name(fields, args.lat_field, LAT_NAMES, "latitude")
    date_name = find_name(fields, args.date_field)
    if not date_name:
        raise ValueError(f"Date field {args.date_field!r} not found. Fields in the file: {', '.join(fields)}")

    entries = [(i, r.get(lon_name), r.get(lat_name), r.get(date_name)) for i, r in enumerate(rows, 1)]
    points, skipped = build_points(entries, args.date_format)
    headings, notes = calculate_headings(points)

    heading_name = find_name(fields, args.heading_field) or args.heading_field
    if heading_name not in fields:
        fields.append(heading_name)
    for n, heading in headings.items():
        rows[n - 1][heading_name] = heading_value(heading, args.decimals)

    with open(destination, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows), len(headings), skipped, notes


def process_geojson(source, destination, args):
    with open(source, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("type") != "FeatureCollection":
        raise ValueError("The GeoJSON file must be a FeatureCollection of point features.")
    crs_name = str(((data.get("crs") or {}).get("properties") or {}).get("name", ""))
    if crs_name and not any(tag in crs_name.upper() for tag in ("4326", "CRS84")):
        raise ValueError(f"The GeoJSON file uses {crs_name}. Reproject the points to WGS84 (EPSG:4326) first.")

    features = data.get("features") or []
    names = []
    for feature in features:
        for key in (feature.get("properties") or {}):
            if key not in names:
                names.append(key)
    date_name = find_name(names, args.date_field)
    if not date_name:
        raise ValueError(f"Date field {args.date_field!r} not found. Fields in the file: {', '.join(names)}")

    entries = []
    for i, feature in enumerate(features, 1):
        geometry = feature.get("geometry") or {}
        coords = geometry.get("coordinates") if geometry.get("type") == "Point" else None
        lon, lat = (coords[0], coords[1]) if coords and len(coords) >= 2 else (None, None)
        entries.append((i, lon, lat, (feature.get("properties") or {}).get(date_name)))
    points, skipped = build_points(entries, args.date_format)
    headings, notes = calculate_headings(points)

    heading_name = find_name(names, args.heading_field) or args.heading_field
    for n, heading in headings.items():
        feature = features[n - 1]
        if not isinstance(feature.get("properties"), dict):
            feature["properties"] = {}
        feature["properties"][heading_name] = heading_value(heading, args.decimals)

    with open(destination, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return len(features), len(headings), skipped, notes


def build_parser():
    parser = argparse.ArgumentParser(
        description="Fill a camera heading field for a series of image points, in acquisition-date order. "
        "Each image gets the bearing to the next image; the last image copies the one before it.",
        epilog="Input must be a CSV or GeoJSON file of points in WGS84 (longitude/latitude in degrees).",
    )
    parser.add_argument("input", help="CSV (.csv) or GeoJSON (.geojson, .json) file of image points")
    parser.add_argument("-o", "--output", help="output file (default: the input name with _heading added)")
    parser.add_argument("--date-field", default="AcquisitionDate", help="field holding the acquisition date (default: %(default)s)")
    parser.add_argument("--heading-field", default="CameraHeading", help="field to write the heading to, added if missing (default: %(default)s)")
    parser.add_argument("--lon-field", help="CSV longitude column (default: lon, long, longitude or x)")
    parser.add_argument("--lat-field", help="CSV latitude column (default: lat, latitude or y)")
    parser.add_argument("--date-format", help="strptime format for dates that are not ISO 8601, e.g. '%%d/%%m/%%Y %%H:%%M'")
    parser.add_argument("--decimals", type=int, default=2, help="decimal places to write (default: %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true", help="print the heading calculated for every feature")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    source = Path(args.input)
    destination = Path(args.output) if args.output else source.with_name(f"{source.stem}_heading{source.suffix}")
    try:
        if args.decimals < 0:
            raise ValueError("--decimals cannot be negative.")
        if destination.resolve() == source.resolve():
            raise ValueError("The output file must be different from the input file.")
        suffix = source.suffix.lower()
        if suffix == ".csv":
            process = process_csv
        elif suffix in (".geojson", ".json"):
            process = process_geojson
        else:
            raise ValueError(
                f"Unsupported file type {source.suffix!r}. Export the points to CSV or GeoJSON first "
                "(in QGIS: right-click the layer > Export > Save Features As)."
            )
        total, updated, skipped, notes = process(source, destination, args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    for level, message in notes:
        if level == "warning":
            print(f"warning: {message}", file=sys.stderr)
        elif args.verbose:
            print(message)
    if skipped:
        print(f"{skipped} feature(s) skipped because they have no location or no date.")
    print(f"Updated {updated} of {total} feature(s). Saved to {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
