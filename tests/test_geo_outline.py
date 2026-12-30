# -*- coding: utf-8 -*-
"""
Tests for the Outline top-level tool of FlatCAM.

The Outline tool is a wrapper over the Buffer functionality. It takes the
overall line width and applies a Full Buffer of half this value
(buffer distance = line_width / 2) to all the parts of the geometry of a
Gerber or Geometry object. The result is created as a new Geometry object,
the source object is left untouched.
"""

import importlib.util
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from shapely.geometry import LineString, Point, Polygon

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

# Load the tool module directly, bypassing the appTools package __init__, which
# imports ToolShell -> tclCommands -> app_Main, a chain requiring a matplotlib
# backend (Qt5Agg) that is not available in the test environment.
_spec = importlib.util.spec_from_file_location(
    "ToolOutline", os.path.join(REPO_ROOT, "appTools", "ToolOutline.py"))
_tool_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_tool_module)

ToolOutline = _tool_module.ToolOutline
outline_geometry = _tool_module.outline_geometry


class TestOutlineGeometry(unittest.TestCase):
    """Tests for the outline_geometry() buffer helper."""

    def test_line_is_buffered_by_the_given_distance(self):
        # outline_geometry() receives the buffer distance, which is width / 2
        results = outline_geometry([LineString([(0, 0), (10, 0)])], 0.19, 2)

        self.assertEqual(len(results), 1)
        bounds = results[0].bounds
        self.assertAlmostEqual(bounds[0], -0.19, places=6)
        self.assertAlmostEqual(bounds[1], -0.19, places=6)
        self.assertAlmostEqual(bounds[2], 10.19, places=6)
        self.assertAlmostEqual(bounds[3], 0.19, places=6)

    def test_all_elements_are_outlined(self):
        geo_list = [LineString([(0, 0), (10, 0)]),
                    LineString([(0, 2), (10, 2)])]

        results = outline_geometry(geo_list, 0.19, 2)

        self.assertEqual(len(results), 2)
        self.assertAlmostEqual(results[0].bounds[1], -0.19, places=6)
        self.assertAlmostEqual(results[0].bounds[3], 0.19, places=6)
        self.assertAlmostEqual(results[1].bounds[1], 2 - 0.19, places=6)
        self.assertAlmostEqual(results[1].bounds[3], 2 + 0.19, places=6)

    def test_polygon_is_buffered_on_the_exterior_ring(self):
        # a polygon with a hole is outlined as a band around the exterior
        # ring (the same as the Buffer tool): the hole area is not filled in
        outer = Polygon([(0, 0), (10, 0), (10, 10), (0, 10)])
        inner = Polygon([(2, 2), (8, 2), (8, 8), (2, 8)])
        holed = Polygon(outer.exterior.coords, [inner.exterior.coords])

        results = outline_geometry([holed], 0.19, 2)

        self.assertEqual(len(results), 1)
        outlined = results[0]
        self.assertAlmostEqual(outlined.bounds[0], -0.19, places=6)
        self.assertAlmostEqual(outlined.bounds[2], 10.19, places=6)
        self.assertEqual(len(outlined.interiors), 1)
        # the band extends outside the exterior ring...
        self.assertTrue(outlined.contains(Point(-0.1, 5)))
        # ...but the hole area in the middle is not part of the outline
        self.assertFalse(outlined.contains(Point(5, 5)))

    def test_none_elements_are_skipped(self):
        results = outline_geometry([None, LineString([(0, 0), (10, 0)])], 0.19, 2)
        self.assertEqual(len(results), 1)

    def test_empty_list_returns_empty(self):
        self.assertEqual(outline_geometry([], 0.19, 2), [])


