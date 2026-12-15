import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/use-nearby-browser/scripts"))
import desktop
from resolve import resolve, verify


TERMINAL = dict(id="win:20", pid=7, instance="terminal-start", app="WindowsTerminal", workspace="work")
OTHER = dict(TERMINAL, id="win:10", workspace="other")
CHROME = dict(id="win:21", pid=8, instance="chrome-start", app="chrome", workspace="work", browser="chrome", visible=True)
OTHER_CHROME = dict(CHROME, id="win:11", workspace="other")
BINDING = dict(window="win:21", connector_window="cdp-window-1", tab="tab-1", connection="session-1",
               connector="chrome-cdp", mode="existing", readiness="ready", method="connector")


def inventory():
    return dict(provider="wsl-win32", origin=None, foreground="win:10",
                windows=[TERMINAL, OTHER, CHROME, OTHER_CHROME], order=["win:10", "win:11", "win:20", "win:21"],
                console_origin={key: TERMINAL[key] for key in ("id", "pid", "instance", "workspace")})


class ConsoleOwnerTests(unittest.TestCase):
    def test_background_origin_and_verified_chrome(self):
        capture = desktop.apply_console_origin(inventory())
        self.assertEqual(capture["origin"], "win:20")
        routes = [BINDING, dict(BINDING, window="win:11", scope="session")]
        decision = resolve(capture, {}, routes, 1)
        self.assertEqual(decision["target"]["id"], "win:21")
        capture["foreground"] = "win:11"
        self.assertEqual(verify(capture, decision, BINDING, 2)["status"], "verified")
        self.assertEqual(verify(capture, decision, dict(BINDING, tab="changed"), 2)["status"], "unverified")

    def test_moved_or_reused_terminal_drops_the_binding(self):
        for key, value in (("pid", 91), ("instance", "new-process"), ("workspace", "other")):
            with self.subTest(key=key):
                capture = inventory()
                capture["console_origin"][key] = value
                self.assertIsNone(desktop.apply_console_origin(capture)["origin"])

    def test_explicit_workspace_and_origin_override_automatic_origin(self):
        capture = desktop.apply_console_origin(inventory())
        route = dict(BINDING, window="win:11")
        for constraints in ({"workspace": "other"}, {"origin": "win:10"}):
            self.assertEqual(resolve(capture, constraints, [route], 1)["target"]["id"], "win:11")

    def test_stale_relay_preserves_inventory_without_inventing_origin(self):
        relay = (Path("/run/WSL/99_interop"), "born", 1, 2)
        with (
            patch.object(desktop, "session_interop", return_value=relay),
            patch.object(desktop, "windows_command", side_effect=[("probe",), ("inventory",)]),
            patch.object(desktop, "run", side_effect=[subprocess.TimeoutExpired("probe", 8), json.dumps(inventory())]) as run,
        ):
            self.assertIsNone(desktop.wsl_snapshot()["origin"])
        self.assertEqual(run.call_args_list[0].kwargs["env"]["WSL_INTEROP"], str(relay[0]))
        self.assertNotIn("WSL_INTEROP", run.call_args_list[1].kwargs["env"])

    def test_inherited_foreign_socket_is_overridden_and_relay_is_rechecked(self):
        live = (Path("/run/WSL/99_interop"), "born", 1, 2)
        for second, expected in ((live, "win:20"), (None, None)):
            with (
                self.subTest(second=second),
                patch.dict(os.environ, {"WSL_INTEROP": "/run/WSL/88_interop"}, clear=True),
                patch.object(desktop, "session_interop", side_effect=[live, second]),
                patch.object(desktop, "windows_command", return_value=("probe",)),
                patch.object(desktop, "run", return_value=json.dumps(inventory())) as run,
            ):
                self.assertEqual(desktop.wsl_snapshot()["origin"], expected)
                self.assertEqual(run.call_args.kwargs["env"]["WSL_INTEROP"], str(live[0]))

    def test_shared_multiplexer_cannot_prove_request_origin(self):
        with (
            patch.dict(os.environ, {"TMUX": "shared"}, clear=True),
            patch.object(desktop, "session_interop") as probe,
            patch.object(desktop, "windows_command", return_value=("probe",)),
            patch.object(desktop, "run", return_value=json.dumps(inventory())),
        ):
            capture = desktop.wsl_snapshot()
        probe.assert_not_called()
        self.assertIsNone(capture["origin"])
        self.assertEqual(resolve(capture, {}, [BINDING], 1)["status"], "needs_choice")

    @unittest.skipUnless(sys.platform.startswith("linux"), "WSL relay sockets are Linux files")
    def test_nearest_relay_in_ancestry_wins_and_stale_socket_does_not(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX) as live, socket.socket(socket.AF_UNIX) as shared:
            root = Path(tmp)
            for pid, name, parent in ((30, "agent", 20), (20, "Relay(30)", 10), (10, "SessionLeader", 2)):
                folder = root / str(pid)
                folder.mkdir()
                (folder / "stat").write_text(f"{pid} ({name}) R {parent} " + "0 " * 17 + "999")
            path = root / "20_interop"
            live.bind(str(path))
            shared.bind(str(root / "99_interop"))
            self.assertEqual(desktop.session_interop(root, root, 30)[0], path)
            (root / "30" / "stat").write_text("30 (tmux: server) R 20 " + "0 " * 17 + "999")
            self.assertIsNone(desktop.session_interop(root, root, 30))
            (root / "30" / "stat").write_text("30 (agent) R 20 " + "0 " * 17 + "999")
            path.unlink()
            self.assertIsNone(desktop.session_interop(root, root, 30))


if __name__ == "__main__":
    unittest.main()
