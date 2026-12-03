"""The Siri button and the ring's centre with klicker, without a remote or a window."""
import importlib.util
import os
import socket
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

TEMP = tempfile.TemporaryDirectory()
with mock.patch.dict(os.environ, {"SIRI_REMOTE_DATA": TEMP.name + "/data", "XDG_RUNTIME_DIR": TEMP.name}):
    spec = importlib.util.spec_from_file_location("remote", Path(__file__).parents[1] / "src/remote.py")
    remote = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(remote)


class Buttons(unittest.TestCase):
    def setUp(self):
        self.app = remote.APP = mock.create_autospec(remote.VoiceApp, instance=True)
        self.app.focused.return_value = False
        self.app.menu.return_value = False
        self.app.in_call.return_value = False
        self.app.chooses.return_value = False
        self.app.takes.side_effect = lambda b: self.app.menu.return_value
        self.mic = remote.MIC = mock.Mock()
        self.mouse = remote.VMouse.__new__(remote.VMouse)
        self.mouse.tap_max, self.mouse.multi_s, self.mouse.hold_s = 0.35, 0.4, 0.5
        self.mouse.pressed, self.mouse.guard_until = False, 0.0
        self.mouse._lock, self.mouse._back_timer, self.mouse.cursor = threading.RLock(), None, False
        self.mouse.ring_profile = mock.Mock(return_value=None)       # never the real focus
        self.mouse._ev = mock.Mock()
        self.now = 1000.0
        patch = mock.patch.object(remote.time, "time", lambda: self.now)
        patch.start()
        self.addCleanup(patch.stop)

    def press(self, held):
        self.mouse.keys(["siri"])
        self.now += held
        self.mouse.keys([])

    def settle(self):
        for t in threading.enumerate():
            if t is not threading.current_thread() and "quick" in t.name:
                t.join(1)
        time.sleep(0.02)

    def test_holding_dictates_elsewhere(self):
        self.press(1)
        self.mic.arm.assert_called_once()
        self.mic.release.assert_called_once()
        self.app.start.assert_not_called()

    def test_holding_talks_to_the_focused_app(self):
        self.app.focused.return_value = self.app.start.return_value = True
        self.press(1)
        self.mic.arm.assert_not_called()
        self.app.stop.assert_called_once()
        self.mic.release.assert_not_called()

    def test_a_call_owns_the_button_without_focus(self):
        self.app.in_call.return_value = self.app.start.return_value = True
        self.press(1)
        self.app.start.assert_called_once()
        self.app.stop.assert_called_once()
        self.app.start.return_value = False
        self.press(1)
        self.mic.arm.assert_not_called()

    def test_dictation_when_the_app_does_not_answer(self):
        self.app.focused.return_value, self.app.start.return_value = True, False
        self.press(1)
        self.mic.release.assert_called_once()

    def test_two_taps_toggle_and_leave_dictation_alone(self):
        self.press(0.1)
        self.now += 0.15
        self.press(0.1)
        self.settle()
        self.app.quick.assert_called_once()
        self.mic.arm.assert_called_once()
        self.mic.cancel.assert_called_once()
        self.mic.release.assert_not_called()

    def test_slow_taps_and_a_third_tap_do_not_toggle(self):
        self.press(0.1)
        self.now += 0.6
        self.press(0.1)
        self.settle()
        self.app.quick.assert_not_called()
        self.now += 0.1
        self.press(0.1)
        self.now += 0.1
        self.press(0.1)
        self.settle()
        self.app.quick.assert_called_once()

    def test_centre_selects_in_the_app_and_never_clicks_there(self):
        self.app.focused.return_value = self.app.command.return_value = True
        for down in (True, True, False, False):
            self.mouse.click(down)
        self.app.command.assert_called_once_with("select")
        self.mouse._ev.assert_not_called()

    def test_tv_is_the_centre_in_the_app_and_enter_elsewhere(self):
        self.mouse.combo = mock.Mock()
        self.mouse.keys(["tv"])
        self.mouse.keys([])
        self.mouse.combo.assert_called_once_with([28])
        self.app.focused.return_value = self.app.command.return_value = True
        self.mouse.keys(["tv"])
        self.mouse.combo.assert_called_once()
        self.app.command.assert_called_once_with("select")

    def test_open_list_takes_the_ring_without_focus(self):
        self.app.menu.return_value = self.app.command.return_value = True
        for b in ("up", "down", "menu"):
            self.mouse.keys([b])
            self.mouse.keys([b])
            self.mouse.keys([])
        self.assertEqual([c.args[0] for c in self.app.command.call_args_list], ["key up", "key down", "key back"])
        self.assertFalse([c for c in self.mouse._ev.call_args_list if c.args[0] == 1])

    def test_centre_calls_after_the_arrows_only(self):
        self.app.menu.return_value = self.app.command.return_value = True
        self.mouse.click(True)
        self.mouse.click(False)
        self.assertNotIn(mock.call("select"), self.app.command.call_args_list)
        self.mouse.keys(["down"])
        self.mouse.keys([])
        self.mouse.click(True)
        self.assertIn(mock.call("select"), self.app.command.call_args_list)

    def test_centre_clicks_elsewhere(self):
        self.mouse.click(True)
        self.mouse.click(False)
        self.assertEqual([c.args[2] for c in self.mouse._ev.call_args_list if c.args[0] == 1], [1, 0])


