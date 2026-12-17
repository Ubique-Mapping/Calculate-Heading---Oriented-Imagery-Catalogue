# Calculate Heading - Oriented Imagery Catalog

![Image points on an aerial map, with arrows showing the camera heading of each image](arcgis-pro/thumbnail.png)

This tool populates the Camera Heading attribute of an Oriented Imagery Catalog (OIC). Select the OIC, the attribute that holds the acquisition date and the attribute to store the heading in.

Images are sorted by acquisition date and each one is given the geodesic bearing, in degrees clockwise from true north, to the next image in the sequence. The last image has no next image, so it is given the same heading as the second to last image. Manually change it to a known heading if required or if it is not accurate.

Existing heading values are overwritten, so run the tool on a copy of the data first.

## Usage

- Use this tool to populate the camera heading of an Oriented Imagery Catalog that has no heading values, or whose headings need recalculating. It suits imagery captured along a route, such as street-level or 360 degree photos.
- Each image is given the bearing, in degrees clockwise from true north (0 to 360), to the next image when the images are sorted by acquisition date. The tool assumes the camera faces the direction of travel.
- The last image has no next image, so it is given the same heading as the second to last image. Manually change it to a known heading if required or if it is not accurate, for example where the route turns at the end.
- All images in the layer are treated as one continuous run. Process one capture run at a time, otherwise the heading across the gap between runs will be meaningless.
- Images with no location or acquisition date are skipped. An image at the same location as the next image is not updated, and a warning is shown.
- Existing heading values are overwritten, so run the tool on a copy of the catalog first.
- The geoprocessing messages list the heading given to each image, and say which image the last image copied its heading from.

## Parameters

| Parameter | What to select |
| --- | --- |
| Oriented Imagery Catalog | The OIC layer to update. Existing heading values are overwritten. |
| Camera Heading Attribute | The numeric field that will store the heading, in degrees clockwise from true north (0 to 360). Usually `CameraHeading`. |
| Acquisition Date | The date field used to put the images in chronological order. Usually `AcquisitionDate`. |

## Getting started

### ArcGIS Pro

Requires ArcGIS Pro (toolbox last saved in 3.6).

1. Download `arcgis-pro/Calculate_Heading_Attribute.atbx`. Open it on GitHub and choose **Download raw file**.
2. In the Catalog pane, right-click **Toolboxes** > **Add Toolbox** and select the file.
3. Open **Calculate Heading - Oriented Imagery Catalog** and set the parameters above.

The description, usage and syntax are built into the toolbox, so they show in ArcGIS Pro’s tool help. [`arcgis-pro/tool_help.md`](arcgis-pro/tool_help.md) is a readable copy of that text.

### Without ArcGIS Pro

[`standalone/calculate_heading_attribute.py`](standalone/calculate_heading_attribute.py) does the same job for a CSV or GeoJSON file of image points. It needs Python 3.8 or later and nothing else. The points must be in WGS84 (longitude and latitude in degrees). The input file is never changed; the result is saved to a new file.

```
python standalone/calculate_heading_attribute.py standalone/sample_points.csv
```

This writes `sample_points_heading.csv` next to the input, with the heading added to the `CameraHeading` column.

**Input**

- **CSV:** one row per image, with longitude, latitude and date columns. Longitude and latitude are found automatically if they are called `lon`, `long`, `longitude` or `x`, and `lat`, `latitude` or `y`.
- **GeoJSON:** a FeatureCollection of Point features, with the date in the feature properties.
- **Other formats** (shapefile, GeoPackage and so on): export to CSV or GeoJSON first. In QGIS, right-click the layer > **Export** > **Save Features As**.
- **Dates:** ISO 8601 (`2025-05-20T11:59:00Z`), or a number of epoch seconds or milliseconds. Dates without a time zone are treated as UTC. Use `--date-format` for anything else.

**Options**

| Option | Default | Purpose |
| --- | --- | --- |
| `-o`, `--output` | input name + `_heading` | Output file |
| `--date-field` | `AcquisitionDate` | Field holding the acquisition date |
| `--heading-field` | `CameraHeading` | Field to write the heading to, added if missing |
| `--lon-field`, `--lat-field` | found automatically | CSV longitude and latitude columns |
| `--date-format` | ISO 8601 | Date format, for example `"%d/%m/%Y %H:%M"` |
| `--decimals` | `2` | Decimal places to write |
| `-v`, `--verbose` | off | Print the heading for every image |

```
python calculate_heading_attribute.py images.geojson --date-field CaptureTime --heading-field Heading
python calculate_heading_attribute.py images.csv --date-field Captured --date-format "%d/%m/%Y %H:%M"
```

It follows the same rules as the toolbox. The toolbox uses the geodesic bearing on the WGS84 ellipsoid. The script uses a great-circle bearing on a sphere, which differs by at most 0.2° for images up to 200 m apart.

To run its tests:

```
cd standalone
python -m unittest -v
```

## Repository contents

| Path | Contents |
| --- | --- |
| `arcgis-pro/Calculate_Heading_Attribute.atbx` | The ArcGIS Pro toolbox |
| `arcgis-pro/calculate_heading.py` | Readable copy of the script inside the toolbox |
| `arcgis-pro/tool_help.md` | Readable copy of the tool help text |
| `standalone/` | The script for use without ArcGIS Pro, its tests and a sample CSV |

## Licence

MIT. See [`LICENSE`](LICENSE).
