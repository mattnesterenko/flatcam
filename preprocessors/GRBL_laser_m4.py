# ##########################################################
# FlatCAM: 2D Post-processing for Manufacturing            #
# http://flatcam.org                                       #
# File Author: Matthieu Berthomé                           #
# Date: 5/26/2017                                          #
# MIT Licence                                              #
# ##########################################################

from appPreProcessor import *

# This post processor is configured to output code that
# is compatible with almost any version of Grbl.
# It is a variant of the GRBL_laser preprocessor, for the case when it is used
# together with a LASER connected on the SPINDLE connector, with these changes:
# - M04 (spindle CCW) is issued only once, at the start of the program, after a
#   G0 X0 Y0 Z0 rapid move; the laser stays ON until the single M5 at the end
#   of the program (no other M3/M4/M5 codes are emitted in between)
# - no safe Z position is reached at start-up and no dwell (pause) is inserted


class GRBL_laser_m4(PreProc):

    include_header = True
    coordinate_format = "%.*f"
    feedrate_format = '%.*f'

    def start_code(self, p):
        units = ' ' + str(p['units']).lower()
        gcode = '(This preprocessor is used with a motion controller loaded with GRBL firmware. )\n'
        gcode += '(It is for the case when it is used together with a LASER connected on the SPINDLE connector.)\n'
        gcode += '(It is a variant of GRBL_laser: M04 is issued only once, at the start of the program (after a\n'
        gcode += '(G0 X0 Y0 Z0 rapid move), and the laser stays ON until the single M5 at the end of the program.\n'
        gcode += '(No other M3/M4/M5 codes are emitted in between. There is no safe Z move at start-up, no pause.)\n\n'

        xmin = '%.*f' % (p.coords_decimals, p['options']['xmin'])
        xmax = '%.*f' % (p.coords_decimals, p['options']['xmax'])
        ymin = '%.*f' % (p.coords_decimals, p['options']['ymin'])
        ymax = '%.*f' % (p.coords_decimals, p['options']['ymax'])

        gcode += '(Feedrate: ' + str(p['feedrate']) + units + '/min' + ')\n'
        gcode += '(Feedrate rapids: ' + str(p['feedrate_rapid']) + units + '/min' + ')' + '\n' + '\n'

        gcode += '(Z Focus: ' + str(p['z_move']) + units + ')\n'

        gcode += '(Steps per circle: ' + str(p['steps_per_circle']) + ')\n'

        if str(p['options']['type']) == 'Excellon' or str(p['options']['type']) == 'Excellon Geometry':
            gcode += '(Preprocessor Excellon: ' + str(p['pp_excellon_name']) + ')\n'
        else:
            gcode += '(Preprocessor Geometry: ' + str(p['pp_geometry_name']) + ')\n' + '\n'

        gcode += '(X range: ' + '{: >9s}'.format(xmin) + ' ... ' + '{: >9s}'.format(xmax) + ' ' + units + ')\n'
        gcode += '(Y range: ' + '{: >9s}'.format(ymin) + ' ... ' + '{: >9s}'.format(ymax) + ' ' + units + ')\n\n'

        gcode += '(Laser Power - Spindle Speed: ' + str(p['spindlespeed']) + ')\n\n'

        gcode += ('G20' if p.units.upper() == 'IN' else 'G21') + "\n"
        gcode += 'G90\n'
        gcode += 'G17\n'
        gcode += 'G94\n'
        # rapid to the machine origin before the laser (M04) is turned ON
        gcode += 'G0 X0 Y0 Z0\n'
        # turn the laser ON once, at the start of the program; it stays ON until
        # the M5 at the end of the program (no other M3/M4/M5 codes are emitted)
        if p.spindlespeed:
            gcode += 'M04 S%s' % str(p.spindlespeed)
        else:
            gcode += 'M04'

        return gcode

    def startz_code(self, p):
        # no safe Z position at start-up
        return ''

    def lift_code(self, p):
        # the laser stays ON between the M04 at the start and the M5 at the end
        # of the program, so no M5 is emitted here
        return ''

    def down_code(self, p):
        # the laser is already ON (M04 is issued once, in start_code), so no
        # M04 is emitted here
        return ''

    def toolchange_code(self, p):
        return ''

    def up_to_zero_code(self, p):
        # no M5 until the end of the program
        return ''

    def position_code(self, p):
        return ('X' + self.coordinate_format + ' Y' + self.coordinate_format) % \
               (p.coords_decimals, p.x, p.coords_decimals, p.y)

    def rapid_code(self, p):
        return ('G00 ' + self.position_code(p)).format(**p)

    def linear_code(self, p):
        return ('G01 ' + self.position_code(p)).format(**p) + \
               ' F' + str(self.feedrate_format % (p.fr_decimals, p.feedrate))

    def end_code(self, p):
        coords_xy = p['xy_end']
        gcode = ('G00 Z' + self.feedrate_format % (p.fr_decimals, p.z_end) + "\n")

        if coords_xy and coords_xy != '':
            gcode += 'G00 X{x} Y{y}'.format(x=coords_xy[0], y=coords_xy[1]) + "\n"
        return gcode

    def feedrate_code(self, p):
        return 'G01 F' + str(self.feedrate_format % (p.fr_decimals, p.feedrate))

    def z_feedrate_code(self, p):
        return 'G01 F' + str(self.feedrate_format % (p.fr_decimals, p.z_feedrate))

    def spindle_code(self, p):
        # the laser is already ON (M04 is issued once, in start_code), so no
        # M04 is emitted here
        return ''

    def dwell_code(self, p):
        # no pause (dwell) at start-up
        return ''

    def spindle_stop_code(self, p):
        # the single M5, at the end of the program
        return 'M5'