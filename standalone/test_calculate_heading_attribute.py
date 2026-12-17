"""Tests for calculate_heading_attribute.py. Run with: python -m unittest -v"""
import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calculate_heading_attribute as cha  # noqa: E402


class BearingTests(unittest.TestCase):
    def test_cardinal_directions(self):
        self.assertAlmostEqual(cha.bearing(0, 0, 0, 1), 0.0)
        self.assertAlmostEqual(cha.bearing(0, 0, 1, 0), 90.0)
        self.assertAlmostEqual(cha.bearing(0, 0, 0, -1), 180.0)
        self.assertAlmostEqual(cha.bearing(0, 0, -1, 0), 270.0)

    def test_short_hop_east_at_uk_latitude(self):
        self.assertAlmostEqual(cha.bearing(-1.8, 52.5, -1.7999, 52.5), 90.0, places=2)

    def test_same_location_has_no_bearing(self):
        self.assertIsNone(cha.bearing(-1.8, 52.5, -1.8, 52.5))


class DateTests(unittest.TestCase):
    def test_iso_forms_agree(self):
        a = cha.parse_date("2025-05-20T11:59:00Z")
        self.assertEqual(a, cha.parse_date("2025-05-20 11:59:00"))
        self.assertEqual(a, cha.parse_date("2025-05-20T12:59:00+01:00"))

    def test_epoch_seconds_and_milliseconds(self):
        self.assertEqual(cha.parse_date("1747742340"), cha.parse_date("1747742340000"))
        self.assertEqual(cha.parse_date(1747742340000), cha.parse_date("2025-05-20T11:59:00Z"))

    def test_custom_format(self):
        self.assertEqual(cha.parse_date("20/05/2025 11:59", "%d/%m/%Y %H:%M"), cha.parse_date("2025-05-20T11:59:00Z"))

    def test_blank_is_none_and_nonsense_raises(self):
        self.assertIsNone(cha.parse_date("  "))
        self.assertIsNone(cha.parse_date(None))
        with self.assertRaises(ValueError):
            cha.parse_date("20/05/2025")
        with self.assertRaises(ValueError):
            cha.parse_date("nan")


class HeadingTests(unittest.TestCase):
    def test_sorted_by_date_and_last_copies_second_to_last(self):
        # Out of order in the file; by date the route is 1 east, 2 east, 3 north, 4 north
        points = [(3, 2, 0, 3), (1, 0, 0, 1), (4, 2, 1, 4), (2, 1, 0, 2)]
        headings, notes = cha.calculate_headings(points)
        self.assertAlmostEqual(headings[1], 90.0, places=1)
        self.assertAlmostEqual(headings[3], 0.0, places=1)
        self.assertEqual(headings[4], headings[3])
        self.assertTrue(
            any("Feature 4" in text and "Manually change to a known heading if required or if not accurate." in text
                for _, text in notes)
        )

    def test_last_copies_even_when_route_turns_at_the_end(self):
        headings, _ = cha.calculate_headings([(1, 0, 0, 1), (2, 1, 0, 2), (3, 0, 0, 3)])
        self.assertEqual(headings[3], headings[2])
        self.assertAlmostEqual(headings[2], 270.0, places=1)

    def test_same_location_warns_and_last_cannot_copy(self):
        headings, notes = cha.calculate_headings([(1, 0, 0, 1), (2, 1, 0, 2), (3, 1, 0, 3)])
        self.assertEqual(set(headings), {1})
        self.assertTrue(any(level == "warning" and "set its heading manually" in text for level, text in notes))

    def test_needs_two_points(self):
        with self.assertRaises(ValueError):
            cha.calculate_headings([(1, 0, 0, 1)])


class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def test_csv_round_trip(self):
        src, dst = self.path("in.csv"), self.path("out.csv")
        with open(src, "w", newline="", encoding="utf-8") as f:
            f.write(
                "Name,Longitude,Latitude,AcquisitionDate\n"
                "c,-1.7992,52.5,2025-05-20T09:00:10Z\n"
                "a,-1.8000,52.5,2025-05-20T09:00:00Z\n"
                "b,-1.7996,52.5,2025-05-20T09:00:05Z\n"
                "nodate,-1.7,52.5,\n"
            )
        self.assertEqual(cha.main([src, "-o", dst]), 0)
        with open(dst, newline="", encoding="utf-8") as f:
            rows = {r["Name"]: r for r in csv.DictReader(f)}
        self.assertEqual(rows["a"]["CameraHeading"], "90.0")
        self.assertEqual(rows["b"]["CameraHeading"], "90.0")
        self.assertEqual(rows["c"]["CameraHeading"], rows["b"]["CameraHeading"])
        self.assertEqual(rows["nodate"]["CameraHeading"], "")

    def test_csv_keeps_existing_heading_column_name_and_input_untouched(self):
        src, dst = self.path("in.csv"), self.path("out.csv")
        text = "x,y,captured,cameraheading\n0,0,1,\n0.001,0,2,\n"
        with open(src, "w", newline="") as f:
            f.write(text)
        self.assertEqual(cha.main([src, "-o", dst, "--date-field", "Captured", "--heading-field", "CameraHeading"]), 0)
        with open(dst, newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, ["x", "y", "captured", "cameraheading"])
            self.assertEqual(next(reader)["cameraheading"], "90.0")
        with open(src, newline="") as f:
            self.assertEqual(f.read(), text)

    def test_geojson_round_trip(self):
        src, dst = self.path("in.geojson"), self.path("out.geojson")
        features = [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0.001, 0]}, "properties": {"AcquisitionDate": 1747742345000}},
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {"AcquisitionDate": 1747742340000}},
            {"type": "Feature", "geometry": None, "properties": {"AcquisitionDate": 1747742350000}},
        ]
        with open(src, "w") as f:
            json.dump({"type": "FeatureCollection", "features": features}, f)
        self.assertEqual(cha.main([src, "-o", dst]), 0)
        with open(dst) as f:
            out = json.load(f)["features"]
        self.assertEqual(out[1]["properties"]["CameraHeading"], 90.0)
        self.assertEqual(out[0]["properties"]["CameraHeading"], 90.0)
        self.assertNotIn("CameraHeading", out[2]["properties"])

    def test_projected_coordinates_are_rejected(self):
        src, dst = self.path("bng.csv"), self.path("out.csv")
        with open(src, "w") as f:
            f.write("x,y,AcquisitionDate\n518000,298000,1\n518010,298010,2\n")
        self.assertEqual(cha.main([src, "-o", dst]), 1)
        self.assertFalse(os.path.exists(dst))

    def test_refuses_to_overwrite_input_and_unknown_types(self):
        src = self.path("in.csv")
        with open(src, "w") as f:
            f.write("x,y,AcquisitionDate\n0,0,1\n1,0,2\n")
        self.assertEqual(cha.main([src, "-o", src]), 1)
        self.assertEqual(cha.main([self.path("points.shp")]), 1)


if __name__ == "__main__":
    unittest.main()