class Registered(unittest.TestCase):
    def test_every_key_it_sends_is_announced(self):
        """A key the virtual keyboard did not announce is dropped by the system without a word."""
        announced = []
        def ioctl(fd, request, value=0):
            if request == 0x40045565:
                announced.append(value)
        with mock.patch.object(remote.os, "open", return_value=99), mock.patch.object(remote.fcntl, "ioctl", ioctl), \
                mock.patch.object(remote.VMouse, "reload", create=True), mock.patch.object(remote.os, "write"):
            try:
                remote.VMouse()
            except Exception:
                pass                                  # what comes after announcing the keys does not matter here
        mouse = remote.VMouse
        sent = set(mouse.KEYMAP.values()) | {mouse.BACKSPACE, 28}
        sent |= {c for profile in mouse.RING_PROFILES.values() for keys in profile.values() for c in keys}
        self.assertEqual(sent - set(announced), set())


class BackTwice(unittest.TestCase):
    def setUp(self):
        remote.APP = mock.create_autospec(remote.VoiceApp, instance=True)
        remote.APP.takes.return_value = False
        remote.APP.menu.return_value = remote.APP.chooses.return_value = remote.APP.focused.return_value = False
        self.mouse = remote.VMouse.__new__(remote.VMouse)
        self.mouse.tap_max, self.mouse.multi_s, self.mouse.hold_s = 0.35, 0.1, 0.5
        self.mouse._lock, self.mouse._back_timer, self.mouse.cursor = threading.RLock(), None, False
        self.mouse.pressed, self.mouse.guard_until = False, 0.0
        self.mouse._ev = mock.Mock()
        self.mouse.ring_profile = mock.Mock(return_value="opencode")
        self.mouse.set_cursor = mock.Mock(side_effect=lambda on: setattr(self.mouse, "cursor", on))
        self.mouse.herdr_move = mock.Mock()

    def tap(self, button):
        self.mouse.keys([button])
        self.mouse.keys([])

    def keys(self):
        return [c.args[1] for c in self.mouse._ev.call_args_list if c.args[0] == 1 and c.args[2] == 1]

    def test_once_is_escape_a_moment_later(self):
        self.tap("menu")
        self.assertEqual(self.keys(), [])
        time.sleep(0.2)
        self.assertEqual(self.keys(), [1])
        self.assertFalse(self.mouse.cursor)

    def test_twice_switches_and_sends_no_escape(self):
        self.tap("menu")
        self.tap("menu")
        time.sleep(0.2)
        self.assertEqual(self.keys(), [])
        self.assertTrue(self.mouse.cursor)
        self.tap("up")
        self.assertEqual(self.keys(), [103])                # a plain arrow, not the session shortcut

    def test_with_the_cursor_back_deletes_and_tv_sends(self):
        self.mouse.cursor = True
        self.mouse.combo = mock.Mock()
        for _ in range(3):
            self.tap("menu")
        self.assertEqual(self.keys(), [14, 14, 14])        # quick presses delete, they don't switch
        self.assertTrue(self.mouse.cursor)
        self.tap("tv")
        self.mouse.combo.assert_called_once_with([28])
        self.assertFalse(self.mouse.cursor)

    def test_elsewhere_back_is_escape_at_once(self):
        self.mouse.ring_profile.return_value = None
        self.tap("menu")
        self.tap("menu")
        self.assertEqual(self.keys(), [1, 1])
        self.mouse.set_cursor.assert_not_called()


