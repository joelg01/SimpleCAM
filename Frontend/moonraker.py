import json

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import QHttpMultiPart, QHttpPart, QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWebSockets import QWebSocket
from Backend.i18n import tr

DEFAULT_PORT = 7125 # Moonraker's own port, not the web server of Mainsail
RECONNECT_MS = 3000
UPLOAD_FOLDER = "SimpleCAM" # in the gcodes folder of the machine, apart from other files

# the printer objects the machine page shows, None: all their fields
SUBSCRIBED = {
    "webhooks": ["state", "state_message"],
    "print_stats": ["state", "filename", "print_duration", "message"],
    "virtual_sdcard": ["progress", "file_position", "is_active", "file_path"],
    "pause_resume": ["is_paused"],
    "idle_timeout": ["state"],
    "gcode_move": ["speed_factor", "gcode_position", "homing_origin", "position"],
    "toolhead": ["position", "homed_axes", "axis_maximum"],
    "motion_report": ["live_position", "live_velocity"],
    "rotary_frame": None,
    "output_pin spindle": ["value"],
    "save_variables": ["variables"],
    "gcode_macro M6": ["waiting_tool"], # the tool a job waits for, -1 for none
}


def merge(target, update):
    # a status update only has the fields that changed
    for key, value in update.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            merge(target[key], value)
        else:
            target[key] = value


