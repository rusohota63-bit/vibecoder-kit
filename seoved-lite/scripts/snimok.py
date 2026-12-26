#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Страховка перед правкой: копия файла + журнал изменений.

Правило простое: агент НЕ трогает ни один файл сайта, пока не сделал копию.
Если что-то пошло не так - любую правку можно откатить одной командой.

Запуск:
    python3 scripts/snimok.py копия <файл> ["что собираюсь менять"]
    python3 scripts/snimok.py журнал
    python3 scripts/snimok.py вернуть <файл>
"""

import csv
import os
import shutil
import sys
from datetime import datetime

KORNI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KOPII = os.path.join(KORNI, "рабочее", "копии")
ZHURNAL = os.path.join(KORNI, "рабочее", "zhurnal-pravok.csv")


def zapisat_v_zhurnal(strochka):
    novyy = not os.path.isfile(ZHURNAL)
    os.makedirs(os.path.dirname(ZHURNAL), exist_ok=True)
    with open(ZHURNAL, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if novyy:
            w.writerow(["когда", "действие", "файл", "копия", "комментарий"])
        w.writerow(strochka)


def sdelat_kopiyu(put, kommentariy=""):
    if not os.path.isfile(put):
        print(f"Файла нет: {put}")
        return 1
    metka = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    papka = os.path.join(KOPII, metka)
    os.makedirs(papka, exist_ok=True)
    kuda = os.path.join(papka, os.path.basename(put))
    shutil.copy2(put, kuda)
    zapisat_v_zhurnal([metka, "копия", os.path.abspath(put), kuda, kommentariy])
    print(f"Копия сделана: {kuda}")
    return 0


def pokazat_zhurnal():
    if not os.path.isfile(ZHURNAL):
        print("Журнал пуст - правок ещё не было.")
        return 0
    with open(ZHURNAL, encoding="utf-8") as f:
        stroki = list(csv.reader(f))
    if len(stroki) < 2:
        print("Журнал пуст - правок ещё не было.")
        return 0
    print(f"Записей в журнале: {len(stroki) - 1}\n")
    for s in stroki[1:][-20:]:
        print(f"  {s[0]}  {s[1]:8}  {os.path.basename(s[2])}")
        if s[4]:
            print(f"              {s[4]}")
    return 0


def vernut(put):
    if not os.path.isfile(ZHURNAL):
        print("Копий не найдено.")
        return 1
    with open(ZHURNAL, encoding="utf-8") as f:
        stroki = list(csv.reader(f))[1:]
    celevoy = os.path.abspath(put)
    podhodyashchie = [s for s in stroki if s[1] == "копия" and s[2] == celevoy and os.path.isfile(s[3])]
    if not podhodyashchie:
        print(f"Копия для {put} не найдена.")
        return 1
    poslednyaya = podhodyashchie[-1]
    shutil.copy2(poslednyaya[3], celevoy)
    metka = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    zapisat_v_zhurnal([metka, "откат", celevoy, poslednyaya[3], f"вернули состояние от {poslednyaya[0]}"])
    print(f"Файл возвращён к состоянию от {poslednyaya[0]}")
    return 0


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    komanda = sys.argv[1]
    if komanda == "копия":
        if len(sys.argv) < 3:
            print("Укажите файл: python3 scripts/snimok.py копия <файл> [комментарий]")
            return 1
        return sdelat_kopiyu(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    if komanda == "журнал":
        return pokazat_zhurnal()
    if komanda == "вернуть":
        if len(sys.argv) < 3:
            print("Укажите файл: python3 scripts/snimok.py вернуть <файл>")
            return 1
        return vernut(sys.argv[2])
    print(f"Не знаю команду «{komanda}». Есть: копия, журнал, вернуть")
    return 1


if __name__ == "__main__":
    sys.exit(main())
