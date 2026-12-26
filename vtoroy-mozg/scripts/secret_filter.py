#!/usr/bin/env python3
"""Маскирует ключи и пароли в тексте. Только стандартная библиотека.

    secret_filter.py --scrub ФАЙЛ...        замаскировать прямо в файлах
    secret_filter.py --scrub-changed ПАПКА  проверить файлы, изменённые по git, и добавить их в индекс
    secret_filter.py --check ФАЙЛ...        код 1, если в файле есть секрет
    secret_filter.py --self-test            встроенные проверки

Значения секретов никогда не печатаются: только имя шаблона, файл и число.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

MASK = "***"
# на Windows из pythonw иначе мигают окна консоли
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
_T = r"A-Za-z0-9_\-"

# Ключи с узнаваемым началом: (имя, регулярка). Каждая начинается с буквенной приставки
# (быстрый поиск); границу слова слева проверяем отдельно. Время работы линейное.
TOKENS = [
    ("anthropic", r"sk-ant-[" + _T + r"]{20,}"),
    ("openrouter", r"sk-or-v1-[A-Za-z0-9]{20,}"),
    ("sk_key", r"sk-(?!ant-|or-v1-)[" + _T + r"]{20,}"),
    ("xai", r"xai-[A-Za-z0-9]{20,}"),
    ("groq", r"gsk_[A-Za-z0-9]{20,}"),
    ("replicate", r"r8_[A-Za-z0-9]{30,}"),
    ("perplexity", r"pplx-[A-Za-z0-9]{20,}"),
    ("notion", r"ntn_[A-Za-z0-9]{30,}"),
    ("shopify", r"shp(?:at|ss|ca)_[A-Za-z0-9]{20,}"),
    ("yandex_cloud", r"AQVN[" + _T + r"]{30,}"),
    ("yandex_iam", r"t1\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-=]{20,}"),
    ("discord", r"[MN][A-Za-z0-9]{23,28}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,}"),
    ("twilio", r"(?:SK|AC)[0-9a-f]{32}(?![0-9A-Za-z])"),
    ("github", r"gh[pousr]_[A-Za-z0-9]{36,}"),
    ("github_pat", r"github_pat_[A-Za-z0-9_]{40,}"),
    ("gitlab", r"glpat-[" + _T + r"]{20,}"),
    ("npm", r"npm_[A-Za-z0-9]{30,}"),
    ("huggingface", r"hf_[A-Za-z0-9]{30,}"),
    ("sendgrid", r"SG\.[" + _T + r"]{16,}\.[" + _T + r"]{16,}"),
    ("slack", r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    ("google_api", r"AIza[" + _T + r"]{35}"),
    ("google_access", r"ya29\.[" + _T + r".]{20,}"),
    ("google_secret", r"GOCSPX-[" + _T + r"]{20,}"),
    ("google_refresh", r"1//0[" + _T + r"]{30,}"),
    ("yandex_oauth", r"y0_[" + _T + r"]{30,}"),
    ("yandex_oauth2", r"AQAAAA[" + _T + r"]{30,}"),
    ("aws", r"AKIA[0-9A-Z]{16}(?![0-9A-Z])"),
    ("stripe", r"[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"),
    ("jwt", r"eyJ[" + _T + r"]{10,}\.eyJ[" + _T + r"]{10,}\.[" + _T + r"]{10,}"),
]
_TOKENS = [(n, re.compile(p)) for n, p in TOKENS]
_TELEGRAM = re.compile(r"[0-9]{8,10}:[" + _T + r"]{35}(?![" + _T + r"])")
_URL = re.compile(r"://[^\s:/@]+:([^\s@/]{3,})@")
_PEM_HEAD = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
_PEM_END = re.compile(r"-----END [A-Z0-9 ]*PRIVATE KEY-----")
PEM_MAX = 20000

# Общие шаблоны «слово + значение». Ищем слово через str.find, дальше разбираем на месте
# и после разбора прыгаем за найденное, поэтому время линейное.
# Значение: в кавычках целиком или без кавычек от 6 символов, длина не ограничена.
_VAL = r"(?:\"([^\"\n]{6,})\"|'([^'\n]{6,})'|«([^»\n]{6,})»|([^\s\"'`<>(),;«»]{6,}))"
# после «пароль / password / pin» и разделителя прячем остаток строки (до кавычки, запятой, ; или 200 знаков)
_PVAL = r"(?:\"([^\"\n]+)\"|'([^'\n]+)'|«([^»\n]+)»|([^\n\"',;«]{1,200}))"
_ASSIGN = re.compile(
    r"(?i)(password|passwd|pwd|pass|secret|token|api_key|apikey|api-key|access_key|private_key|"
    r"client_secret|пароль|токен|ключ)[\"']?[ \t]*[:=][ \t]*" + _VAL)
_PHRASE = re.compile(
    r"(?i)(?<![\w])(парол[ьяюеи]\w*|password|passwd|pwd|пин-?код|pin)(?![\w])[^\n]{0,20}?"
    r"(?:[:=—–-]|(?<![\w])(?:is|это)(?![\w]))[ \t]*" + _PVAL)
_WORD = re.compile(r"(?i)(?<![\w])(парол[ьяюеи]\w*|password)[ \t]+()()()([^\s\"'`<>,;]{6,})")  # «пароль Qw3rty9»
_FLAG = re.compile(r"(?i)(?<![\w-])(--(?:password|passwd|pwd|token|secret|api-?key))[ \t]+" + _VAL)
_BEARER = re.compile(r"(?i)(bearer)[ \t]+()()()([A-Za-z0-9._~+/=\-]{16,})")
_BASIC = re.compile(r"(?i)authorization[ \t]*:[ \t]*(basic)[ \t]+()()()([A-Za-z0-9+/=_\-]{12,})")
_ASSIGN_WORDS = ("password", "passwd", "pwd", "pass", "secret", "token", "api_key", "apikey", "api-key",
                 "access_key", "private_key", "client_secret", "пароль", "токен", "ключ")
_PHRASE_WORDS = ("парол", "password", "passwd", "pwd", "пин", "pin")
_GENERIC = [(_ASSIGN, _ASSIGN_WORDS, "assignment"), (_PHRASE, _PHRASE_WORDS, "password_phrase"),
            (_WORD, ("парол", "password"), "password_word"), (_FLAG, ("--",), "password_flag"),
            (_BEARER, ("bearer",), "bearer"), (_BASIC, ("authorization",), "basic")]

_NOT_SECRET = re.compile(
    r"(?i)^(?:x{4,}|\.{3,}|\$.*|%\w+%|your[_-].*|example.*|changeme|none|null|true|false|undefined|"
    r"redacted|test|dummy|placeholder|process\.env.*|os\.environ.*|getenv.*)$")


# Только эти файлы в .mozg добавляются без фильтра: это сами скрипты скилла.
OWN_SCRIPTS = {".mozg/" + n for n in ("secret_filter.py", "export_chats.py", "sync.py", "schedule.py", "install.py")}

def _is_secret(name, value, quoted, key):
    """Лишняя проверка для общих шаблонов, чтобы не портить обычный текст."""
    if MASK in value or _NOT_SECRET.match(value):
        return False
    if name == "basic":
        return True
    if name == "bearer":
        return bool(re.search(r"[0-9]", value))
    if name == "password_phrase":  # после явного «пароль:» прячем всё, где есть цифра или символ (или кавычки)
        if not quoted and value[-1] in "=:":
            return False  # дальше идёт «password="…"»: его разберёт шаблон «имя=значение»
        return quoted or bool(re.search(r"[0-9]|[^A-Za-zА-Яа-яЁё\s.,!?'\-]", value))
    if name == "password_word":
        return bool(re.search(r"[0-9]|[^A-Za-zА-Яа-яЁё.,!?]", value)) and value[-1] not in "=:"
    if value[0] in "/.~{[|" or value[-1] in "=:" or not re.search(r"[A-Za-z0-9]", value):
        return False
    if re.search(r"[А-Яа-яЁё]", value):
        return False
    if re.fullmatch(r"[A-Za-z_]+(?:\.[A-Za-z_]+)+", value):
        return False  # settings.token
    if value.lower() in ("bearer", "basic", "digest"):
        return False
    if not quoted and re.fullmatch(r"[A-Za-z]+", value):
        # слово без цифр: пароль только в явном «password=слово»
        return bool(re.search(r"(?i)pass|pwd", key))
    return True


def _mask_value(value, full):
    return value[:4] + MASK if len(value) >= 16 and not full and not re.search(r"\s", value) else MASK


def _spans(text):
    low = text.lower()
    if len(low) != len(text):  # редкие буквы, у которых lower() меняет длину
        low = "".join(c.lower() if len(c.lower()) == 1 else c for c in text)
    found = []  # (начало, конец, имя, полностью_скрыть)
    for name, rx in _TOKENS:
        for m in rx.finditer(text):
            if m.start() == 0 or not text[m.start() - 1].isalnum():
                found.append((m.start(), m.end(), name, False))
    pos = 0
    for m in _PEM_HEAD.finditer(text):  # закрытый ключ: до END (не дальше 20 КБ), иначе до конца строки
        if m.start() < pos:
            continue
        i = text.find("-----END ", m.end(), m.end() + PEM_MAX)
        e = _PEM_END.match(text, i) if i != -1 else None
        if e:
            pos = e.end()
        else:
            nl = text.find("\n", m.end())
            pos = len(text) if nl == -1 else nl
        found.append((m.start(), pos, "private_key", True))
    if ":" in text:
        for m in _TELEGRAM.finditer(text):
            if m.start() == 0 or not (text[m.start() - 1].isalnum() or text[m.start() - 1] in "_-"):
                found.append((m.start(), m.end(), "telegram_bot", False))
    if "://" in text:
        for m in _URL.finditer(text):
            found.append((m.start(1), m.end(1), "url_password", True))
    for rx, words, name in _GENERIC:
        for w in words:
            i = low.find(w)
            while i != -1:
                m = rx.match(text, i)
                nxt = i + 1
                if m:
                    nxt = max(m.end(), nxt)  # за найденное не лезем: так время остаётся линейным
                    g = next((k for k in range(2, 6) if m.group(k)), None)
                    if g:
                        end = m.end(g)
                        if g == 5 and name == "password_phrase":
                            end = m.start(g) + len(m.group(g).rstrip(" \t"))
                        if end > m.start(g) and _is_secret(name, text[m.start(g):end], g < 5, m.group(1)):
                            full = bool(re.search(r"(?i)pass|pwd|pin|парол", m.group(1)))
                            found.append((m.start(g), end, name, full))
                i = low.find(w, nxt)
    return found


def mask_secrets(text):
    """Возвращает (замаскированный_текст, список_имён_сработавших_шаблонов)."""
    spans = [s for s in _spans(text) if MASK not in text[s[0]:s[1]]]
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    out, hits, pos = [], [], 0
    for start, end, name, full in spans:
        if start < pos:
            continue  # внутри уже найденного
        out.append(text[pos:start])
        out.append(_mask_value(text[start:end], full))
        hits.append(name)
        pos = end
    out.append(text[pos:])
    return "".join(out), hits


MAX_SIZE = 50 * 1024 * 1024
# вложения Obsidian: добавляются как есть; всё остальное считается текстом и проверяется
BINARY = {"png", "jpg", "jpeg", "gif", "webp", "heic", "heif", "bmp", "ico", "tiff", "mp3", "m4a", "wav", "ogg",
          "flac", "mp4", "mov", "webm", "mkv", "pdf", "zip", "docx", "xlsx", "pptx", "pages", "numbers",
          "woff", "woff2", "ttf", "otf"}


def git_out(repo, *args):
    r = subprocess.run(("git", "--literal-pathspecs") + args, cwd=str(repo), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=120, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError("git %s не сработал" % args[0])
    return r.stdout


def changed_paths(repo):
    """Пути, которые git видит изменёнными, новыми или удалёнными (относительно репозитория)."""
    parts = git_out(repo, "status", "--porcelain", "-z", "--untracked-files=all").decode("utf-8", "replace").split("\0")
    paths, i = [], 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if entry[0] in "RC" and i < len(parts):  # после переименования идёт старое имя
            paths.append(parts[i])
            i += 1
    return paths


def inside(path, root):
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except ValueError:
        return False


def scrub_file(path, root=None):
    """Маскирует файл на месте. Возвращает список сработавших шаблонов.
    Ссылки не читаются и не пишутся; с root пишем только внутри этой папки. Ошибки чтения - исключением."""
    path = Path(path)
    if path.is_symlink() or (root is not None and not inside(path, root)):
        return []
    data = path.read_bytes()
    if b"\0" in data:
        raise UnicodeDecodeError("utf-8", b"", 0, 1, "NUL")  # двоичное содержимое в текстовом файле
    clean, hits = mask_secrets(data.decode("utf-8"))
    if hits:
        path.write_bytes(clean.encode("utf-8"))
    return hits


def stage_checked(repo, skipped=None):
    """Маскирует изменённые файлы и добавляет в индекс только проверенные.
    Файлы, которые проверить нельзя, не добавляются: их пути и причины - в список skipped.
    Возвращает {файл: [шаблоны]}. Любая неожиданная ошибка - исключением."""
    repo = Path(repo)
    skipped = skipped if skipped is not None else []
    found, to_add = {}, []
    for rel in changed_paths(repo):
        f = repo / rel
        if f.is_symlink() or not f.exists():
            to_add.append(rel)  # ссылка (git хранит только путь цели) или удаление
            continue
        if f.is_dir():
            skipped.append((rel, "вложенный репозиторий"))
            continue
        if rel.replace("\\", "/") in OWN_SCRIPTS and not f.is_symlink():
            to_add.append(rel)  # наши же скрипты: в них шаблоны секретов выглядят как пароли, портить их нельзя
            continue
        if f.suffix.lower().lstrip(".") in BINARY:
            to_add.append(rel)  # вложение: картинка, pdf, аудио
            continue
        try:
            if not inside(f, repo):
                skipped.append((rel, "путь идёт через ссылку за пределы хранилища"))
                continue
            if f.stat().st_size > MAX_SIZE:
                skipped.append((rel, "больше 50 МБ"))
                continue
            hits = scrub_file(f, repo)
        except UnicodeDecodeError:
            skipped.append((rel, "не UTF-8"))
            continue
        except OSError as e:
            skipped.append((rel, "нет доступа: %s" % type(e).__name__))
            continue
        if hits:
            found[rel] = hits
        to_add.append(rel)
    for i in range(0, len(to_add), 100):
        git_out(repo, "add", "--", *to_add[i:i + 100])
    return found


def _report(path, hits):
    names = sorted(set(hits))
    print("%s: %s" % (path, ", ".join("%s×%d" % (n, hits.count(n)) for n in names)))


def self_test():
    k = lambda *p: "".join(p)  # ключи собираем из кусков, чтобы файл не содержал настоящих
    a40 = "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op8Qr9St0Uv1Wx2Yz3"
    sec = {
        "anthropic": k("sk-", "ant-", "api03-", "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op"),
        "openrouter": k("sk-", "or-v1-", "0123456789abcdef0123456789abcdef"),
        "sk_key": k("sk-", "proj-", "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op"),
        "xai": k("xa", "i-", a40),
        "telegram_bot": k("1234567890", ":", "A" * 35),
        "github": k("gh", "p_", "a1B2" * 9),
        "gitlab": k("gl", "pat-", a40[:25]),
        "npm": k("np", "m_", a40[:36]),
        "huggingface": k("h", "f_", a40[:34]),
        "sendgrid": k("S", "G.", "Ab1Cd2Ef3Gh4Ij5Kl6", ".", "Mn7Op8Qr9St0Uv1Wx2"),
        "slack": k("xo", "xb-", "1234567890-abcdefghij"),
        "google_api": k("AI", "za", "S" * 35),
        "google_access": k("ya", "29.", "a0Ab1Cd2Ef3Gh4Ij5Kl6Mn"),
        "google_secret": k("GOC", "SPX-", "Ab1Cd2Ef3Gh4Ij5Kl6Mn7"),
        "google_refresh": k("1/", "/0", a40),
        "yandex_oauth": k("y", "0_", a40),
        "yandex_oauth2": k("AQAA", "AA", a40),
        "aws": k("AK", "IA", "ABCDEFGHIJKLMNOP"),
        "stripe": k("sk", "_test_", "Ab1Cd2Ef3Gh4Ij5Kl6"),
        "jwt": k("ey", "Jhbgcioij12345", ".", "ey", "Jzdwiioij12345", ".", "abcdef123456"),
        "url_password": k("postgres://user:", "S3cr3tPw", "@host/db"),
        "private_key": k("-----BEGIN ", "PRIVATE KEY-----\nMIIEvQIBADANBg\n-----END ", "PRIVATE KEY-----"),
        "assignment": k("pass", "word=", "hunter", "42zz"),
        "bearer": k("Authorization: Bear", "er ", "abcdef0123456789xyz"),
        "password_phrase": k("пароль от почты: ", "Qw3rty", "Zx9"),
        "password_phrase ": k("мой пар", "оль — ", "Qw3rty", "Zx9"),
        "password_flag": k("tool --pass", "word ", "Qw3rty", "Zx9"),
        "quoted": (k("pass", 'word="alpha bravo charlie delta"'), "alpha bravo"),
        "groq": k("gs", "k_", a40[:25]),
        "replicate": k("r", "8_", a40[:34]),
        "perplexity": k("pp", "lx-", a40[:25]),
        "notion": k("nt", "n_", a40[:34]),
        "shopify": k("sh", "pat_", a40[:25]),
        "yandex_cloud": k("AQ", "VN", a40),
        "yandex_iam": k("t", "1.", a40[:25], ".", a40[:25]),
        "discord": k("N", "Ab1Cd2Ef3Gh4Ij5Kl6Mn7Op8", ".", "Xy12Zq", ".", a40[:30]),
        "twilio": k("S", "K", "0123456789abcdef" * 2),
        "twilio_ac": k("A", "C", "0123456789abcdef" * 2),
        "basic": (k("Authorization: Bas", "ic ", "dXNlcjpwYXNzd29yZDEyMw=="), "dXNlcjpwYXNz"),
        "password_phrase_rest": (k("pass", "word: my s3cret phrase"), "s3cret"),
        "pin": (k("пин-код — ", "4821"), "4821"),
        "password_word": (k("пароль ", "Qw3rty", "Zx9"), "Qw3rtyZx9"),
        "long_value": (k("pass", "word=", "Ab1Cd2" * 50), "Ab1Cd2Ab1Cd2"),
        "long_quoted": (k("pass", 'word="', "Xy9 " * 60, '"'), "Xy9 Xy9"),
    }
    plain = ["слово token и слово пароль без значения", "a = b // c + 1//2", "token: required",
             "коммит " + "a1b2c3d4" * 5, "password: ***", "TOKEN=abcd***", "api_key = os.environ.get",
             "my_token_count: 1234567", "risk-assessment-framework-documentation", "the password is incorrect",
             "Bearer authentication scheme", "pin it to the top", "bypass: true", "password management", "pass" + "word:   \n", "pin:   ",
             "пароль: не передавайте никому", "Authorization: Basic"]
    bad = 0
    for name, s in sec.items():
        secret_part = None
        if isinstance(s, tuple):
            s, secret_part = s
        secret_part = secret_part or s.split(" ")[-1].split("=")[-1].split(":")[-1].strip('"')
        clean, hits = mask_secrets("до " + s + "\nпосле")
        ok = bool(hits) and secret_part not in clean and "до " in clean and "\nпосле" in clean
        again, hits2 = mask_secrets(clean)
        ok = ok and again == clean and not hits2  # идемпотентность
        print(("✅" if ok else "❌") + " фильтр: " + name.strip())
        bad += not ok
    for s in plain:
        clean, hits = mask_secrets(s)
        ok = clean == s and not hits
        print(("✅" if ok else "❌") + " обычный текст не тронут: " + s[:30])
        bad += not ok
    ok = (mask_secrets(sec["anthropic"])[0] == sec["anthropic"][:4] + MASK
          and mask_secrets("pass" + 'word="alpha bravo charlie delta"')[0] == "pass" + 'word="***"'
          and mask_secrets("password=" + "abcdef12")[0] == "password=***")
    print(("✅" if ok else "❌") + " формат маски: 4 символа + *** / только ***; фраза в кавычках скрыта целиком")
    bad += not ok
    import base64, os
    for label, blob in (("случайный base64", base64.urlsafe_b64encode(os.urandom(3_750_000)).decode()),
                        ("повторяющийся «ab-ab-…»", "ab-" * 1_700_000),
                        ("«password» и «token» подряд", "password token " * 330_000),
                        ("«password=» без пробелов", "password=" * 500_000),
                        ("2000 PEM-заголовков без конца (1 МБ)", ("-----BEGIN " + "PRIVATE KEY-----\n" + "A" * 480 + "\n") * 2000)):
        t0 = time.time()
        mask_secrets(blob)
        dt = time.time() - t0
        limit = 1 if "PEM" in label else 3
        print(("✅" if dt < limit else "❌") + " скорость на %s: %.1f с" % (label, dt))
        bad += dt >= limit
    return bad == 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    if cmd == "--self-test":
        return 0 if self_test() else 1
    if cmd == "--scrub-changed":
        try:
            skipped = []
            for f, hits in stage_checked(args[0], skipped).items():
                _report(f, hits)
            for f, why in skipped:
                print("%s: не добавлен (%s)" % (f, why))
            return 0
        except Exception as e:  # любая ошибка = отправлять нельзя
            print("Фильтр секретов сломался: %s" % type(e).__name__)
            return 2
    if cmd in ("--scrub", "--check"):
        found = 0
        for f in args:
            try:
                if cmd == "--scrub":
                    hits = scrub_file(f)
                else:
                    hits = mask_secrets(Path(f).read_text(encoding="utf-8", errors="replace"))[1]
            except (OSError, UnicodeDecodeError) as e:
                print("%s: не удалось прочитать (%s)" % (f, type(e).__name__))
                continue
            if hits:
                found += 1
                _report(f, hits)
        return 1 if cmd == "--check" and found else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
