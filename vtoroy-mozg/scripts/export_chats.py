#!/usr/bin/env python3
"""Превращает чаты Claude Code и Codex в заметки Obsidian.

    export_chats.py [--vault ПАПКА]

Заметки лежат в <хранилище>/Чаты/<проект>/. Копия «мозга» (CLAUDE.md, память,
AGENTS.md) - в <хранилище>/Мозг Claude/. Весь текст проходит через фильтр секретов.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from secret_filter import inside, mask_secrets  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

CLAUDE_NOISE = ("<command-name>", "<command-message>", "<command-args>", "<local-command-stdout>",
                "<local-command-caveat>", "[Request interrupted")
CODEX_NOISE = ("<environment_context>", "<user_instructions>", "<permissions", "<collaboration_mode>",
               "<skill>", "<turn_aborted>", "<user_shell_command>", "<app-context>", "<apps_instructions>",
               "<plugins_instructions>", "<skills_instructions>", "<subagent_notification>",
               "<model_switch>", "<personality_spec>", "<recommended_plugins>",
               "# AGENTS.md instructions", "# Context from my IDE setup")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def home_dir():
    return Path(os.environ.get("MOZG_HOME") or Path.home())


RESERVED = {"CON", "PRN", "AUX", "NUL"} | {"COM%d" % i for i in range(1, 10)} | {"LPT%d" % i for i in range(1, 10)}


def safe_name(text, limit=60):
    """Строка, годная для имени файла в Windows и Obsidian."""
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text if isinstance(text, str) else "")
    text = re.sub(r'[\\/:*?"<>|#^\[\]]', "", re.sub(r"\s+", " ", text)).strip()
    text = text[:limit].strip(" .")
    return text + "_" if text.split(".")[0].upper() in RESERVED else text


def drop_keys(text):
    """Убирает «слова» от 16 знаков [A-Za-z0-9_.+/=-] с буквами и цифрами: ключ не попадёт в имя файла."""
    return re.sub(r"[A-Za-z0-9_.+/=\-]{16,}", lambda m: "" if re.search(r"[A-Za-z]", m.group()) and re.search(r"\d", m.group())
                  else m.group(), text)


def parse_time(ts):
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except (ValueError, AttributeError):
        return None


def project_of(cwd):
    parts = [p for p in re.split(r"[\\/]", cwd if isinstance(cwd, str) else "") if p]
    return safe_name(parts[-1]) if parts else "Без проекта"


def read_jsonl(path):
    """Строки jsonl как словари; битые строки пропускаются."""
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj


def text_blocks(content, noise):
    """Человеческий текст из content (строка или список блоков), без служебного."""
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    parts = []
    for b in content if isinstance(content, list) else []:
        if not isinstance(b, dict) or b.get("type", "text") not in ("text", "input_text", "output_text"):
            continue
        t = b.get("text")
        t = REMINDER.sub("", t).strip() if isinstance(t, str) else ""
        if t and not t.startswith(noise):
            parts.append(t)
    return "\n\n".join(parts).replace("\x00", "")


def parse_claude(path):
    """-> (id сессии, cwd, [(роль, время, текст)])."""
    cwd, msgs = None, []
    for o in read_jsonl(path):
        cwd = cwd or o.get("cwd")
        if o.get("type") not in ("user", "assistant") or o.get("isSidechain") or o.get("isMeta"):
            continue
        m = o.get("message")
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            continue
        t = text_blocks(m.get("content"), CLAUDE_NOISE)
        if t:
            msgs.append((m["role"], o.get("timestamp"), t))
    return path.stem, cwd, msgs


def parse_codex(path):
    """То же, что parse_claude, но None, если это не чат."""
    meta, resp, ev = None, [], []
    for o in read_jsonl(path):
        p = o.get("payload")
        if not isinstance(p, dict):
            continue
        kind, ptype = o.get("type"), p.get("type")
        if kind == "session_meta":
            meta = meta or p
        elif kind == "response_item" and ptype == "message" and p.get("role") in ("user", "assistant"):
            t = text_blocks(p.get("content"), CODEX_NOISE)
            if t:
                resp.append((p["role"], o.get("timestamp"), t))
        elif kind == "event_msg" and ptype in ("user_message", "agent_message"):
            t = text_blocks(p.get("message"), CODEX_NOISE)
            if t:
                ev.append(("user" if ptype == "user_message" else "assistant", o.get("timestamp"), t))
    if not meta or meta.get("originator") == "codex_exec" or meta.get("thread_source") in ("subagent", "guardian_review"):
        return None
    # response_item и event_msg - одни и те же реплики: берём один источник (где есть слова человека)
    raw = resp if any(r == "user" for r, _, _ in resp) else ev
    msgs = []
    for m in raw:
        if not msgs or msgs[-1][0] != m[0] or msgs[-1][2] != m[2]:  # повтор подряд - лишний
            msgs.append(m)
    return str(meta.get("id") or path.stem), meta.get("cwd"), msgs


def claude_files(home):
    for f in sorted((home / ".claude" / "projects").glob("**/*.jsonl")):
        if not f.name.startswith("agent-") and "subagents" not in f.parts:
            yield f


def codex_files(home):
    for sub in ("sessions", "archived_sessions"):
        yield from sorted((home / ".codex" / sub).glob("**/*.jsonl"))


def write(path, text, root):
    """Пишет обычный файл внутри хранилища; ссылку на месте заметки заменяет файлом."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not inside(path.parent, root):
        raise OSError("папка заметки - ссылка за пределы хранилища")
    if path.is_symlink():
        path.unlink()
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def write_note(vault, chats, existing, nid, source, session, cwd, msgs, src_mtime):
    """Пишет заметку; старую с тем же id (если имя сменилось) удаляет."""
    first = parse_time(msgs[0][1]) or datetime.fromtimestamp(src_mtime)
    first_user = next((t for r, _, t in msgs if r == "user"), "")
    title = drop_keys(safe_name(drop_keys(mask_secrets(first_user.split("\n", 1)[0])[0]), 200))
    title = safe_name(title) or "Без названия"
    project = safe_name(mask_secrets(project_of(cwd))[0]) or "Без проекта"
    who = "Claude" if source == "claude-code" else "Codex"
    lines = ["---", "date: %s" % first.strftime("%Y-%m-%d"), "source: " + source, "project: " + project,
             "session: " + session, "---", "", "# " + title, ""]
    for role, ts, text in msgs:
        t = parse_time(ts)
        lines += ["**%s**%s" % ("Я" if role == "user" else who, " · " + t.strftime("%H:%M") if t else ""),
                  text, ""]
    path = chats / project / ("%s %s (id %s).md" % (first.strftime("%Y-%m-%d"), title, nid))
    write(path, mask_secrets("\n".join(lines).replace("\x00", ""))[0], vault)
    old = existing.get(nid)
    if old and old != path and old.exists():
        old.unlink()
    existing[nid] = path