class SettingsMenu(unittest.TestCase):
    def test_toggles(self):
        menu = remote.Menu()
        menu.show = mock.Mock()
        menu.toggle()
        self.assertTrue(menu.open)
        menu.toggle()
        self.assertFalse(menu.open)


class Takes(unittest.TestCase):
    def test_which_buttons_belong_to_the_window(self):
        app = remote.VoiceApp()
        def owned(**state):
            app.state = lambda: state
            return [b for b in ("up", "down", "left", "right", "menu") if app.takes(b)], app.chooses()
        self.assertEqual(owned(), ([], False))
        self.assertEqual(owned(open=True), (["up", "down", "left", "right", "menu"], False))
        self.assertEqual(owned(open=True, call=True), ([], False))
        self.assertEqual(owned(open=True, call=True, remote=True), (["up", "down"], False))
        picking = (["up", "down", "menu"], True)
        self.assertEqual(owned(shown=True, picking=True), picking)
        self.assertEqual(owned(shown=True, open=True, call=True, remote=True, picking=True), picking)
        self.assertEqual(owned(picking=True), ([], False))

    def test_centre_takes_the_session_without_focus(self):
        app = remote.APP = mock.create_autospec(remote.VoiceApp, instance=True)
        app.menu.return_value = app.focused.return_value = False
        app.chooses.return_value = app.command.return_value = True
        mouse = remote.VMouse.__new__(remote.VMouse)
        mouse.pressed, mouse.guard_until, mouse._ev = False, 0.0, mock.Mock()
        mouse._lock, mouse._back_timer, mouse.cursor = threading.RLock(), None, False
        mouse.click(True)
        mouse.click(False)
        app.command.assert_called_once_with("select")
        mouse._ev.assert_not_called()


class Arming(unittest.TestCase):
    def setUp(self):
        self.mic = remote.Mic.__new__(remote.Mic)
        self.mic.gate, self.mic.lock = threading.Lock(), threading.Lock()
        self.mic.timer = self.mic.early = None
        self.mic.q, self.mic.qmax, self.mic.prev_x = bytearray(), 0, 0.0
        self.mic.active = self.mic.released = self.mic.finishing = False
        self.mic.start = mock.Mock(side_effect=lambda: setattr(self.mic, "active", True))
        self.mic._finish = mock.Mock()

    def test_a_tap_never_starts(self):
        for end in (self.mic.cancel, self.mic.release):
            self.mic.arm(0.03)
            end()
            time.sleep(0.06)
        self.mic.start.assert_not_called()
        self.assertIsNone(self.mic.early)

    def test_holding_keeps_the_first_words(self):
        self.mic.arm(0.03)
        self.mic.push([0.5])
        time.sleep(0.08)
        self.mic.push([0.25])
        self.mic.start.assert_called_once()
        self.assertEqual(len(self.mic.q), 8)
        self.mic.release()
        self.assertTrue(self.mic.released)

    def test_release_waits_for_a_start_under_way(self):
        def slow():
            time.sleep(0.1)
            self.mic.active = True
        self.mic.start.side_effect = slow
        self.mic.arm(0.01)
        time.sleep(0.05)
        self.mic.release()
        self.assertTrue(self.mic.released)


class Socket(unittest.TestCase):
    def test_talk_audio_quiet(self):
        app = remote.VoiceApp()
        app.PATH = TEMP.name + "/voice.sock"
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(app.PATH)
            server.listen()
            self.assertFalse(app.push([0.0]))
            self.assertTrue(app.start())
            peer, _ = server.accept()
            with peer:
                self.assertTrue(app.push([0.5, -2.0]))
                app.stop()
                self.assertFalse(app.push([0.0]))
                data = b""
                while chunk := peer.recv(100):
                    data += chunk
        self.assertEqual(data, b"C" + struct.pack("<I", 4) + b"talk" + b"A" + struct.pack("<Ihh", 4, 16383, -32767)
                         + b"C" + struct.pack("<I", 5) + b"quiet")

    def test_without_the_app(self):
        app = remote.VoiceApp()
        app.PATH = TEMP.name + "/none.sock"
        self.assertFalse(app.start())
        self.assertFalse(app.command("select"))
        self.assertFalse(app.focused())


if __name__ == "__main__":
    unittest.main()
