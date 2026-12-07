"""robotmaze.py: a friendly client for the Robot Maze server.

Students never write an HTTP call. In a notebook:

    from robotmaze import Robot
    bot = Robot("PASTE-YOUR-SESSION-ID-HERE")

    bot.forward()
    bot.right()
    bot.where()      # (1, 0)
    bot.facing()     # "North"

Teacher: set SERVER below to wherever the maze server runs.
"""
import json
import time
import urllib.error
import urllib.request

SERVER = "https://stemloop-maze.fly.dev"      # <-- TEACHER: your maze server address

_NAMES = {"N": "North", "E": "East", "S": "South", "W": "West"}
_TURNS = ("rotate_left", "rotate_right")
_FLIP = {
    "rotate_left": "rotate_right",
    "rotate_right": "rotate_left",
    "pickup": "drop",
    "drop": "pickup",
}


class RobotCrashed(Exception):
    """The robot hit something. Call reset() to put it back at the start."""


class Robot:
    def __init__(self, session, server=None, delay=0.5):
        self.session = session.strip()
        self.server = (server or SERVER).rstrip("/")
        self.delay = delay            # seconds to pause after each move, so you can WATCH it

    # ---- talking to the server (students never see this) -------------------
    def _call(self, method, path, body=None):
        url = f"{self.server}{path}?session={self.session}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            url, data=data, method=method, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read())
        except urllib.error.URLError as err:
            raise RuntimeError(
                f"Can't reach the robot server at {self.server}. Is the session ID right? ({err})"
            ) from None

    def _translate(self, command):
        """Hook for broken robots. A normal robot does exactly what you say."""
        return command

    def _do(self, command):
        sent = self._translate(command)
        out = self._call("POST", "/api/command", {"command": sent})
        result = out["result"]
        time.sleep(self.delay)
        if result["crashed"]:
            raise RobotCrashed(result["message"])
        if not result["success"] or "complete" in result["message"].lower():
            print(result["message"])
        return result["success"]

    def _state(self):
        return self._call("GET", "/api/state")

    # ---- commands ----------------------------------------------------------
    def forward(self):
        return self._do("forward")

    def left(self):
        return self._do("rotate_left")

    def right(self):
        return self._do("rotate_right")

    def pickup(self):
        return self._do("pickup")

    def drop(self):
        return self._do("drop")

    def reset(self):
        self._call("POST", "/api/reset")

    # ---- questions (these never move the robot) ----------------------------
    def where(self):
        robot = self._state()["robot"]
        return (robot["x"], robot["y"])

    def facing(self):
        return _NAMES[self._state()["robot"]["direction"]]

    def carrying(self):
        return [item["name"] for item in self._state()["robot"]["inventory"]]

    def wall_ahead(self):
        s = self._state()
        r = s["robot"]
        return s["cells"][r["y"]][r["x"]]["walls"][r["direction"].lower()]

    def won(self):
        return self._state()["won"]

    def state(self):
        """Everything the server knows, for the curious."""
        return self._state()


class MysteryRobot(Robot):
    """A robot that does not do what you say. Which way it is broken is a secret.

        mystery=1   turns are swapped: right() really turns left, and left() turns right
        mystery=2   turns alternate: exact, opposite, exact, opposite ... (left and right together)
        mystery=3   everything with an opposite is flipped: turns AND pickup/drop

    forward() is never flipped, because there is no backward command.
    """

    def __init__(self, session, mystery=1, server=None, delay=0.5):
        super().__init__(session, server, delay)
        self.mystery = mystery
        self._turn_count = 0          # deliberately NOT cleared by reset()

    def _translate(self, command):
        if self.mystery == 1 and command in _TURNS:
            return _FLIP[command]
        if self.mystery == 2 and command in _TURNS:
            flip = self._turn_count % 2 == 1
            self._turn_count += 1
            return _FLIP[command] if flip else command
        if self.mystery == 3 and command in _FLIP:
            return _FLIP[command]
        return command