class TestOutlineToolLogic(unittest.TestCase):
    """
    on_outline() is exercised directly with a stub 'self',
    so no QApplication is needed.
    """

    def make_tool_stub(self, obj_name='top', solid_geometry=None, kind='gerber'):
        app = MagicMock()
        app.decimals = 2
        app.defaults = {"geometry_circle_steps": 8}
        app.messages = []
        app.inform.emit.side_effect = lambda msg: app.messages.append(msg)

        obj = SimpleNamespace(kind=kind,
                              options={'name': obj_name},
                              solid_geometry=solid_geometry)
        app.collection.get_names.return_value = [obj_name]
        app.collection.get_by_name.return_value = obj

        tool = MagicMock()
        tool.app = app
        tool.ui.width_entry.get_value.return_value = 0.38
        tool.ui.object_combo.get_value.return_value = obj_name
        return app, tool, obj

    def test_creates_new_outline_object(self):
        app, tool, obj = self.make_tool_stub(
            solid_geometry=[LineString([(0, 0), (10, 0)])])

        ToolOutline.on_outline(tool)

        app.app_obj.new_object.assert_called_once()
        kind, outname, init_func = app.app_obj.new_object.call_args[0]
        self.assertEqual(kind, "geometry")
        self.assertEqual(outname, "top_outline")

        # run the init function against a fake new object
        new_obj = SimpleNamespace(solid_geometry=None)
        init_func(new_obj, app)

        outlined = new_obj.solid_geometry
        self.assertEqual(len(outlined), 1)
        # width 0.38 -> Full Buffer of 0.19
        self.assertAlmostEqual(outlined[0].bounds[0], -0.19, places=6)
        self.assertAlmostEqual(outlined[0].bounds[2], 10.19, places=6)
        self.assertTrue(app.messages[0].startswith('[success]'))

        # the source object is untouched
        self.assertEqual(len(obj.solid_geometry), 1)
        self.assertEqual(len(obj.solid_geometry[0].coords), 2)

    def test_single_geometry_is_normalized(self):
        # solid_geometry can also be a single geometry, not a list
        app, tool, obj = self.make_tool_stub(
            solid_geometry=LineString([(0, 0), (10, 0)]))

        ToolOutline.on_outline(tool)

        init_func = app.app_obj.new_object.call_args[0][2]
        new_obj = SimpleNamespace(solid_geometry=None)
        init_func(new_obj, app)
        self.assertEqual(len(new_obj.solid_geometry), 1)

    def test_fail_on_non_positive_width(self):
        app, tool, obj = self.make_tool_stub(
            solid_geometry=[LineString([(0, 0), (10, 0)])])
        tool.ui.width_entry.get_value.return_value = 0

        ToolOutline.on_outline(tool)

        app.app_obj.new_object.assert_not_called()
        self.assertTrue(app.messages[0].startswith('[ERROR_NOTCL]'))

    def test_fail_on_object_not_found(self):
        app, tool, obj = self.make_tool_stub(
            solid_geometry=[LineString([(0, 0), (10, 0)])])
        app.collection.get_by_name.return_value = None

        ToolOutline.on_outline(tool)

        app.app_obj.new_object.assert_not_called()
        self.assertTrue(app.messages[0].startswith('[ERROR_NOTCL]'))

    def test_fail_on_empty_geometry(self):
        app, tool, obj = self.make_tool_stub(solid_geometry=[])

        ToolOutline.on_outline(tool)

        app.app_obj.new_object.assert_not_called()
        self.assertTrue(app.messages[0].startswith('[ERROR_NOTCL]'))


@unittest.skipUnless(os.environ.get("QT_QPA_PLATFORM"),
                     "Qt tests require QT_QPA_PLATFORM=offscreen")
class TestOutlineToolUI(unittest.TestCase):
    """Offscreen tests for the Outline tool UI."""

    @classmethod
    def setUpClass(cls):
        from PyQt5 import QtWidgets
        cls.qt_app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def make_tool(self):
        app = MagicMock()
        app.decimals = 2
        app.defaults = MagicMock()

        obj_gerber = SimpleNamespace(kind='gerber', options={'name': 'top'})
        obj_geo = SimpleNamespace(kind='geometry', options={'name': 'bottom'})
        obj_cnc = SimpleNamespace(kind='cncjob', options={'name': 'job1'})
        objects = {'top': obj_gerber, 'bottom': obj_geo, 'job1': obj_cnc}
        app.collection.get_names.return_value = ['top', 'bottom', 'job1']
        app.collection.get_by_name.side_effect = lambda name: objects.get(name)
        app.collection.get_active.return_value = obj_geo

        return ToolOutline(app), app

    def test_tool_construction_and_default_width(self):
        tool, app = self.make_tool()

        self.assertEqual(tool.toolName, "Outline Tool")
        # the default value of the overall line width
        self.assertEqual(tool.ui.width_entry.get_value(), 0.38)

    def test_set_tool_ui_populates_combo_and_selects_active(self):
        tool, app = self.make_tool()

        tool.set_tool_ui()

        combo = tool.ui.object_combo
        # only Gerber and Geometry objects can be outlined
        items = [combo.itemText(i) for i in range(combo.count())]
        self.assertEqual(items, ['top', 'bottom'])
        # the active object is selected in the combo
        self.assertEqual(combo.get_value(), 'bottom')

    def test_run_sets_tab_text(self):
        tool, app = self.make_tool()

        tool.run()

        app.defaults.report_usage.assert_called_with("ToolOutline()")
        app.ui.notebook.setTabText.assert_called_with(2, "Outline Tool")


if __name__ == '__main__':
    unittest.main(verbosity=2)