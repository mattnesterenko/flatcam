# ##########################################################
# FlatCAM: 2D Post-processing for Manufacturing            #
# File Author: FlatCAM contributors (c)                    #
# Date: 12/29/2026                                         #
# MIT Licence                                              #
# ##########################################################

from PyQt5 import QtWidgets, QtCore, QtGui

from appTool import AppTool
from appGUI.GUIElements import FCButton, FCDoubleSpinner, FCComboBox

from shapely.geometry import Polygon

from copy import deepcopy

import logging
import gettext
import appTranslation as fcTranslate
import builtins

fcTranslate.apply_language('strings')
if '_' not in builtins.__dict__:
    _ = gettext.gettext

log = logging.getLogger('base')


def outline_geometry(geo_list, buf_distance, circle_steps, join_style=1):
    """
    Apply a Full Buffer of 'buf_distance' to each geometry element of the list.

    Polygons are buffered on their exterior ring, the same way the Buffer tool
    of the Geometry Editor does it. None elements are skipped and empty
    results are discarded.

    :param geo_list:      list of Shapely geometries
    :param buf_distance:  the buffer distance
    :param circle_steps:  the buffer resolution
    :param join_style:    the buffer join style, round by default
    :return:              list of Shapely geometries
    """
    results = []

    for geo in geo_list:
        if geo is None:
            continue

        if isinstance(geo, Polygon) and not geo.is_empty:
            new_geo = geo.exterior.buffer(
                buf_distance - 1e-10,
                resolution=circle_steps,
                join_style=join_style)
        else:
            new_geo = geo.buffer(
                buf_distance - 1e-10,
                resolution=circle_steps,
                join_style=join_style)

        if not new_geo.is_empty:
            results.append(new_geo)

    return results


class ToolOutline(AppTool):
    """
    Top level tool that outlines the geometry of a Gerber or Geometry object.

    It is a wrapper over the Buffer functionality: the user enters the overall
    line width and the tool applies a Full Buffer of half this value
    (width / 2) to all the parts of the object's geometry. The result is
    created as a new Geometry object, the source object is left untouched.
    """

    def __init__(self, app):
        AppTool.__init__(self, app)
        self.app = app
        self.decimals = app.decimals

        # #############################################################################
        # ######################### Tool GUI ##########################################
        # #############################################################################
        self.ui = OutlineUI(layout=self.layout, app=self.app)
        self.toolName = self.ui.toolName

        self.ui.outline_btn.clicked.connect(self.on_outline)

    def install(self, icon=None, separator=None, **kwargs):
        AppTool.install(self, icon, separator, shortcut='', **kwargs)

    def run(self, toggle=True):
        self.app.defaults.report_usage("ToolOutline()")
        log.debug("ToolOutline() is running ...")

        if toggle:
            # if the splitter is hidden, display it, else hide it but only if the current widget is the same
            if self.app.ui.splitter.sizes()[0] == 0:
                self.app.ui.splitter.setSizes([1, 1])
            else:
                try:
                    if self.app.ui.tool_scroll_area.widget().objectName() == self.toolName:
                        # if tab is populated with the tool but it does not have the focus, focus on it
                        if not self.app.ui.notebook.currentWidget() is self.app.ui.tool_tab:
                            self.app.ui.notebook.setCurrentWidget(self.app.ui.tool_tab)
                        else:
                            self.app.ui.splitter.setSizes([0, 1])
                except AttributeError:
                    pass

        AppTool.run(self)
        self.set_tool_ui()
        self.app.ui.notebook.setTabText(2, _("Outline Tool"))

    def set_tool_ui(self):
        # reset the width to the default value and repopulate the object combo
        self.ui.width_entry.set_value(0.38)
        self.populate_combo()

        # try to select in the object combobox the active object
        try:
            selected_obj = self.app.collection.get_active()
            if selected_obj is not None and selected_obj.kind in ('gerber', 'geometry'):
                self.ui.object_combo.set_value(selected_obj.options['name'])
        except Exception:
            pass

    def populate_combo(self):
        """
        Populate the object combo with all the objects that can be outlined:
        Gerber and Geometry objects.
        """
        combo = self.ui.object_combo
        combo.clear()

        try:
            names = self.app.collection.get_names()
        except Exception:
            names = []

        for name in names:
            obj = self.app.collection.get_by_name(name)
            if obj is None:
                continue
            if obj.kind in ('gerber', 'geometry'):
                combo.addItem(name)

    def on_outline(self):
        log.debug("ToolOutline.on_outline()")

        line_width = float(self.ui.width_entry.get_value())

        if line_width <= 0:
            self.app.inform.emit('[ERROR_NOTCL] %s' %
                                 _("Outline width must be greater than 0."))
            return

        # the outline is a Full Buffer of half the overall line width
        buf_distance = line_width / 2.0

        obj_name = self.ui.object_combo.get_value()

        try:
            obj = self.app.collection.get_by_name(obj_name)
        except Exception:
            self.app.inform.emit('[ERROR_NOTCL] %s: %s' % (_("Could not retrieve object"), str(obj_name)))
            return

        if obj is None:
            if obj_name == '':
                obj_name = 'None'
            self.app.inform.emit('[ERROR_NOTCL] %s: %s' % (_("Object not found"), str(obj_name)))
            return

        # solid geometry can be a single geometry or a list of geometries
        solid_geometry = getattr(obj, 'solid_geometry', None)

        if solid_geometry is None:
            self.app.inform.emit('[ERROR_NOTCL] %s: %s' %
                                 (_("Object has no geometry to outline"), str(obj_name)))
            return

        try:
            __ = iter(solid_geometry)
        except TypeError:
            geo_list = [solid_geometry]
        else:
            geo_list = list(solid_geometry)

        circle_steps = int(int(self.app.defaults["geometry_circle_steps"]) / 4)
        new_solid_geometry = outline_geometry(geo_list, buf_distance, circle_steps)

        if not new_solid_geometry:
            self.app.inform.emit('[ERROR_NOTCL] %s: %s' %
                                 (_("Failed, the result is empty. Choose a different outline width."), str(obj_name)))
            return

        outname = obj_name + "_outline"

        def init_func(new_obj, app_obj):
            """
            Init the new object in the FlatCAM Object collection

            :param new_obj:     New object
            :type new_obj:      GeometryObject
            :param app_obj:     App
            :type app_obj:      app_Main.App
            :return:            None
            """
            new_obj.solid_geometry = deepcopy(new_solid_geometry)

            app_obj.inform.emit('[success] %s: %s' %
                                (_("Outline geometry created"), outname))

        self.app.app_obj.new_object("geometry", outname, init_func)


