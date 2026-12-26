#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сканер страницы: собирает факты о странице в JSON.

Работает и с адресом сайта, и с локальным HTML-файлом.
Никаких сторонних библиотек - только стандартная поставка Python.

Запуск:
    python3 scripts/skaner.py https://example.com/page рабочее/stranica.json
    python3 scripts/skaner.py /путь/к/index.html рабочее/stranica.json
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

# Теги, содержимое которых не является видимым текстом страницы
NEVISIBLE = {"script", "style", "noscript", "template", "svg", "head"}


class SborschikFaktov(HTMLParser):
    """Проходит по HTML один раз и собирает всё, что нужно для проверки."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title_parts = []
        self.meta = {}
        self.og = {}
        self.twitter = {}
        self.canonical = None
        self.hreflang = []
        self.headings = []
        self.jsonld_raw = []
        self.images = []
        self.links = []
        self.tables = 0
        self.lists = 0
        self.paragraphs = 0
        self.scripts = 0
        self.iframes = 0
        self.text_chunks = []

        self._stack = []
        self._v_title = False
        self._v_jsonld = False
        self._v_heading = None
        self._heading_buf = []

    # --- служебное ---
    def _skryt(self):
        return any(t in NEVISIBLE for t in self._stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._stack.append(tag)

        if tag == "html":
            self.lang = a.get("lang")

        elif tag == "title":
            self._v_title = True

        elif tag == "meta":
            name = (a.get("name") or "").lower()
            prop = (a.get("property") or "").lower()
            content = a.get("content", "")
            if name:
                self.meta[name] = content
            if prop.startswith("og:"):
                self.og[prop[3:]] = content
            elif prop.startswith("article:"):
                self.meta[prop] = content
            if name.startswith("twitter:"):
                self.twitter[name[8:]] = content

        elif tag == "link":
            rel = (a.get("rel") or "").lower()
            if "canonical" in rel:
                self.canonical = a.get("href")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append({"hreflang": a["hreflang"], "href": a.get("href")})

        elif tag == "script":
            self.scripts += 1
            if (a.get("type") or "").lower() == "application/ld+json":
                self._v_jsonld = True
                self.jsonld_raw.append("")

        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._v_heading = int(tag[1])
            self._heading_buf = []

        elif tag == "img":
            self.images.append(
                {
                    "src": a.get("src") or a.get("data-src") or "",
                    "alt": a.get("alt"),
                    "loading": a.get("loading"),
                    "width": a.get("width"),
                    "height": a.get("height"),
                }
            )

        elif tag == "a":
            href = a.get("href")
            if href:
                self.links.append({"href": href, "rel": a.get("rel"), "target": a.get("target")})

        elif tag == "table":
            self.tables += 1
        elif tag in ("ul", "ol"):
            self.lists += 1
        elif tag == "p":
            self.paragraphs += 1
        elif tag == "iframe":
            self.iframes += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._v_title = False
        elif tag == "script":
            self._v_jsonld = False
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._v_heading:
            text = re.sub(r"\s+", " ", "".join(self._heading_buf)).strip()
            if text:
                self.headings.append({"level": self._v_heading, "text": text})
            self._v_heading = None
            self._heading_buf = []

        # снимаем со стека последний совпадающий тег
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == tag:
                del self._stack[i:]
                break

    def handle_data(self, data):
        if self._v_title:
            self.title_parts.append(data)
        if self._v_jsonld and self.jsonld_raw:
            self.jsonld_raw[-1] += data
        if self._v_heading:
            self._heading_buf.append(data)
        if not self._skryt():
            s = data.strip()
            if s:
                self.text_chunks.append(s)


def poluchit_html(istochnik):
    """Возвращает (html, сведения о загрузке). Источник - адрес или путь к файлу."""
    if istochnik.startswith(("http://", "https://")):
        req = urllib.request.Request(
            istochnik,
            headers={
                "User-Agent": BROWSER_UA,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "ru-RU,ru;q=0.9",
            },
        )
        nachalo = time.time()
        try:
            with urllib.request.urlopen(req, timeout=30) as otvet:
                syrye = otvet.read()
                sec = round(time.time() - nachalo, 2)
                kodirovka = otvet.headers.get_content_charset() or "utf-8"
                svedeniya = {
                    "тип": "адрес",
                    "код_ответа": otvet.status,
                    "финальный_адрес": otvet.geturl(),
                    "был_редирект": otvet.geturl().rstrip("/") != istochnik.rstrip("/"),
                    "секунд_на_ответ": sec,
                    "размер_html_кб": round(len(syrye) / 1024, 1),
                    "тип_содержимого": otvet.headers.get("Content-Type", ""),
                    "сжатие": otvet.headers.get("Content-Encoding", "нет"),
                }
        except urllib.error.HTTPError as e:
            return None, {"тип": "адрес", "код_ответа": e.code, "ошибка": f"сервер ответил {e.code}"}
        except Exception as e:
            return None, {"тип": "адрес", "ошибка": str(e)}
    else:
        if not os.path.isfile(istochnik):
            return None, {"тип": "файл", "ошибка": f"файл не найден: {istochnik}"}
        with open(istochnik, "rb") as f:
            syrye = f.read()
        kodirovka = "utf-8"
        svedeniya = {
            "тип": "файл",
            "путь": os.path.abspath(istochnik),
            "размер_html_кб": round(len(syrye) / 1024, 1),
        }

    try:
        html = syrye.decode(kodirovka, errors="replace")
    except LookupError:
        html = syrye.decode("utf-8", errors="replace")

    # уточняем кодировку по мета-тегу, если сервер соврал
    m = re.search(rb'charset=["\']?([\w\-]+)', syrye[:2048], re.I)
    if m:
        zayavlena = m.group(1).decode("ascii", "ignore").lower()
        if zayavlena not in ("utf-8", "utf8") and zayavlena != kodirovka.lower():
            try:
                html = syrye.decode(zayavlena, errors="replace")
            except LookupError:
                pass

    return html, svedeniya


def razobrat_jsonld(syrye_bloki):
    """Разбирает блоки разметки schema.org. Возвращает список объектов и список ошибок."""
    obekty, oshibki = [], []
    for i, blok in enumerate(syrye_bloki, 1):
        blok = blok.strip()
        if not blok:
            continue
        try:
            dannye = json.loads(blok)
        except json.JSONDecodeError as e:
            oshibki.append(f"блок {i}: разметка не читается ({e.msg}, позиция {e.pos})")
            continue
        elementy = dannye if isinstance(dannye, list) else [dannye]
        for el in elementy:
            if isinstance(el, dict):
                if "@graph" in el and isinstance(el["@graph"], list):
                    obekty.extend([g for g in el["@graph"] if isinstance(g, dict)])
                else:
                    obekty.append(el)
    return obekty, oshibki


def tipy_schema(obekty):
    tipy = []
    for o in obekty:
        t = o.get("@type")
        if isinstance(t, list):
            tipy.extend([str(x) for x in t])
        elif t:
            tipy.append(str(t))
    return tipy


def sobrat(istochnik):
    html, svedeniya = poluchit_html(istochnik)
    if html is None:
        return {"источник": istochnik, "загрузка": svedeniya, "ошибка": True}

    p = SborschikFaktov()
    try:
        p.feed(html)
    except Exception as e:
        svedeniya["предупреждение_разбора"] = str(e)

    tekst = " ".join(p.text_chunks)
    slova = [w for w in re.split(r"\s+", tekst) if len(w) > 1]

    bazovyy = svedeniya.get("финальный_адрес") or istochnik
    vnutrennie, vneshnie, yakorya = [], [], []
    domen = urlparse(bazovyy).netloc if bazovyy.startswith("http") else ""
    for l in p.links:
        h = l["href"].strip()
        if h.startswith("#") or h.startswith(("mailto:", "tel:", "javascript:")):
            yakorya.append(h)
            continue
        if h.startswith(("http://", "https://")):
            (vnutrennie if urlparse(h).netloc == domen else vneshnie).append(h)
        else:
            vnutrennie.append(urljoin(bazovyy, h) if domen else h)

    # alt="" (атрибут есть, но пустой) - осознанная пометка «картинка декоративная»,
    # так помечают счётчики и оформление: читалка их молча пропускает, и это верно.
    # Настоящая ошибка - когда атрибута alt нет вовсе.
    bez_alt = [i for i in p.images if i.get("alt") is None]
    jsonld, jsonld_oshibki = razobrat_jsonld(p.jsonld_raw)
    tipy = tipy_schema(jsonld)

    title = re.sub(r"\s+", " ", "".join(p.title_parts)).strip()
    opisanie = (p.meta.get("description") or "").strip()

    # даты - из разметки и мета-тегов
    daty = {}
    for o in jsonld:
        for pole in ("datePublished", "dateModified", "uploadDate"):
            if o.get(pole) and pole not in daty:
                daty[pole] = o[pole]
    for pole in ("article:published_time", "article:modified_time"):
        if p.meta.get(pole):
            daty[pole] = p.meta[pole]

    h1 = [h["text"] for h in p.headings if h["level"] == 1]

    return {
        "источник": istochnik,
        "загрузка": svedeniya,
        "язык": p.lang,
        "заголовок_окна": {"текст": title, "длина": len(title)},
        "описание": {"текст": opisanie, "длина": len(opisanie)},
        "канонический_адрес": p.canonical,
        "мета": p.meta,
        "соцсети_og": p.og,
        "hreflang": p.hreflang,
        "заголовки": p.headings,
        "h1_список": h1,
        "текст": {
            "слов": len(slova),
            "символов": len(tekst),
            "первые_400_символов": tekst[:400],
        },
        "структура": {
            "абзацев": p.paragraphs,
            "списков": p.lists,
            "таблиц": p.tables,
            "картинок": len(p.images),
            "картинок_без_подписи": len(bez_alt),
            "примеры_без_подписи": [i["src"][:120] for i in bez_alt[:5]],
            "скриптов": p.scripts,
            "фреймов": p.iframes,
        },
        "ссылки": {
            "внутренних": len(vnutrennie),
            "внешних": len(vneshnie),
            "якорей": len(yakorya),
            "примеры_внешних": vneshnie[:10],
        },
        "разметка_schema": {
            "блоков": len(p.jsonld_raw),
            "типы": tipy,
            "ошибки_разбора": jsonld_oshibki,
            "объекты": jsonld,
        },
        "даты": daty,
    }


def main():
    if len(sys.argv) < 3:
        print("Как запускать: python3 scripts/skaner.py <адрес-или-файл> <куда-сохранить.json>")
        sys.exit(1)

    istochnik, kuda = sys.argv[1], sys.argv[2]
    dannye = sobrat(istochnik)

    os.makedirs(os.path.dirname(os.path.abspath(kuda)), exist_ok=True)
    with open(kuda, "w", encoding="utf-8") as f:
        json.dump(dannye, f, ensure_ascii=False, indent=2)

    if dannye.get("ошибка"):
        print(f"Не удалось прочитать страницу: {dannye['загрузка'].get('ошибка')}")
        sys.exit(2)

    t = dannye["текст"]["слов"]
    print(f"Прочитано: {istochnik}")
    print(f"  заголовок окна: {dannye['заголовок_окна']['длина']} символов")
    print(f"  описание: {dannye['описание']['длина']} символов")
    print(f"  заголовков H1-H6: {len(dannye['заголовки'])} (из них H1: {len(dannye['h1_список'])})")
    print(f"  слов видимого текста: {t}")
    print(f"  блоков разметки schema.org: {dannye['разметка_schema']['блоков']} {dannye['разметка_schema']['типы']}")
    print(f"Факты сохранены: {kuda}")
    if t < 150 and dannye["структура"]["скриптов"] > 3:
        print("  ВНИМАНИЕ: текста почти нет, а скриптов много - страница, похоже,")
        print("  собирается в браузере. Поисковики и нейросети такой текст могут не увидеть.")


if __name__ == "__main__":
    main()
