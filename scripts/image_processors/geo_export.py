#!/usr/bin/env python3
"""A pass's picture as map files (v1.6.0): a GeoTIFF for QGIS and other GIS programs, and a KMZ
for Google Earth, from the plain latitude/longitude projection the capitals map is drawn from.

    geo_export.py IN W N DEG_PER_PX OUT_BASE [--name "METEOR-M2 3 21/12/2026 20:33"] [--when ISO]

IN is SatDump's equirectangular projection (`satdump project … -target --type equirec`), whose top
left corner is at longitude W, latitude N, DEG_PER_PX degrees a pixel. It is cropped to the pass
(the opaque part) and written as OUT_BASE-geo.tif (RGBA, deflate, EPSG:4326 / WGS 84, pixel is
area) and OUT_BASE-geo.kmz (a GroundOverlay with the same picture as PNG). Prints one line.
Writes nothing, and says so, when the picture has almost nothing of the pass on it.
"""
import argparse
import io
import os
import sys
import zipfile
from xml.sax.saxutils import escape

from PIL import Image, ImageFilter, TiffImagePlugin

MAX_KMZ_PX = 4096        # Google Earth shrinks bigger overlays anyway


def crop_box(im):
    """The pass's part of the picture: the opaque pixels, after thinning away the thin lines and
    letters SatDump may draw over the whole target (borders, coastlines, names)."""
    if im.mode != 'RGBA':
        return (0, 0) + im.size
    a = im.getchannel('A').point(lambda v: 255 if v > 0 else 0)
    small = a.filter(ImageFilter.MinFilter(9))
    box = small.getbbox() or a.getbbox()
    if not box:
        return None
    pad = 6
    return (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))


def geotiff(im, w, n, res, out):
    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    ifd[33550] = (float(res), float(res), 0.0)                       # ModelPixelScaleTag
    ifd.tagtype[33550] = 12
    ifd[33922] = (0.0, 0.0, 0.0, float(w), float(n), 0.0)            # ModelTiepointTag
    ifd.tagtype[33922] = 12
    # GeoKeyDirectory: version 1.1.0, 3 keys: geographic model, pixel is area, WGS 84
    ifd[34735] = (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326)
    ifd.tagtype[34735] = 3
    im.save(out + '.tmp', format='TIFF', tiffinfo=ifd, compression='tiff_deflate')
    os.replace(out + '.tmp', out)


def kmz(im, w, n, e, s, name, when, out):
    pic = im
    if max(pic.size) > MAX_KMZ_PX:
        f = MAX_KMZ_PX / max(pic.size)
        pic = pic.resize((max(1, int(pic.width * f)), max(1, int(pic.height * f))), Image.LANCZOS)
    buf = io.BytesIO()
    pic.save(buf, format='PNG')
    stamp = '<TimeStamp><when>%s</when></TimeStamp>' % escape(when) if when else ''
    kml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<kml xmlns="http://www.opengis.net/kml/2.2"><GroundOverlay>'
           '<name>%s</name>%s<Icon><href>pass.png</href></Icon>'
           '<LatLonBox><north>%.6f</north><south>%.6f</south><east>%.6f</east><west>%.6f</west></LatLonBox>'
           '</GroundOverlay></kml>\n') % (escape(name), stamp, n, s, e, w)
    with zipfile.ZipFile(out + '.tmp', 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('doc.kml', kml)                                   # first, as KMZ readers expect
        z.writestr('pass.png', buf.getvalue(), compress_type=zipfile.ZIP_STORED)
    os.replace(out + '.tmp', out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('west', type=float)
    ap.add_argument('north', type=float)
    ap.add_argument('res', type=float)
    ap.add_argument('out_base')
    ap.add_argument('--name', default='Meteor pass')
    ap.add_argument('--when', default='')
    a = ap.parse_args()
    im = Image.open(a.src)
    if im.mode not in ('RGB', 'RGBA'):
        im = im.convert('RGBA')
    box = crop_box(im)
    if not box:
        print('Map files: nothing of the pass on the projection, none written')
        return 0
    part = im.crop(box)
    if part.mode == 'RGBA':
        alpha = part.getchannel('A')
        if alpha.point(lambda v: 255 if v else 0).histogram()[255] < 0.03 * part.width * part.height:
            print('Map files: under 3 % of the area covered, none written')
            return 0
    w = a.west + box[0] * a.res
    n = a.north - box[1] * a.res
    e = a.west + box[2] * a.res
    s = a.north - box[3] * a.res
    geotiff(part, w, n, a.res, a.out_base + '-geo.tif')
    kmz(part, w, n, e, s, a.name, a.when, a.out_base + '-geo.kmz')
    print('Map files: GeoTIFF and KMZ, %d x %d, %.2f..%.2f° E, %.2f..%.2f° N' % (part.width, part.height, w, e, s, n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
