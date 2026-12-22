"""Running an entry's command.  No Qt."""
from __future__ import annotations

import os
import subprocess
import tempfile
import time

QT_PATHS = ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH", "NIXPKGS_QT6_QML_IMPORT_PATH")


def clean_env(env=None) -> dict:
    """The desktop's environment, without what the Nix wrapper added for this app: another Qt app would crash on it."""
    env = dict(os.environ if env is None else env)
    for k in QT_PATHS:
        if k in env:
            keep = [p for p in env[k].split(":") if p and not p.startswith("/nix/store/")]
            if keep:
                env[k] = ":".join(keep)
            else:
                del env[k]
    env.pop("PYTHONNOUSERSITE", None)
    return env


class Commands:
    """Starts commands on their own, so they outlive the app, and notices the ones that fail straight away."""

    def __init__(self):
        self.going: list = []           # (process, command, its complaints, when)

    def run(self, command: str, entry: str, wheel: str) -> str:
        """Returns what went wrong, or nothing."""
        env = clean_env()
        env.update(WHIRLIGIG_ENTRY=entry, WHIRLIGIG_WHEEL=wheel)
        shell = os.environ.get("SHELL", "")
        err = tempfile.TemporaryFile()
        try:
            p = subprocess.Popen([shell if os.access(shell, os.X_OK) else "/bin/sh", "-c", command], env=env, cwd=os.path.expanduser("~"),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True)
        except OSError as e:
            return str(e)
        self.going.append((p, command, err, time.monotonic()))
        return ""

    def check(self) -> list:
        """[(command, why)] for those that have failed within ten seconds of starting."""
        bad, still = [], []
        for p, command, err, began in self.going:
            code = p.poll()
            if code is None:
                still.append((p, command, err, began))
                continue
            if code and time.monotonic() - began < 10:
                err.seek(0)
                said = err.read()[-600:].decode(errors="replace").strip()
                bad.append((command, said or f"It stopped with code {code}."))
            err.close()
        self.going = still
        return bad
