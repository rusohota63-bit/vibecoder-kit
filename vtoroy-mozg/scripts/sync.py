#!/usr/bin/env python3
"""Один круг: выгрузка чатов -> фильтр секретов -> коммит -> отправка на GitHub.

    sync.py             полный круг
    sync.py --no-push   без отправки
    sync.py --status    коротко: что сейчас с копией
    (везде можно --vault ПАПКА)
"""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_chats  # noqa: E402
import secret_filter  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

LOCK_MAX_AGE = 30 * 60
LOG_MAX = 1024 * 1024
LOG_KEEP = 200 * 1024


def git(vault, *args, timeout=120):
    """-> (код, вывод). Никогда не ждёт пароль и не висит дольше таймаута."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(("git", "--literal-pathspecs") + args, cwd=str(vault), env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                           creationflags=secret_filter.NO_WINDOW,
                           encoding="utf-8", errors="replace")
        return r.returncode, r.stdout.strip()
    except subprocess.TimeoutExpired:
        return 124, "git не ответил за %d сек." % timeout
    except OSError as e:
        return 127, "git не запустился (%s)" % type(e).__name__


class Log:
    def __init__(self, vault):
        self.path = vault / ".mozg" / "sync.log"

    def __call__(self, event):
        line = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), secret_filter.mask_secrets(event)[0])
        print(line)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.stat().st_size > LOG_MAX:
            tail = self.path.read_bytes()[-LOG_KEEP:]
            self.path.write_bytes(tail[tail.find(b"\n") + 1:])
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(line + "\n")


def take_lock(path):
    """True, если замок взят. Замок старше 30 минут считается брошенным."""
    for _ in range(2):
        try:
            os.close(os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime < LOCK_MAX_AGE:
                    return False
                path.unlink()
            except OSError:
                return False
    return False


def age(path):
    return time.time() - path.stat().st_mtime


def git_busy(vault, log=None):
    """True, если git сейчас занят. Застрявшее (старше 30 минут) снимаем."""
    g = vault / ".git"
    lock = g / "index.lock"
    if lock.exists() and age(lock) > LOCK_MAX_AGE:
        lock.unlink()
        log and log("Снят застрявший index.lock")
    for name, cmd in (("rebase-merge", "rebase"), ("rebase-apply", "rebase"), ("MERGE_HEAD", "merge")):
        if (g / name).exists() and age(g / name) > LOCK_MAX_AGE:
            git(vault, cmd, "--abort")
            log and log("Отменён застрявший %s" % cmd)
    return any((g / n).exists() for n in ("index.lock", "MERGE_HEAD", "rebase-merge", "rebase-apply"))


def merge_ours(vault, branch, log):
    """Слияние, где версия этого компьютера побеждает (удалённая где-то заметка возвращается)."""
    code, out = git(vault, "pull", "--no-rebase", "--no-edit", "-X", "ours", "origin", branch, timeout=300)
    if code != 0:
        for path in git(vault, "diff", "--name-only", "--diff-filter=U", "-z")[1].split("\0"):
            if path:
                git(vault, "add" if (vault / path).exists() else "rm", "--", path)
        code, out = git(vault, "commit", "--no-edit")
    if code != 0:
        git(vault, "merge", "--abort")
        log("Не получилось слить изменения с GitHub: " + out[:300])
    return code == 0


def run_round(vault, push):
    log = Log(vault)
    if not (vault / ".git").exists():
        log("Это не репозиторий git: сначала install.py")
        return 1
    if git_busy(vault, log):
        log("git сейчас занят, круг пропущен")
        return 0
    try:
        counts = export_chats.export(vault, export_chats.home_dir())
        log(export_chats.summary(counts))
    except Exception as e:  # выгрузка не должна ронять круг
        log("Ошибка выгрузки (%s), идём дальше" % type(e).__name__)
    skipped = []
    try:
        secret_filter.stage_checked(vault, skipped)
    except Exception:
        log("Фильтр секретов сломан, отправки нет")
        return 1
    for rel, why in skipped:
        log("файл %s не отправлен: не могу проверить на ключи (%s)" % (rel, why))
    if git(vault, "status", "--porcelain", "--untracked-files=no")[1]:
        code, out = git(vault, "commit", "-m", "sync: " + datetime.now().strftime("%Y-%m-%d %H:%M"))
        if code != 0:
            log("Коммит не удался: " + out[:300])
            return 1
        log("Коммит создан")
    code, origin = git(vault, "remote", "get-url", "origin")
    if not push or code != 0:
        return 0
    ok = vault / ".mozg" / "remote-ok"
    urls = [origin] + git(vault, "remote", "get-url", "--push", "--all", "origin")[1].splitlines()
    if not ok.exists() or any(u.strip() != ok.read_text(encoding="utf-8").strip() for u in urls):
        log("репозиторий не проверен на приватность - запусти install.py --vault %s --github ИМЯ" % vault)
        return 1
    branch = git(vault, "rev-parse", "--abbrev-ref", "HEAD")[1]
    code, out = git(vault, "ls-remote", "--exit-code", "--heads", "origin", branch, timeout=120)
    if code not in (0, 2):  # 2 = на GitHub такой ветки ещё нет
        log("Нет связи с GitHub: " + out[:300])
        return 1
    if code == 0:
        # при rebase «theirs» = наши локальные коммиты: файлы этого компьютера побеждают
        code, out = git(vault, "pull", "--rebase", "--autostash", "-X", "theirs", "origin", branch, timeout=300)
        if code != 0:
            git(vault, "rebase", "--abort")
            if not merge_ours(vault, branch, log):
                return 1
    code, out = git(vault, "push", "origin", "HEAD", timeout=300)
    if code != 0:
        log("Отправка не удалась: " + out[:300])
        return 1
    log("push OK")
    return 0


def status(vault):
    notes = len(list((vault / "Чаты").glob("**/*.md")))
    log = vault / ".mozg" / "sync.log"
    pushes = [l for l in log.read_text(encoding="utf-8", errors="replace").splitlines() if l.endswith("push OK")] \
        if log.exists() else []
    code, origin = git(vault, "remote", "get-url", "origin")
    dirty = git(vault, "status", "--porcelain")[1]
    if code == 0:  # коммиты, которые ещё не дошли до GitHub (или ветка там ещё не появлялась)
        branch = git(vault, "rev-parse", "--abbrev-ref", "HEAD")[1]
        ahead = git(vault, "rev-list", "--count", "origin/%s..HEAD" % branch)
        dirty = dirty or ahead[0] != 0 or ahead[1] != "0"
    print("Заметок в «Чаты»: %d" % notes)
    print("Последняя отправка: %s" % (pushes[-1][:19] if pushes else "ещё не было"))
    print("Репозиторий на GitHub: %s" % (origin if code == 0 else "не подключён"))
    print("Есть неотправленные изменения: %s" % ("да" if dirty else "нет"))
    if git_busy(vault):
        print("git застрял/занят: круги пропускаются (если так больше 30 минут, снимется само)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    vault = Path(a.vault).resolve()
    if a.status:
        status(vault)
        sys.exit(0)
    lock = vault / ".mozg" / "sync.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    if not take_lock(lock):
        Log(vault)("Другой круг ещё идёт, пропускаю")
        sys.exit(0)
    try:
        sys.exit(run_round(vault, not a.no_push))
    finally:
        try:
            lock.unlink()
        except OSError:
            pass
