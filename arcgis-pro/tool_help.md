# Calculate Heading: tool help text

A readable copy of the help text built into `Calculate_Heading_Attribute.atbx`. To change it, right-click the tool in the Catalog pane in ArcGIS Pro, choose **Edit Metadata**, and save the toolbox.

## Title

Calculate Heading - Oriented Imagery Catalog

## Summary

Calculates the camera heading of each image in an Oriented Imagery Catalog from the direction of travel between images, in acquisition date order.

## Description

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

## Syntax

**Oriented Imagery Catalog**: The Oriented Imagery Catalog (OIC) to calculate camera headings for. Existing heading values are overwritten.

**Camera Heading Attribute**: The numeric field that will store the calculated camera heading, in degrees clockwise from true north (0 to 360). This is usually CameraHeading.

**Acquisition Date**: The date field used to put the images in chronological order. This is usually AcquisitionDate.
