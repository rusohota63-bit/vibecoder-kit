#!/usr/bin/env python3
"""Самопроверка скилла во временной папке. Настоящие ~/.claude, ~/.codex, хранилище,
расписание и интернет не трогаются. Все строки должны быть ✅."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

KEY = "".join(("sk-", "ant-", "api03-", "Zq8Lm2Xv9Rt4Bn7Kc3Hd5Wp"))   # выдуманные ключи, собраны из кусков
PWD = "".join(("hunter", "42zz"))
BEARER = "".join(("Zx9Kq2Lm4Np6", "Rt8Vw0Yb1Cd3"))
NAKED = "".join(("Qm7Lx2Vc9Rt4", "Bn6Kd3Hs5Wp1"))        # без узнаваемого шаблона: должен пропасть из имени файла
PHRASE = "correct horse battery staple"
B64 = "".join(("Ab1+Cd2/Ef3Gh4", "Ij5Kl6Mn7Op8=="))             # base64 с + / =
RESULTS = []


def check(ok, text):
    RESULTS.append(bool(ok))
    print(("✅ " if ok else "❌ ") + text)


def run(args, env, cwd=None):
    r = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def git(vault, env, *args):
    return run(["git"] + list(args), env, cwd=str(vault))[1].strip()


def jl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def make_home(home):
    cwd = "/work/мой-проект"

    def u(text, ts, c=cwd, **kw):
        return dict({"type": "user", "cwd": c, "timestamp": ts, "message": {"role": "user", "content": text}}, **kw)

    def a(blocks, ts, **kw):
        return dict({"type": "assistant", "cwd": cwd, "timestamp": ts, "message": {"role": "assistant", "content": blocks}}, **kw)

    proj = home / ".claude/projects/-work-proj"
    s1 = proj / "aaaa1111-0000-4000-8000-000000000001.jsonl"
    jl(s1, [
        u(("Привет: запомни мой ключ %s и pass" + "word=%s\nи пароль в кавычках: pass" + "word=\"%s\"") % (KEY, PWD, PHRASE),
          "2026-11-12T10:00:00.000Z"),
        a([{"type": "thinking", "thinking": "МЫСЛИ-ШУМ"}, {"type": "text", "text": "Запомнила, ГОТОВО-ОТВЕТ"},
           {"type": "tool_use", "name": "Bash", "input": {"command": "ТУЛ-ШУМ"}}], "2026-11-12T10:01:00.000Z"),
        u([{"type": "tool_result", "content": "РЕЗУЛЬТАТ-ШУМ"}], "2026-11-12T10:02:00.000Z"),
        u("<system-reminder>НАПОМИНАНИЕ-ШУМ</system-reminder>Второй вопрос", "2026-11-12T10:03:00.000Z"),
        u("<command-name>/clear</command-name>", "2026-11-12T10:04:00.000Z"),
        u("МЕТА-ШУМ", "2026-11-12T10:05:00.000Z", isMeta=True),
        a([{"type": "text", "text": "БОКОВАЯ-ШУМ"}], "2026-11-12T10:06:00.000Z", isSidechain=True),
    ])
    with s1.open("a", encoding="utf-8") as fh:
        fh.write("это не json\n")
    jl(proj / "bbbb2222-0000-4000-8000-000000000002.jsonl", [
        u("Authorization: Bearer %s" % BEARER, "2026-11-12T12:00:00.000Z"), a([{"type": "text", "text": "ок"}], "2026-11-12T12:01:00.000Z")])
    jl(proj / "cccc3333-0000-4000-8000-000000000003.jsonl", [
        u("мой код %s и %s и gsk_Ab1Cd2Ef3Gh4 и SK0123456789abcdef всё" % (NAKED, B64), "2026-11-12T13:00:00.000Z"), a([{"type": "text", "text": "ок"}], "2026-11-12T13:01:00.000Z")])
    jl(proj / "dddd4444-0000-4000-8000-000000000004.jsonl", [   # странная сессия: cwd не строка, text-объект, NUL
        u([{"type": "text", "text": {"a": 1}}, {"type": "text", "text": "Вопрос\x00с нулём"}], "2026-11-12T14:00:00.000Z", c=123),
        a([{"type": "text", "text": "Ответ странной"}], "2026-11-12T14:01:00.000Z", c=123)])
    (proj / "dir.jsonl").mkdir()                                  # нечитаемый «файл»: должен только посчитаться
    jl(proj / "subagents/agent-1.jsonl", [u("ПОДАГЕНТ-ШУМ", "2026-11-12T10:00:00.000Z")])
    (home / ".claude/CLAUDE.md").write_text("Правила моего мозга\n", encoding="utf-8")
    for d in ("-work-proj", "-Users-x-a-proj", "-Users-x-b-proj"):
        mem = home / ".claude/projects" / d / "memory/note.md"
        mem.parent.mkdir(parents=True, exist_ok=True)
        mem.write_text("Память " + d + "\n", encoding="utf-8")
    (home / ".codex").mkdir(exist_ok=True)
    (home / ".codex/AGENTS.md").write_text("Правила Codex\n", encoding="utf-8")

    cid = "019a0000-0000-7000-8000-00000000cafe"
    ctx = "<environment_context>ШУМ-СРЕДА</environment_context>"
    meta = {"type": "session_meta", "timestamp": "2026-11-12T11:00:00.000Z", "payload": {"id": cid, "cwd": cwd}}

    def item(role, text):
        return {"type": "response_item", "timestamp": "2026-11-12T11:01:00.000Z",
                "payload": {"type": "message", "role": role, "content": [{"type": "input_text", "text": text}]}}

    day = home / ".codex/sessions/2026/11/12"
    jl(day / ("rollout-2026-11-12T11-00-00-%s.jsonl" % cid), [
        meta, item("user", ctx), item("user", "Вопрос для Кодекса"), item("assistant", "ОТВЕТ-КОДЕКСА"),
        {"type": "event_msg", "timestamp": "2026-11-12T11:01:00.000Z", "payload": {"type": "user_message", "message": "Вопрос для Кодекса"}},
        {"type": "event_msg", "timestamp": "2026-11-12T11:01:01.000Z", "payload": {"type": "agent_message", "message": "ОТВЕТ-КОДЕКСА"}},
    ])
    xid = "019a0000-0000-7000-8000-00000000beef"
    jl(day / ("rollout-2026-11-12T11-05-00-%s.jsonl" % xid), [
        {"type": "session_meta", "payload": {"id": xid, "cwd": cwd, "originator": "codex_exec"}}, item("user", "ЭКЗЕК-ШУМ")])
    eid = "019a0000-0000-7000-8000-00000000f00d"   # в response_item нет слов человека: берём event_msg
    jl(day / ("rollout-2026-11-12T11-09-00-%s.jsonl" % eid), [
        {"type": "session_meta", "payload": {"id": eid, "cwd": cwd}}, item("assistant", "только-ответ"),
        {"type": "event_msg", "payload": {"type": "user_message", "message": "Вопрос из event"}},
        {"type": "event_msg", "payload": {"type": "agent_message", "message": "Ответ из event"}}])


def check_places(py, env, tmp, home):
    def refused(path, *extra):
        code, _ = run([py, str(HERE / "install.py"), "--vault", str(path)] + list(extra), env)
        return code != 0 and not (Path(path) / ".mozg").exists()

    (tmp / "ssh-vault/.ssh").mkdir(parents=True)
    check(refused(home / "desktop" / "мозг"), "путь на Рабочем столе отклонён (в любом регистре)")
    check(refused(home) and refused(tmp), "домашняя папка и папка над ней отклонены")
    check(refused(home / ".claude" / "мозг", "--force") and refused(home / "Library" / "x", "--force"),
          "скрытые папки и Library отклонены даже с --force")
    check(refused(tmp / "ssh-vault", "--force"), "папка с .ssh отклонена даже с --force")
    check(refused(home / "OneDrive" / "мозг") and refused(home / "Library" / "CloudStorage" / "Box" / "x")
          and refused(tmp / "Yandex.Disk" / "x") and refused(tmp / "Облако Mail.Ru" / "x") and refused(tmp / "My Drive" / "x"),
          "облачные папки отклонены")


def check_github(py, env, tmp):
    if sys.platform == "win32":
        return
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "gh"   # подделка gh: настоящий gh и интернет не нужны
    fake.write_text("#!%s\nimport os, subprocess, sys\na = sys.argv[1:3]\n"
                    "if a == ['repo', 'create']:\n    subprocess.call(['git', 'remote', 'add', 'origin', os.environ['GH_FAKE_BARE']])\n"
                    "if a == ['repo', 'view']:\n    print(os.environ['GH_FAKE_VIS'])\n" % sys.executable, encoding="utf-8")
    fake.chmod(0o755)
    for vis in ("PUBLIC", "PRIVATE"):
        bare, vault = tmp / (vis + ".git"), tmp / ("gh-" + vis)
        subprocess.run(["git", "init", "--bare", str(bare)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        e = dict(env, PATH=str(bin_dir) + os.pathsep + env["PATH"], GH_FAKE_BARE=str(bare), GH_FAKE_VIS=vis)
        code, out = run([py, str(HERE / "install.py"), "--vault", str(vault), "--github", "x"], e)
        refs = git(bare, e, "for-each-ref")
        if vis == "PUBLIC":
            check(code != 0 and not git(vault, e, "remote") and not refs and not (vault / ".mozg/remote-ok").exists(),
                  "публичный репозиторий: связь убрана, на GitHub ничего не отправлено")
        else:
            ok = (vault / ".mozg/remote-ok").read_text(encoding="utf-8").strip() if (vault / ".mozg/remote-ok").exists() else ""
            check(code == 0 and ok == str(bare) and "refs/heads/main" in refs, "приватный репозиторий: проверка пройдена, первая копия отправлена")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="mozg-selftest-")).resolve()
    home, vault, bare = tmp / "home", tmp / "vault", tmp / "origin.git"
    env = dict(os.environ, MOZG_HOME=str(home), PYTHONIOENCODING="utf-8", GIT_TERMINAL_PROMPT="0")
    py = sys.executable
    try:
        make_home(home)
        subprocess.run(["git", "init", "--bare", str(bare)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        code, out = run([py, str(HERE / "install.py"), "--vault", str(vault)], env)
        check(code == 0 and (vault / ".mozg/sync.py").exists() and (vault / ".git").exists(), "установка в чистую папку")
        check_places(py, env, tmp, home)
        check_github(py, env, tmp)
        git(vault, env, "remote", "add", "origin", str(bare))
        (vault / "Своя заметка.md").write_text("ключ: %s\n" % KEY, encoding="utf-8")  # проверка «страховки» перед коммитом
        (vault / "старый.txt").write_bytes("ключ: ".encode("cp1251") + KEY.encode("ascii"))  # не UTF-8: проверить нельзя
        (vault / "tool.py").write_text('x = "%s"\n' % KEY, encoding="utf-8")        # любое расширение проверяется
        (vault / "note [ab].txt").write_text("обычный текст\n", encoding="utf-8")  # имя похоже на шаблон git
        (vault / "note a.txt").write_bytes("ключ: ".encode("cp1251") + KEY.encode("ascii"))
        (vault / "utf16.md").write_text("ключ: " + KEY, encoding="utf-16")
        (vault / "nul.md").write_bytes(b"text\0" + KEY.encode("ascii"))
        (vault / "pic.png").write_bytes(b"\x89PNG\0\0" + KEY.encode("ascii"))         # вложение: добавляется как есть
        outside = tmp / "outside.txt"
        outside.write_text("секрет %s\n" % KEY, encoding="utf-8")
        try:
            os.symlink(str(outside), str(vault / "ссылка.md"))
            has_link = True
        except (OSError, NotImplementedError):
            has_link = False

        sync = [py, str(vault / ".mozg/sync.py")]
        code, out = run(sync, env, cwd=str(vault))
        check(code == 1 and "не проверен на приватность" in out and not git(bare, env, "for-each-ref"),
              "без .mozg/remote-ok отправки нет")
        (vault / ".mozg/remote-ok").write_text(str(bare) + "\n", encoding="utf-8")
        code, out = run(sync, env, cwd=str(vault))
        check(code == 0, "круг синхронизации прошёл (код %d)" % code)
        check((vault / ".mozg/secret_filter.py").read_bytes() == (HERE / "secret_filter.py").read_bytes(), "скрипты в .mozg фильтр не портит")
        if code:
            print(out)
        check("Ошибка выгрузки" not in out and "пропущено с ошибкой: 1" in
              (vault / ".mozg/sync.log").read_text(encoding="utf-8"), "нечитаемая сессия посчитана, остальные выгружены")

        notes = sorted((vault / "Чаты/мой-проект").glob("*.md"))
        names = [n.name for n in sorted(vault.glob("Чаты/*/*.md"))]
        check(len(notes) == 5 and any("(id aaaa1111)" in n for n in names) and any("(id codex-" in n and n.startswith("2026-11-12 ") for n in names),
              "заметки Claude Code и Codex лежат в Чаты/<проект> с правильными именами")
        body = "\n".join(n.read_text(encoding="utf-8") for n in notes)
        check("Второй вопрос" in body and "ГОТОВО-ОТВЕТ" in body and "**Я** · " in body and "**Codex** · " in body,
              "реплики человека и ассистента на месте")
        noise = [w for w in ("МЫСЛИ-ШУМ", "ТУЛ-ШУМ", "РЕЗУЛЬТАТ-ШУМ", "НАПОМИНАНИЕ-ШУМ", "/clear", "МЕТА-ШУМ",
                             "БОКОВАЯ-ШУМ", "ПОДАГЕНТ-ШУМ", "ШУМ-СРЕДА", "ЭКЗЕК-ШУМ") if w in body]
        check(not noise, "служебный шум вырезан" + (" (остался: %s)" % ", ".join(noise) if noise else ""))
        check(body.count("ОТВЕТ-КОДЕКСА") == 1 and body.count("Вопрос для Кодекса") == 2 and "Ответ из event" in body,
              "у Codex нет дублей; без реплик человека в response_item берётся event_msg")  # 2 = заголовок + реплика
        check(KEY not in body and PWD not in body and PHRASE not in body and "sk-a***" in body and 'password="***"' in body,
              "ключ, пароль и пароль-фраза в кавычках в заметке замаскированы")
        weird = list((vault / "Чаты/Без проекта").glob("*.md"))
        check(len(weird) == 1 and "\x00" not in weird[0].read_text(encoding="utf-8") and "Ответ странной" in weird[0].read_text(encoding="utf-8"),
              "NUL, text-объект и cwd не строка не роняют выгрузку")
        check(not any(w in n for n in names for w in (KEY, BEARER, NAKED, "sk-ant", B64, "gsk_", "SK0123")), "ключи не попали в имена файлов")
        brain = vault / "Мозг Claude"
        check((brain / "CLAUDE.md").exists() and (brain / "Память/work-proj/note.md").exists() and (brain / "AGENTS (Codex).md").exists()
              and (brain / "Память/a-proj/note.md").exists() and (brain / "Память/b-proj/note.md").exists(),
              "копия «мозга» на месте, память разных проектов не смешивается")

        log = git(vault, env, "log", "-p", "--all")
        check(not any(w in log for w in (KEY, PWD, BEARER, PHRASE)), "в истории git нет ни ключей, ни паролей (в том числе из своих файлов)")
        files = git(vault, env, "-c", "core.quotepath=off", "ls-files")
        shown = git(vault, env, "show", "HEAD:tool.py")
        check("tool.py" in files and KEY not in shown and "sk-a***" in shown, ".py с ключом закоммичен замаскированным")
        check("старый.txt" not in files and "файл старый.txt не отправлен" in (vault / ".mozg/sync.log").read_text(encoding="utf-8"),
              "текст не в UTF-8 не отправлен, в журнале сказано почему")
        check("note [ab].txt" in files and "note a.txt" not in files, "имя с [ab] не затягивает соседний файл (git --literal-pathspecs)")
        check("utf16.md" not in files and "nul.md" not in files and "pic.png" in files,
              "UTF-16 и .md с NUL не уходят, вложение .png добавляется как есть")
        if has_link:
            check(outside.read_text(encoding="utf-8") == "секрет %s\n" % KEY and git(vault, env, "ls-files", "-s", "ссылка.md").startswith("120000"),
                  "ссылка на файл вне хранилища не прочитана и не изменена, в git лежит как ссылка")
        before = git(vault, env, "rev-list", "--count", "HEAD")
        run(sync, env, cwd=str(vault))
        check(before == git(vault, env, "rev-list", "--count", "HEAD"), "второй круг не создаёт новых коммитов")
        check(git(vault, env, "rev-parse", "HEAD") == git(bare, env, "rev-parse", "main"), "коммит дошёл до репозитория-приёмника")
        code, out = run(sync + ["--status"], env, cwd=str(vault))
        check(code == 0 and "Заметок в «Чаты»: 6" in out and "Последняя отправка: 20" in out, "sync.py --status отвечает")
        out = run([py, str(vault / ".mozg/export_chats.py"), "--vault", str(vault)], env)[1]
        check("Claude Code: новых 0, без изменений 4 | Codex: новых 0, без изменений 2" in out, "повторная выгрузка ничего не переписывает")
        run_names = [n.name for n in vault.glob("Чаты/*/*.md")]
        check(not any(w in n for n in run_names for w in ("gsk_", "SK0123", "Ab1+")), "новые форматы ключей не попали в имена файлов")

        # копия «мозга»: после клона файл новее источника, но отличается - должен перезаписаться
        mine = vault / "Мозг Claude/CLAUDE.md"
        mine.write_text("чужое содержимое после клона\n", encoding="utf-8")
        run([py, str(vault / ".mozg/export_chats.py"), "--vault", str(vault)], env)
        check(mine.read_text(encoding="utf-8") == "Правила моего мозга\n", "CLAUDE.md после клона перезаписан (сравнение по содержимому)")

        # заметка-ссылка: ссылка удаляется, пишется обычный файл, цель не меняется
        if has_link:
            target = tmp / "outside2.md"
            target.write_text("цель\n", encoding="utf-8")
            os.utime(str(target), (time.time() - 86400, time.time() - 86400))
            note = next(vault.glob("Чаты/мой-проект/*(id aaaa1111).md"))
            note.unlink()
            os.symlink(str(target), str(note))
            run([py, str(vault / ".mozg/export_chats.py"), "--vault", str(vault)], env)
            check(not note.is_symlink() and note.is_file() and target.read_text(encoding="utf-8") == "цель\n",
                  "заметка-ссылка заменена обычным файлом, цель ссылки не тронута")

        # адрес отправки: другой pushurl не проходит проверку
        git(vault, env, "remote", "set-url", "--push", "origin", str(tmp / "other.git"))
        code, out = run(sync, env, cwd=str(vault))
        git(vault, env, "config", "--unset", "remote.origin.pushurl")
        check(code == 1 and "не проверен на приватность" in out, "чужой адрес отправки (pushurl) блокирует push")

        # конфликт двух компьютеров: удалено на одном, изменено на другом
        (vault / "общая.md").write_text("версия 1\n", encoding="utf-8")
        run(sync, env, cwd=str(vault))
        other = tmp / "other-clone"
        run(["git", "clone", "-q", str(bare), str(other)], env)
        git(other, env, "rm", "-q", "общая.md")
        git(other, env, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "-m", "удалил")
        git(other, env, "push", "-q", "origin", "HEAD")
        (vault / "общая.md").write_text("версия 2\n", encoding="utf-8")
        code, out = run(sync, env, cwd=str(vault))
        check(code == 0 and "push OK" in out and git(vault, env, "rev-parse", "HEAD") == git(bare, env, "rev-parse", "main")
              and (vault / "общая.md").read_text(encoding="utf-8") == "версия 2\n", "конфликт «удалено/изменено» между компьютерами: версия этого компьютера победила, push OK")

        lock = vault / ".git/index.lock"
        lock.write_text("", encoding="utf-8")
        run(sync, env, cwd=str(vault))
        check(lock.exists(), "свежий index.lock: круг пропущен, замок не тронут")
        old = time.time() - 40 * 60
        os.utime(str(lock), (old, old))
        code, out = run(sync, env, cwd=str(vault))
        check(code == 0 and not lock.exists() and "index.lock" in out, "старый index.lock снят")

        check(run([py, str(HERE / "secret_filter.py"), "--self-test"], env)[0] == 0, "встроенные проверки фильтра секретов (и скорость)")
        code, out = run([py, str(vault / ".mozg/schedule.py"), "install", "--dry-run"], env)
        check(code == 0 and "sync.py" in out, "расписание: пробная установка (--dry-run) работает")
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("\nИтог: %s" % ("всё в порядке" if all(RESULTS) else "есть ошибки"))
    return 0 if all(RESULTS) else 1


sys.exit(main())
