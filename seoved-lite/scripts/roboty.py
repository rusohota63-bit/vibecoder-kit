#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Проверка «пускает ли сайт роботов»: robots.txt, sitemap.xml, llms.txt.

Главное, ради чего это нужно: сайт может молча запрещать роботам нейросетей
читать себя - тогда ни ChatGPT, ни Perplexity, ни Алиса его не процитируют
никогда, сколько ни правь тексты. Проверять это надо ДО любой другой работы.

Запуск:
    python3 scripts/roboty.py https://example.com рабочее/roboty.json
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

# Кто есть кто. «важность» = что теряем, если робот заблокирован.
ROBOTY = [
    ("YandexBot", "Яндекс - основной поиск и Алиса", "критично"),
    ("Googlebot", "Google - на его индекс опираются ChatGPT-поиск и Perplexity", "критично"),
    ("Bingbot", "Bing - источник для ChatGPT и Copilot", "критично"),
    ("OAI-SearchBot", "Поиск внутри ChatGPT - от него зависит цитирование", "критично"),
    ("ChatGPT-User", "Заход ChatGPT по ссылке из запроса пользователя", "высокая"),
    ("PerplexityBot", "Perplexity - индексация для ответов со ссылками", "высокая"),
    ("Perplexity-User", "Заход Perplexity по запросу пользователя", "высокая"),
    ("ClaudeBot", "Claude - обход сайтов Anthropic", "высокая"),
    ("Claude-User", "Заход Claude по запросу пользователя", "высокая"),
    ("Claude-SearchBot", "Поиск внутри Claude", "высокая"),
    ("GPTBot", "OpenAI, сбор данных для обучения моделей", "средняя"),
    ("Google-Extended", "Google Gemini - обучение и ответы", "средняя"),
    ("Applebot-Extended", "Apple Intelligence и Siri", "средняя"),
    ("CCBot", "Common Crawl - питает почти все открытые модели", "средняя"),
    ("anthropic-ai", "Старое имя робота Anthropic, встречается в старых robots.txt", "низкая"),
]


def skachat(adres, timeout=20):
    req = urllib.request.Request(adres, headers={"User-Agent": BROWSER_UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as o:
            return o.status, o.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:
        return None, str(e)


def bazovyy_adres(adres):
    if not adres.startswith(("http://", "https://")):
        adres = "https://" + adres
    u = urlparse(adres)
    return f"{u.scheme}://{u.netloc}"


def proverit(adres):
    baza = bazovyy_adres(adres)
    itog = {"сайт": baza}

    # --- robots.txt ---
    kod, tekst = skachat(baza + "/robots.txt")
    itog["robots_txt"] = {"код_ответа": kod, "есть": kod == 200, "размер_символов": len(tekst) if kod == 200 else 0}

    if kod == 200:
        rp = RobotFileParser()
        rp.parse(tekst.splitlines())

        dostup = []
        for imya, zachem, vazhnost in ROBOTY:
            try:
                pustit = rp.can_fetch(imya, baza + "/")
            except Exception:
                pustit = None
            dostup.append(
                {"робот": imya, "зачем_нужен": zachem, "важность": vazhnost, "пускает": pustit}
            )
        itog["роботы"] = dostup
        itog["заблокированы"] = [d for d in dostup if d["пускает"] is False]

        # общий запрет для всех
        itog["полный_запрет_для_всех"] = bool(
            re.search(r"user-agent:\s*\*\s*\n+disallow:\s*/\s*$", tekst, re.I | re.M)
        )

        karty = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", tekst)
        itog["карты_из_robots"] = karty
        itog["robots_txt_текст"] = tekst[:3000]
    else:
        itog["роботы"] = []
        itog["заблокированы"] = []
        itog["карты_из_robots"] = []
        itog["полный_запрет_для_всех"] = False

    # --- sitemap.xml ---
    adres_karty = itog["карты_из_robots"][0] if itog["карты_из_robots"] else baza + "/sitemap.xml"
    kod_k, tekst_k = skachat(adres_karty)
    ssylki = len(re.findall(r"<loc>", tekst_k)) if kod_k == 200 else 0
    vlozhennye = len(re.findall(r"<sitemap>", tekst_k)) if kod_k == 200 else 0
    itog["карта_сайта"] = {
        "адрес": adres_karty,
        "есть": kod_k == 200,
        "код_ответа": kod_k,
        "адресов_внутри": ssylki,
        "вложенных_карт": vlozhennye,
    }

    # --- llms.txt ---
    kod_l, tekst_l = skachat(baza + "/llms.txt")
    itog["llms_txt"] = {
        "есть": kod_l == 200,
        "код_ответа": kod_l,
        "размер_символов": len(tekst_l) if kod_l == 200 else 0,
    }

    return itog


def main():
    if len(sys.argv) < 3:
        print("Как запускать: python3 scripts/roboty.py <адрес-сайта> <куда-сохранить.json>")
        sys.exit(1)

    adres, kuda = sys.argv[1], sys.argv[2]
    dannye = proverit(adres)

    os.makedirs(os.path.dirname(os.path.abspath(kuda)), exist_ok=True)
    with open(kuda, "w", encoding="utf-8") as f:
        json.dump(dannye, f, ensure_ascii=False, indent=2)

    print(f"Сайт: {dannye['сайт']}")
    print(f"  robots.txt: {'есть' if dannye['robots_txt']['есть'] else 'НЕТ'}")
    zablok = dannye.get("заблокированы", [])
    if zablok:
        print(f"  ЗАБЛОКИРОВАНЫ роботы ({len(zablok)}):")
        for z in zablok:
            print(f"    - {z['робот']} [{z['важность']}] - {z['зачем_нужен']}")
    else:
        print("  заблокированных роботов не найдено")
    k = dannye["карта_сайта"]
    print(f"  карта сайта: {'есть' if k['есть'] else 'НЕТ'}, адресов внутри: {k['адресов_внутри']}")
    print(f"  llms.txt: {'есть' if dannye['llms_txt']['есть'] else 'нет'}")
    print(f"Результат сохранён: {kuda}")


if __name__ == "__main__":
    main()
