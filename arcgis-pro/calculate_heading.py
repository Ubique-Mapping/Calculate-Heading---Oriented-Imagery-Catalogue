"""Calculate Heading: set each image's camera heading to the bearing towards the
next image, in acquisition-date order. The last image has no next image, so it
copies the heading of the image before it."""
import arcpy


def main():
    fc = arcpy.GetParameterAsText(0)
    heading_field = arcpy.GetParameterAsText(1)
    date_field = arcpy.GetParameterAsText(2)

    # Skip features with no location or date, then sort chronologically
    with arcpy.da.SearchCursor(fc, ["OID@", "SHAPE@", date_field]) as cursor:
        points = [row for row in cursor if row[1] is not None and row[2] is not None]
    points.sort(key=lambda row: row[2])

    if len(points) < 2:
        arcpy.AddError("At least two features with a location and acquisition date are needed.")
        return

    headings = {}
    for (oid, point, _), (_, next_point, _) in zip(points, points[1:]):
        # Geodesic angle is clockwise from true north, correct in any coordinate system
        angle, distance = point.angleAndDistanceTo(next_point, "GEODESIC")
        if distance == 0:
            arcpy.AddWarning(f"Feature {oid}: same location as the next point, heading not updated.")
            continue
        headings[oid] = angle % 360
        arcpy.AddMessage(f"Feature {oid}: camera heading = {headings[oid]:.2f} degrees")

    # The last point has no next point, so it takes the same heading as the one before it
    last_oid, previous_oid = points[-1][0], points[-2][0]
    if previous_oid in headings:
        headings[last_oid] = headings[previous_oid]
        arcpy.AddMessage(
            f"Feature {last_oid}: last in the sequence, using the same heading as feature "
            f"{previous_oid} ({headings[last_oid]:.2f} degrees). "
            "Manually change to a known heading if required or if not accurate."
        )
    else:
        arcpy.AddWarning(
            f"Feature {last_oid}: last in the sequence and feature {previous_oid} has no heading "
            "to copy, set its heading manually."
        )

    with arcpy.da.UpdateCursor(fc, ["OID@", heading_field]) as cursor:
        for row in cursor:
            if row[0] in headings:
                row[1] = headings[row[0]]
                cursor.updateRow(row)


if __name__ == "__main__":
    main()
