#!/usr/bin/env python3
"""Ставит «Второй мозг» в папку-хранилище.

    install.py --vault ПАПКА [--github ИМЯ_РЕПО] [--force]

Повторный запуск обновляет скрипты и ничего не ломает.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import secret_filter  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

CLOUD = ("onedrive", "dropbox", "google drive", "googledrive", "mobile documents", "icloud", "cloudstorage",
         "yandex.disk", "yandexdisk", "яндекс", "pcloud", "mail.ru", "облако", "google диск", "мой диск", "my drive")
CLOUD_EXACT = ("box", "mega")
SECRET_DIRS = (".ssh", ".claude", ".codex", ".aws", ".gnupg")


def fail(msg):
    print("Ошибка: " + msg)
    sys.exit(1)


def run(cmd, cwd=None):
    try:
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           encoding="utf-8", errors="replace", env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
                           creationflags=secret_filter.NO_WINDOW)
        return r.returncode, r.stdout.strip()
    except OSError:
        return 127, ""


def forbidden(vault, home):
    """Причина, по которой сюда нельзя ставить хранилище никогда (даже с --force), или None."""
    low = lambda p: str(p).lower()  # на Mac и Windows ~/desktop и ~/Desktop - одна папка
    v, h = low(vault), low(home)
    if v == h or h.startswith(v.rstrip("/\\") + os.sep) or vault.parent == vault:
        return "это домашняя папка, папка выше неё или корень диска"
    if v.startswith(h + os.sep):
        first = v[len(h) + 1:].split(os.sep)[0]
        if first.startswith(".") or first == "library":
            return "это скрытая служебная папка или Library (там живут настройки и ключи)"
    if vault.is_dir() and any(p.name.lower() in SECRET_DIRS for p in vault.iterdir()):
        return "в ней лежат %s: туда нельзя класть копию, которая уезжает в интернет" % ", ".join(SECRET_DIRS)
    return None


def bad_place(vault, home):
    """Причина, по которой не стоит ставить хранилище сюда (обходится --force), или None."""
    v, h = str(vault).lower(), str(home).lower()
    for name in ("desktop", "documents", "downloads"):
        if v == h + os.sep + name or v.startswith(h + os.sep + name + os.sep):
            return "папка «%s» (на Маке фоновые задачи туда не пускают)" % name
    for part in vault.parts:
        p = part.lower()
        if p in CLOUD_EXACT or any(c in p for c in CLOUD):
            return "облачная папка «%s» (облако ломает git)" % part
    return None


def publish(vault, name):
    """Создаёт приватный репозиторий (или проверяет уже подключённый) и только после проверки отправляет."""
    if not shutil.which("gh"):
        fail("не найден gh (GitHub CLI). Установи его (cli.github.com), выполни gh auth login и запусти снова")
    if run(["gh", "auth", "status"])[0] != 0:
        fail("вход в GitHub не выполнен. Выполни в терминале gh auth login и запусти установку снова")
    run(["gh", "auth", "setup-git"])
    have_origin = run(["git", "remote", "get-url", "origin"], vault)[0] == 0
    if not have_origin:
        code, out = run(["gh", "repo", "create", name, "--private", "--source", str(vault), "--remote", "origin"], vault)
        if code != 0:
            if "already exists" in out.lower() or "уже" in out.lower():
                fail('Репозиторий %s уже есть. Если это второй мозг с прошлого компьютера - склонируй его: '
                     'gh repo clone %s "%s" и запусти install.py снова' % (name, name, vault))
            fail("не получилось создать репозиторий на GitHub: " + out[:300])
    view = ["gh", "repo", "view"] + ([] if have_origin else [name]) + ["--json", "visibility", "-q", ".visibility"]
    code, out = run(view, vault)
    if code != 0 or out.strip().upper() != "PRIVATE":
        run(["git", "remote", "remove", "origin"], vault)
        fail("репозиторий НЕ приватный (или не удалось проверить), ничего не отправлено, связь с ним убрана. "
             "Закрой его на GitHub: Settings -> Danger Zone -> Change visibility -> Private, и запусти снова")
    if not have_origin:
        code, out = run(["git", "push", "-u", "origin", "HEAD"], vault)
        if code != 0:
            fail("не получилось отправить первую копию: " + out[:300])
    with (vault / ".mozg" / "remote-ok").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(run(["git", "remote", "get-url", "origin"], vault)[1] + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", required=True)
    ap.add_argument("--github")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    vault = Path(a.vault).expanduser().resolve()
    home = Path(os.environ.get("MOZG_HOME") or Path.home()).resolve()

    if sys.version_info < (3, 8):
        fail("нужен Python 3.8 или новее")
    if not shutil.which("git"):
        fail("не найден git. Установи его (git-scm.com) и запусти снова")
    why = forbidden(vault, home)
    if why:
        fail("сюда хранилище ставить нельзя: %s. Выбери папку «vtoroy-mozg» прямо в домашней папке" % why)
    why = bad_place(vault, home)
    if why and not a.force:
        fail("хранилище нельзя класть в %s. Выбери, например, папку «vtoroy-mozg» прямо в домашней папке" % why)

    mozg = vault / ".mozg"
    mozg.mkdir(parents=True, exist_ok=True)
    (vault / "Чаты").mkdir(exist_ok=True)
    for f in HERE.glob("*.py"):
        if f.name != "selftest.py" and f.resolve() != (mozg / f.name).resolve():
            shutil.copyfile(str(f), str(mozg / f.name))
    ignore = vault / ".gitignore"
    want = (HERE.parent / "templates" / "gitignore").read_text(encoding="utf-8").splitlines()
    have = ignore.read_text(encoding="utf-8").splitlines() if ignore.exists() else []
    missing = [l for l in want if l not in have]
    if missing or not ignore.exists():
        with ignore.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(have + missing) + "\n")

    if not (vault / ".git").exists():
        run(["git", "init"], vault)
        run(["git", "symbolic-ref", "HEAD", "refs/heads/main"], vault)
    if not run(["git", "config", "user.name"], vault)[1] or not run(["git", "config", "user.email"], vault)[1]:
        run(["git", "config", "user.name", "Второй мозг"], vault)
        run(["git", "config", "user.email", "mozg@localhost"], vault)
    skipped = []
    secret_filter.stage_checked(vault, skipped)  # в первый коммит не должно попасть ни одного ключа
    for rel, why in skipped:
        print("Файл %s не отправится: не могу проверить на ключи (%s)" % (rel, why))
    if run(["git", "status", "--porcelain", "--untracked-files=no"], vault)[1]:
        code, out = run(["git", "commit", "-m", "Второй мозг: начало"], vault)
        if code != 0:
            fail("не получилось сделать первый коммит: " + out[:300])
    if a.github:
        publish(vault, a.github)

    py = "py -3" if sys.platform == "win32" else "python3"
    print("Готово. Хранилище: %s" % vault)
    print("Скрипты лежат в: %s" % mozg)
    print('Дальше: %s "%s" (первая выгрузка), потом schedule.py install (автозапуск раз в 5 минут).'
          % (py, mozg / "sync.py"))


main()