class MoonrakerClient(QObject):
    """
    Connection to Moonraker, the API server of Klipper: JSON-RPC over its websocket for the status and commands, HTTP
    for uploading files. Everything runs in the Qt event loop, nothing waits. It reconnects by itself while an address
    is set
    """
    connectionChanged = Signal(bool) # the websocket is open
    statusChanged = Signal(dict) # the whole status (the subscribed objects), after each update
    klippyStateChanged = Signal(str) # ready, startup, shutdown, error, disconnected
    gcodeResponse = Signal(str) # a line Klipper wrote to the console
    message = Signal(str, bool) # a text for the user, True for an error

    def __init__(self):
        super().__init__()
        self.host = ""
        self.port = DEFAULT_PORT
        self.socket = QWebSocket()
        self.socket.connected.connect(self.on_connected)
        self.socket.disconnected.connect(self.on_disconnected)
        self.socket.textMessageReceived.connect(self.on_message)
        self.network = QNetworkAccessManager(self)
        self.reconnect_timer = QTimer(self)
        self.reconnect_timer.setSingleShot(True)
        self.reconnect_timer.setInterval(RECONNECT_MS)
        self.reconnect_timer.timeout.connect(self.open)
        self.next_id = 1
        self.pending = {} # request id: callback(result, error)
        self.status = {}
        self.klippy_state = "disconnected"
        self.connected = False

    ############################### Connection

    def set_address(self, address):
        # "host" or "host:port", empty to disconnect
        address = address.strip()
        host, _, port = address.partition(":")
        # closed before the new address is set, its disconnected signal must not start a reconnect
        self.host = ""
        self.socket.abort()
        self.reconnect_timer.stop()
        self.host = host
        self.port = int(port) if port.isdigit() else DEFAULT_PORT
        if self.host:
            self.open()

    def open(self):
        if self.host and not self.connected:
            self.socket.open(QUrl(f"ws://{self.host}:{self.port}/websocket"))

    def on_connected(self):
        self.connected = True
        self.connectionChanged.emit(True)
        self.call("server.info", callback=self.on_server_info)

    def on_disconnected(self):
        was_connected = self.connected
        self.connected = False
        for callback in self.pending.values():
            if callback is not None:
                callback(None, tr("The connection to the machine was lost."))
        self.pending = {}
        self.set_klippy_state("disconnected")
        if was_connected:
            self.connectionChanged.emit(False)
        if self.host:
            self.reconnect_timer.start()

    def on_server_info(self, result, error):
        if result is not None:
            self.set_klippy_state(result.get("klippy_state", "disconnected"))

    def set_klippy_state(self, state):
        if state != self.klippy_state:
            self.klippy_state = state
            self.klippyStateChanged.emit(state)
        if state == "ready":
            self.subscribe()

    def subscribe(self):
        self.call("printer.objects.subscribe", {"objects": SUBSCRIBED}, self.on_subscribed)

    def on_subscribed(self, result, error):
        if result is None:
            return
        # objects the machine doesn't have (e.g. no rotary_frame on a machine without it) are simply missing
        self.status = {}
        merge(self.status, result.get("status", {}))
        self.statusChanged.emit(self.status)

    ############################### Messages

    def call(self, method, params = None, callback = None):
        # a JSON-RPC request, callback(result, error) with the error text or None
        if not self.connected:
            if callback is not None:
                callback(None, tr("Not connected to the machine."))
            return
        request = {"jsonrpc": "2.0", "method": method, "id": self.next_id}
        if params:
            request["params"] = params
        self.pending[self.next_id] = callback
        self.next_id += 1
        self.socket.sendTextMessage(json.dumps(request))

    def on_message(self, text):
        try:
            data = json.loads(text)
        except ValueError:
            return
        if "id" in data:
            callback = self.pending.pop(data["id"], None)
            if callback is not None:
                error = data.get("error")
                callback(data.get("result"), error.get("message", str(error)) if error else None)
            return
        method = data.get("method")
        params = data.get("params") or []
        if method == "notify_status_update" and params:
            merge(self.status, params[0])
            self.statusChanged.emit(self.status)
        elif method == "notify_gcode_response" and params:
            self.gcodeResponse.emit(str(params[0]))
        elif method == "notify_klippy_ready":
            self.set_klippy_state("ready")
        elif method == "notify_klippy_shutdown":
            self.set_klippy_state("shutdown")
        elif method == "notify_klippy_disconnected":
            self.set_klippy_state("disconnected")
            QTimer.singleShot(2000, lambda: self.call("server.info", callback=self.on_server_info))

    ############################### Commands

    def gcode(self, script, callback = None, label = None):
        # runs G-code like the console of Mainsail. The answer comes when Klipper has run it, errors also as a message.
        # label: what the messages show instead of the script (e.g. "Jog X +1" for the lines of a jog)
        def done(result, error):
            if error:
                self.message.emit(error, True)
            if callback is not None:
                callback(result, error)
        self.message.emit(label or script, False)
        self.call("printer.gcode.script", {"script": script}, done)

    def pause(self):
        self.call("printer.print.pause", callback=self.report)

    def resume(self, callback = None):
        # callback(result, error) when the machine goes on
        def done(result, error):
            self.report(result, error)
            if callback is not None:
                callback(result, error)
        self.call("printer.print.resume", callback=done)

    def cancel(self):
        self.call("printer.print.cancel", callback=self.report)

    def report(self, result, error):
        if error:
            self.message.emit(error, True)

    def upload(self, file_name, text, start, callback = None):
        """
        Uploads text as UPLOAD_FOLDER/file_name into the gcodes folder of the machine, with start the machine starts
        it right away. callback(ok) when done
        """
        multipart = QHttpMultiPart(QHttpMultiPart.FormDataType)
        for name, value in (("root", "gcodes"), ("path", UPLOAD_FOLDER), ("print", "true" if start else "false")):
            part = QHttpPart()
            part.setHeader(QNetworkRequest.ContentDispositionHeader, f'form-data; name="{name}"')
            part.setBody(value.encode())
            multipart.append(part)
        part = QHttpPart()
        part.setHeader(QNetworkRequest.ContentDispositionHeader,
                       f'form-data; name="file"; filename="{file_name}"')
        part.setHeader(QNetworkRequest.ContentTypeHeader, "application/octet-stream")
        part.setBody(text.encode("utf-8"))
        multipart.append(part)
        request = QNetworkRequest(QUrl(f"http://{self.host}:{self.port}/server/files/upload"))
        reply = self.network.post(request, multipart)
        multipart.setParent(reply) # deleted with the reply

        def finished():
            ok = reply.error() == QNetworkReply.NoError
            if ok:
                self.message.emit((tr("Uploaded {file} and started it.") if start else tr("Uploaded {file}.")).format(
                    file=f"{UPLOAD_FOLDER}/{file_name}"), False)
            else:
                body = bytes(reply.readAll()).decode("utf-8", errors="replace")
                try:
                    body = json.loads(body)["error"]["message"]
                except (ValueError, KeyError, TypeError):
                    pass
                self.message.emit(tr("Upload of {file} failed: {error}").format(file=file_name,
                                                                                error=body or reply.errorString()), True)
            reply.deleteLater()
            if callback is not None:
                callback(ok)
        reply.finished.connect(finished)

    ############################### Status

    def value(self, obj, field, default = None):
        return self.status.get(obj, {}).get(field, default)

    def job_state(self):
        # standby, printing, paused, complete, cancelled, error (print_stats of Klipper)
        return self.value("print_stats", "state", "standby")

    def job_file(self):
        # path of the running file below the gcodes folder, "" without one
        return self.value("print_stats", "filename", "") or ""

    def stops_for_tools(self):
        # False with older macros on the machine, whose M6 only switches the tool data
        return self.value("gcode_macro M6", "waiting_tool") is not None

    def waiting_tool(self):
        # number of the tool the paused job waits for in M6, None while it doesn't
        number = self.value("gcode_macro M6", "waiting_tool")
        return number if number is not None and number >= 0 and self.ready() and self.job_state() == "paused" else None

    def busy(self):
        # a job runs or is paused, the machine doesn't take another one
        return self.job_state() in ("printing", "paused")

    def ready(self):
        return self.connected and self.klippy_state == "ready"