class OutlineUI:

    toolName = _("Outline Tool")

    def __init__(self, layout, app):
        self.app = app
        self.decimals = self.app.decimals
        self.layout = layout

        self.tools_frame = QtWidgets.QFrame()
        self.tools_frame.setContentsMargins(0, 0, 0, 0)
        self.layout.addWidget(self.tools_frame)
        self.tools_box = QtWidgets.QVBoxLayout()
        self.tools_box.setContentsMargins(0, 0, 0, 0)
        self.tools_frame.setLayout(self.tools_box)

        # Title
        title_label = QtWidgets.QLabel("%s" % self.toolName)
        title_label.setStyleSheet("""
                        QLabel
                        {
                            font-size: 16px;
                            font-weight: bold;
                        }
                        """)
        self.tools_box.addWidget(title_label)

        # Grid Layout
        grid0 = QtWidgets.QGridLayout()
        grid0.setColumnStretch(0, 0)
        grid0.setColumnStretch(1, 1)
        self.tools_box.addLayout(grid0)

        grid0.addWidget(QtWidgets.QLabel(''), 0, 0, 1, 2)

        # Target object
        self.object_label = QtWidgets.QLabel('<b>%s:</b>' % _("OBJECT"))
        self.object_label.setToolTip(
            _("The Gerber or Geometry object to outline.")
        )
        grid0.addWidget(self.object_label, 1, 0, 1, 2)

        self.object_combo = FCComboBox()
        grid0.addWidget(self.object_combo, 2, 0, 1, 2)

        separator_line = QtWidgets.QFrame()
        separator_line.setFrameShape(QtWidgets.QFrame.HLine)
        separator_line.setFrameShadow(QtWidgets.QFrame.Sunken)
        grid0.addWidget(separator_line, 3, 0, 1, 2)

        # Outline width
        self.width_label = QtWidgets.QLabel('<b>%s:</b>' % _("OUTLINE WIDTH"))
        self.width_label.setToolTip(
            _("The overall line width of the geometry.\n"
              "Behind the scenes a Full Buffer of half this value (width / 2)\n"
              "is applied to all the parts of the object's geometry.\n"
              "The result is created as a new Geometry object.")
        )
        grid0.addWidget(self.width_label, 4, 0, 1, 2)

        self.width_entry = FCDoubleSpinner()
        self.width_entry.set_precision(self.decimals)
        self.width_entry.set_range(0.0000, 9910000.0000)
        grid0.addWidget(self.width_entry, 5, 0, 1, 2)

        # Buttons
        self.outline_btn = FCButton(_("Apply Outline"))
        grid0.addWidget(self.outline_btn, 6, 0, 1, 2)

        # default overall line width
        self.width_entry.set_value(0.38)