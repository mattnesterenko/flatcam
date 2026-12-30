import math
import unittest

from shapely.geometry import LineString

import ezdxf

from appParsers.ParseDXF import getdxfgeo, dxfcircle2shapely


class DXFCircleTestCase(unittest.TestCase):
    """
    Unit tests for the DXF parser's circle handling.

    They exercise appParsers.ParseDXF directly, so they do not need a GUI.
    """

    def test_circle_is_outline_not_filled_disc(self):
        """
        A DXF CIRCLE must become a closed LineString (stroke outline), not a
        filled Polygon.

        Regression test: circles used to be imported as solid discs
        (Point.buffer()), which made downstream tools such as the Geo Editor's
        Buffer/Paint flood the circle's interior. KiCad schematic exports
        intend the circle to be a stroke with no fill, so it must be treated
        like the LINE/ARC entities (zero-width strokes).
        """
        doc = ezdxf.new()
        doc.modelspace().add_circle((1.0, -2.0), 0.5)
        circle = doc.modelspace().query('CIRCLE')[0]

        geo = dxfcircle2shapely(circle)

        self.assertIsInstance(geo, LineString)
        self.assertTrue(geo.is_closed)
        self.assertAlmostEqual(geo.length, 2 * math.pi * 0.5, delta=0.01)

    def test_circle_points_lie_on_circumference(self):
        """Every vertex of the outline sits exactly at the radius from center."""
        doc = ezdxf.new()
        doc.modelspace().add_circle((3.5, -1.25), 0.75)
        circle = doc.modelspace().query('CIRCLE')[0]

        geo = dxfcircle2shapely(circle)

        for x, y in geo.coords:
            dist = math.sqrt((x - 3.5) ** 2 + (y + 1.25) ** 2)
            self.assertAlmostEqual(dist, 0.75, delta=1e-9)

    def test_getdxfgeo_returns_circle_as_closed_linestring(self):
        """End-to-end: parsing a document with one circle yields one closed outline."""
        doc = ezdxf.new()
        doc.modelspace().add_circle((0.0, 0.0), 1.0)

        geos = getdxfgeo(doc)

        self.assertEqual(len(geos), 1)
        self.assertIsInstance(geos[0], LineString)
        self.assertTrue(geos[0].is_closed)
        self.assertAlmostEqual(geos[0].length, 2 * math.pi * 1.0, delta=0.01)


if __name__ == '__main__':
    unittest.main()