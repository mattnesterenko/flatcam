import os
import unittest

from svg.path import parse_path
from shapely.geometry import LineString, Polygon

from appParsers.ParseSVG import getsvggeo, path2shapely, svgrect2shapely

SVG_DIR = os.path.join(os.path.dirname(__file__), 'svg')


class SVGParserTestCase(unittest.TestCase):
    """
    Unit tests for the SVG parser.

    They exercise appParsers.ParseSVG directly, so they do not need a GUI.
    """

    def test_path2shapely_open_path(self):
        """
        An open path made of straight lines must become a LineString.

        Regression test: the parser used to wrap the rings into a
        MultiLineString and then call len() on it, which raises
        "object of type 'MultiLineString' has no len()" with Shapely >= 2.0.
        """
        path = parse_path('M1 1 L5 1 L5 5')
        geo = path2shapely(path, 'geometry', units='MM', factor=1.0)

        self.assertEqual(len(geo), 1)
        self.assertIsInstance(geo[0], LineString)
        self.assertEqual(list(geo[0].coords), [(1.0, 1.0), (5.0, 1.0), (5.0, 5.0)])

    def test_path2shapely_closed_path(self):
        """A path whose first and last point coincide becomes a Polygon."""
        path = parse_path('M10 1 L14 1 L14 5 L10 5 L10 1')
        geo = path2shapely(path, 'geometry', units='MM', factor=1.0)

        self.assertEqual(len(geo), 1)
        self.assertIsInstance(geo[0], Polygon)
        self.assertAlmostEqual(geo[0].area, 16.0)

    def test_path2shapely_arcs_and_curves(self):
        """Arcs, cubic and quadratic beziers are flattened into lines."""
        for d in ('M0 0 A3 3 0 0 0 6 0',
                  'M0 0 C1 1, 2 1, 3 0',
                  'M0 0 Q1.5 3, 3 0'):
            geo = path2shapely(parse_path(d), 'geometry', units='MM', factor=1.0)
            self.assertEqual(len(geo), 1, "No geometry for path '%s'" % d)
            self.assertIsInstance(geo[0], LineString)
            self.assertGreater(len(geo[0].coords), 2)

    def test_path2shapely_degenerate_path(self):
        """A path with no drawable sub-path yields no geometry, not an error."""
        self.assertEqual(path2shapely(parse_path('M1 1'), 'geometry'), [])
        self.assertEqual(path2shapely(parse_path('M1 1 Z'), 'geometry'), [])

    def test_path2shapely_multiple_subpaths(self):
        """Several sub-paths in one 'd' attribute are all kept."""
        path = parse_path('M0 0 L4 0 M0 4 L4 4')
        geo = path2shapely(path, 'geometry', units='MM', factor=1.0)

        self.assertEqual(len(geo), 1)
        # The two sub-paths are combined into a single geometry
        self.assertIsInstance(geo[0], (LineString, Polygon))

    def test_svgrect2shapely_with_rounded_corner(self):
        """
        A rect with 'rx'/'ry' must not raise.

        Regression test: the raw length strings used to be multiplied by the
        factor, which raises "can't multiply sequence by non-int of type
        'float'".
        """
        import xml.etree.ElementTree as ET

        rect = ET.fromstring('<rect x="0" y="0" width="10" height="10" rx="1" ry="1"/>')
        geo = svgrect2shapely(rect, n_points=64, factor=1.0)

        self.assertIsInstance(geo, Polygon)
        # A 10x10 square with 1mm rounded corners is a bit smaller than 100
        self.assertGreater(geo.area, 95.0)
        self.assertLess(geo.area, 100.0)

    def test_svgrect2shapely_factor(self):
        """The virtual units factor is applied to every length of the rect."""
        import xml.etree.ElementTree as ET

        rect = ET.fromstring('<rect x="1" y="2" width="10" height="5"/>')
        geo = svgrect2shapely(rect, n_points=64, factor=2.0)

        self.assertIsInstance(geo, Polygon)
        # (2*10) x (2*5)
        self.assertAlmostEqual(geo.area, 200.0)
        self.assertAlmostEqual(geo.bounds[0], 2.0)
        self.assertAlmostEqual(geo.bounds[1], 4.0)

    def test_getsvggeo_stroked_shapes(self):
        """A whole SVG with strokes, a rect and a circle is imported."""
        import xml.etree.ElementTree as ET

        tree = ET.parse(os.path.join(SVG_DIR, 'stroked_shapes.svg'))
        geo = getsvggeo(tree.getroot(), 'geometry', units='MM', res=64, factor=1.0)

        self.assertIsNotNone(geo)
        self.assertEqual(len(geo), 5)

        lines = [g for g in geo if isinstance(g, LineString)]
        polys = [g for g in geo if isinstance(g, Polygon)]
        self.assertEqual(len(lines), 2)
        self.assertEqual(len(polys), 3)

        # Nothing collapsed onto the origin and nothing is empty
        for g in geo:
            self.assertFalse(g.is_empty)
            self.assertGreater(g.area + g.length, 0.0)


if __name__ == '__main__':
    unittest.main()