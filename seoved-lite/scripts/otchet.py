#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сборка отчёта для человека из машинных находок.

Отчёт написан так, чтобы его можно было отдать владельцу бизнеса без правок:
никаких технических терминов без объяснения, сначала деньги и смысл, потом детали.

Запуск:
    python3 scripts/otchet.py рабочее/nahodki.json рабочее/stranica.json результаты/otchet.md
    ... [--роботы рабочее/roboty.json] [--название "Кофейня Утро"]
"""

import json
import os
import sys
from datetime import datetime

ZNACHKI = {"критично": "🔴", "высокий": "🟠", "средний": "🟡", "низкий": "⚪"}

OBYASNENIE = {
    "критично": "Чинить в первую очередь - без этого остальное не сработает.",
    "высокий": "Заметно влияет на результат. Взять во вторую очередь.",
    "средний": "Даёт прибавку, но не переломит ситуацию.",
    "низкий": "Мелочь для аккуратности. Можно оставить на потом.",
}


def sklonenie(chislo, odna, dve, mnogo):
    """«1 проблема», «2 проблемы», «5 проблем» - чтобы отчёт читался по-человечески."""
    n = abs(chislo) % 100
    if 11 <= n <= 14:
        return f"{chislo} {mnogo}"
    n %= 10
    if n == 1:
        return f"{chislo} {odna}"
    if 2 <= n <= 4:
        return f"{chislo} {dve}"
    return f"{chislo} {mnogo}"


def zagruzit(put):
    if put and os.path.isfile(put):
        with open(put, encoding="utf-8") as f:
            return json.load(f)
    return None


def sobrat_otchet(nahodki, fakty, roboty=None, nazvanie=None):
    d = datetime.now().strftime("%d.%m.%Y")
    istochnik = nahodki.get("источник", "-")
    spisok = nahodki.get("находки", [])
    po_prio = nahodki.get("по_приоритету", {})

    L = []
    L.append(f"# Разбор страницы: что мешает её находить")
    if nazvanie:
        L.append(f"\n**Объект:** {nazvanie}")
    L.append(f"\n**Страница:** {istochnik}")
    L.append(f"**Дата разбора:** {d}")
    L.append("")

    # --- краткая сводка ---
    kritich = po_prio.get("критично", 0)
    vysok = po_prio.get("высокий", 0)
    L.append("## Коротко")
    L.append("")
    if kritich:
        hvost = (f", и ещё {sklonenie(vysok, 'важное место', 'важных места', 'важных мест')}"
                 if vysok else "")
        L.append(f"Нашли **{sklonenie(kritich, 'проблему, которая блокирует', 'проблемы, которые блокируют', 'проблем, которые блокируют')} "
                 f"результат**{hvost}. Пока первые не закрыты, работа над текстами и продвижением денег не принесёт.")
    elif vysok:
        L.append(f"Блокирующих проблем нет. Есть **{sklonenie(vysok, 'важное место', 'важных места', 'важных мест')}**, "
                 f"которые заметно ограничивают видимость страницы в поиске и в ответах нейросетей.")
    elif spisok:
        L.append("Серьёзных проблем нет - страница в приличном состоянии. "
                 "Ниже список аккуратных улучшений.")
    else:
        L.append("Машинная проверка замечаний не нашла. Явных препятствий нет, но это не гарантия "
                 "позиций в поиске и в ответах нейросетей.")
    L.append("")

    # --- что видит робот ---
    if fakty and not fakty.get("ошибка"):
        t = fakty.get("текст", {})
        s = fakty.get("структура", {})
        sch = fakty.get("разметка_schema", {})
        z = fakty.get("загрузка", {})
        L.append("## Что робот видит на этой странице")
        L.append("")
        L.append("| Показатель | Значение |")
        L.append("|---|---|")
        L.append(f"| Заголовок окна | {fakty.get('заголовок_окна', {}).get('длина', 0)} символов |")
        L.append(f"| Краткое описание | {fakty.get('описание', {}).get('длина', 0)} символов |")
        L.append(f"| Слов текста | {t.get('слов', 0)} |")
        L.append(f"| Заголовков в тексте | {len(fakty.get('заголовки', []))} |")
        L.append(f"| Списков и таблиц | {s.get('списков', 0)} и {s.get('таблиц', 0)} |")
        L.append(f"| Картинок без подписи | {s.get('картинок_без_подписи', 0)} из {s.get('картинок', 0)} |")
        tipy = ", ".join(sch.get("типы", [])) or "нет"
        L.append(f"| Машинная карточка страницы | {tipy} |")
        if z.get("секунд_на_ответ"):
            L.append(f"| Ответ сервера | {z['секунд_на_ответ']} сек |")
        L.append("")

    # --- роботы ---
    if roboty:
        zablok = roboty.get("заблокированы", [])
        L.append("## Пускает ли сайт роботов нейросетей")
        L.append("")
        if zablok:
            L.append("**Часть роботов сайт не пускает.** Это значит, что соответствующие "
                     "сервисы физически не могут прочитать сайт и никогда не сошлются на него:")
            L.append("")
            for r in zablok:
                L.append(f"- **{r['робот']}** - {r['зачем_нужен']}")
            L.append("")
        else:
            L.append("Запретов не найдено - роботы поиска и нейросетей могут читать сайт.")
            L.append("")
        k = roboty.get("карта_сайта", {})
        L.append(f"Карта сайта: {'есть, ' + str(k.get('адресов_внутри', 0)) + ' адресов' if k.get('есть') else 'нет'}. "
                 f"Файл-подсказка для нейросетей (llms.txt): {'есть' if roboty.get('llms_txt', {}).get('есть') else 'нет'}.")
        L.append("")

    # --- находки по приоритету ---
    if spisok:
        L.append("## Что чинить и в каком порядке")
        L.append("")
        for prio in ("критично", "высокий", "средний", "низкий"):
            gruppa = [x for x in spisok if x["приоритет"] == prio]
            if not gruppa:
                continue
            L.append(f"### {ZNACHKI[prio]} {prio.capitalize()} - {len(gruppa)} шт.")
            L.append("")
            L.append(f"*{OBYASNENIE[prio]}*")
            L.append("")
            for i, x in enumerate(gruppa, 1):
                adresat = {"оба": "поиск и нейросети", "Яндекс": "Яндекс", "нейропоиск": "нейросети"}.get(
                    x["для_кого"], x["для_кого"])
                L.append(f"**{i}. {x['что_не_так']}**  ")
                L.append(f"*Влияет на: {adresat}*")
                L.append("")
                L.append(f"{x['почему_важно']}")
                L.append("")
                L.append(f"→ **Что делать:** {x['как_чинить']}")
                L.append("")

    L.append("---")
    L.append("")
    L.append("*Разбор сделан автоматически по фактам со страницы. "
             "Проверялось: техническая доступность, структура текста, машинная разметка, "
             "готовность к цитированию нейросетями. Не проверялось: позиции по запросам, "
             "поведение посетителей, ссылочный профиль - для этого нужны данные счётчика.*")

    return "\n".join(L)


def main():
    if len(sys.argv) < 4:
        print("Как запускать: python3 scripts/otchet.py <находки.json> <факты.json> <отчёт.md> "
              "[--роботы <роботы.json>] [--название \"Имя объекта\"]")
        sys.exit(1)

    nahodki = zagruzit(sys.argv[1])
    fakty = zagruzit(sys.argv[2])
    kuda = sys.argv[3]

    roboty = None
    if "--роботы" in sys.argv:
        roboty = zagruzit(sys.argv[sys.argv.index("--роботы") + 1])
    nazvanie = None
    if "--название" in sys.argv:
        nazvanie = sys.argv[sys.argv.index("--название") + 1]

    if not nahodki:
        print("Не найден файл с находками.")
        sys.exit(2)

    tekst = sobrat_otchet(nahodki, fakty or {}, roboty, nazvanie)
    os.makedirs(os.path.dirname(os.path.abspath(kuda)), exist_ok=True)
    with open(kuda, "w", encoding="utf-8") as f:
        f.write(tekst)

    print(f"Отчёт собран: {kuda}")
    print(f"  замечаний внутри: {nahodki.get('всего_находок', 0)}")


if __name__ == "__main__":
    main()
