# Emergency stop button that shuts Klipper down at once.
#
# M112 in a [gcode_button] waits until the running command or macro has ended (homing, G4, M400: seconds), because
# its G-code needs the same lock as the job. This shuts down directly from the button event: the step queues are cleared
# and every pin goes to its shutdown value.
# It is software: it needs a running host, USB and board. The button has to stop the machine in hardware as well.
#
# [emergency_stop]
# pin: ~!PC15
#   Active means pressed. Use a contact that opens when the button is pressed, with a pull resistor that then gives the
#   pressed level: a broken wire stops the machine too. While the button is pressed Klipper doesn't start.
#
# Install: run install_extras.sh on the Klipper host and restart the Klipper service.
# After a stop: release the button, then FIRMWARE_RESTART.

import logging


class EmergencyStop:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.pressed = False
        # no debounce: the first contact stops
        buttons = self.printer.load_object(config, "buttons")
        buttons.register_buttons([config.get("pin")], self.button_changed)
        gcode = self.printer.lookup_object("gcode")
        gcode.register_command("QUERY_EMERGENCY_STOP", self.cmd_QUERY_EMERGENCY_STOP, when_not_ready=True,
                               desc=self.cmd_QUERY_EMERGENCY_STOP_help)

    def button_changed(self, eventtime, state):
        # called by the reactor, not through the G-code queue
        self.pressed = bool(state)
        if self.pressed:
            self.printer.invoke_shutdown("Emergency stop button pressed")
        else:
            logging.info("Emergency stop button released")

    cmd_QUERY_EMERGENCY_STOP_help = "Report the state of the emergency stop button, also after a stop"
    def cmd_QUERY_EMERGENCY_STOP(self, gcmd):
        gcmd.respond_info("emergency_stop: " + self.get_status()["state"])

    def get_status(self, eventtime=None):
        return {"state": "PRESSED" if self.pressed else "RELEASED"}


def load_config(config):
    return EmergencyStop(config)