def export_source(vault, files, nid_of, parse, source, chats, existing, counts, key):
    for f in files:
        try:
            nid = nid_of(f)
            mt = f.stat().st_mtime
            old = existing.get(nid)
            if old and old.exists() and old.stat().st_mtime >= mt:
                counts[key + "_same"] += 1
                continue
        except Exception:
            counts["errors"] += 1
            continue
        try:
            parsed = parse(f)
            if not parsed or not parsed[2]:
                continue
            session, cwd, msgs = parsed
            write_note(vault, chats, existing, nid, source, session, cwd, msgs, mt)
            counts[key + "_new"] += 1
        except Exception:  # одна плохая сессия не должна ронять остальные
            counts["errors"] += 1


def copy_brain(vault, home):
    """Копирует CLAUDE.md, память и AGENTS.md в «Мозг Claude» (только если исходник новее)."""
    out = vault / "Мозг Claude"
    pairs = [(home / ".claude" / "CLAUDE.md", out / "CLAUDE.md"),
             (home / ".codex" / "AGENTS.md", out / "AGENTS (Codex).md")]
    for mem in sorted((home / ".claude" / "projects").glob("*/memory/*.md")):
        name = mem.parent.parent.name  # «-Users-имя-проект» -> «проект»; у двух проектов метки разные
        label = re.sub(r"^(?:[A-Za-z]-)?-?(?:Users|home)-[^-]+-", "", name).lstrip("-") or name
        pairs.append((mem, out / "Память" / (safe_name(label) or "Проект") / mem.name))
    n = errors = 0
    for src, dst in pairs:
        try:
            if not src.is_file():
                continue
            n += 1
            text = mask_secrets(src.read_text(encoding="utf-8", errors="replace").replace("\x00", ""))[0]
            # сравниваем содержимое, а не время: после клона на новом компьютере файл тоже обновится
            if not dst.is_file() or dst.is_symlink() or dst.read_bytes() != text.encode("utf-8"):
                write(dst, text, vault)
        except Exception:
            errors += 1
    return n, errors


def export(vault, home=None):
    vault, home = Path(vault), Path(home) if home else home_dir()
    chats = vault / "Чаты"
    existing = {}
    for f in chats.glob("*/*(id *).md"):
        existing[f.name.rsplit("(id ", 1)[1][:-4]] = f
    counts = dict.fromkeys(("claude_new", "claude_same", "codex_new", "codex_same", "errors"), 0)
    export_source(vault, claude_files(home), lambda f: f.stem[:8],
                  parse_claude, "claude-code",
                  chats, existing, counts, "claude")
    export_source(vault, codex_files(home), lambda f: "codex-" + re.sub(r"[^0-9a-f]", "", f.stem.lower())[-8:],
                  parse_codex, "codex", chats, existing, counts, "codex")
    counts["brain"], brain_errors = copy_brain(vault, home)
    counts["errors"] += brain_errors
    return counts


def summary(c):
    return "Claude Code: новых %d, без изменений %d | Codex: новых %d, без изменений %d | Мозг Claude: файлов %d" % (
        c["claude_new"], c["claude_same"], c["codex_new"], c["codex_same"], c["brain"]) + (
        " | пропущено с ошибкой: %d" % c["errors"] if c["errors"] else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault", default=str(Path(__file__).resolve().parent.parent))
    print(summary(export(ap.parse_args().vault)))
