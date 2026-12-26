#!/usr/bin/env python3
"""Запуск sync.py каждые 5 минут.

    schedule.py install|uninstall|status [--vault ПАПКА] [--dry-run]

Mac: LaunchAgent. Windows: Планировщик заданий (schtasks). Linux: crontab.
"""
import argparse
import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

LABEL = "ru.vtoroy-mozg.sync"
TASK = "vtoroy-mozg-sync"
MARK = "# vtoroy-mozg"
PATH = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"


def run(cmd, dry, stdin=None, ignore=False):
    """Печатает команду; в обычном режиме ещё и выполняет её. -> (код, вывод)."""
    print("$ " + " ".join(cmd))
    if dry:
        return 0, ""
    r = subprocess.run(cmd, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0 and not ignore:
        print("Ошибка: " + r.stdout.strip()[:300])
        sys.exit(1)
    return r.returncode, r.stdout


def mac(action, vault, sync, dry):
    home = Path(os.environ.get("MOZG_HOME") or Path.home())
    plist = home / "Library" / "LaunchAgents" / (LABEL + ".plist")
    target = "gui/%d/%s" % (os.getuid(), LABEL)
    if action == "install":
        data = {"Label": LABEL, "ProgramArguments": [sys.executable, str(sync)], "StartInterval": 300,
                "RunAtLoad": True, "WorkingDirectory": str(vault), "EnvironmentVariables": {"PATH": PATH},
                "StandardOutPath": "/dev/null",
                "StandardErrorPath": str(vault / ".mozg" / "launchd.log")}
        if dry:
            print("Файл %s:\n%s" % (plist, plistlib.dumps(data).decode("utf-8")))
        else:
            plist.parent.mkdir(parents=True, exist_ok=True)
            plist.write_bytes(plistlib.dumps(data))
        run(["launchctl", "bootout", target], dry, ignore=True)
        boot = ["launchctl", "bootstrap", "gui/%d" % os.getuid(), str(plist)]
        if run(boot, dry, ignore=True)[0] != 0:  # после bootout бывает гонка: ждём и пробуем ещё раз
            time.sleep(1)
            run(boot, dry)
    elif action == "uninstall":
        run(["launchctl", "bootout", target], dry, ignore=True)
        if not dry and plist.exists():
            plist.unlink()
    else:
        code, out = run(["launchctl", "print", target], dry, ignore=True)
        if not dry:
            lines = [l.strip() for l in out.splitlines() if l.strip().startswith(("state =", "runs =", "last exit code"))]
            print("Автозапуск включён. " + "; ".join(lines) if code == 0 else "Автозапуск не установлен.")


def windows(action, vault, sync, dry):
    if action == "install":
        pyw = Path(sys.executable).with_name("pythonw.exe")
        py = pyw if pyw.exists() else Path(sys.executable)
        run(["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", "5", "/TN", TASK,
             "/TR", '"%s" "%s"' % (py, sync)], dry)
    elif action == "uninstall":
        run(["schtasks", "/Delete", "/F", "/TN", TASK], dry, ignore=True)
    else:
        code, _ = run(["schtasks", "/Query", "/TN", TASK], dry, ignore=True)
        print("Автозапуск включён." if code == 0 else "Автозапуск не установлен.")


def linux(action, vault, sync, dry):
    old = [] if dry else run(["crontab", "-l"], False, ignore=True)[1].splitlines()
    keep = [l for l in old if MARK not in l]
    if action == "status":
        print("Автозапуск включён." if len(keep) != len(old) else "Автозапуск не установлен.")
        return
    if action == "install":
        keep.append('*/5 * * * * "%s" "%s" %s' % (sys.executable, sync, MARK))
    run(["crontab", "-"], dry, stdin="\n".join(keep) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("install", "uninstall", "status"))
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    vault = Path(a.vault).resolve()
    sync = vault / ".mozg" / "sync.py"
    if a.action == "install" and not a.dry_run and not sync.exists():
        sys.exit("Ошибка: не найден %s. Сначала выполни install.py" % sync)
    {"darwin": mac, "win32": windows}.get(sys.platform, linux)(a.action, vault, sync, a.dry_run)
    if a.action != "status":
        print("Готово (dry-run: ничего не изменено)." if a.dry_run else "Готово.")
