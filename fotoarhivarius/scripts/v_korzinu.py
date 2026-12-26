#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Уборка оригиналов В КОРЗИНУ (не удаление!). Файлы уходят в системную Корзину,
откуда их можно вернуть на место кнопкой «Положить обратно».

Железное правило: оригинал уходит в Корзину, только если его копия
уже лежит в архиве и совпадает с ним по размеру и по содержимому.

Запуск:
  python3 v_korzinu.py <журнал.csv> --oblast lichnoe|vsyo            # показать, что уйдёт
  python3 v_korzinu.py <журнал.csv> --oblast lichnoe|vsyo --delay    # выполнить
"""

import csv
import hashlib
import os
import subprocess
import sys

HOME = os.path.expanduser("~")

# Папки, оригиналы из которых в режиме «lichnoe» не убираем: всё, что перечислено
# в nastrojki.json (ne_trogat), и папка самого проекта.
from nastrojki import KOREN, prochitat
RABOCHIE_KORNI = prochitat()["ne_trogat"] + [KOREN]


def rabochiy(put):
    put = os.path.realpath(put)
    return any(put == k or put.startswith(k + os.sep) for k in RABOCHIE_KORNI)


def otpechatok(put):
    h = hashlib.md5()
    try:
        with open(put, "rb") as f:
            for kusok in iter(lambda: f.read(1 << 20), b""):
                h.update(kusok)
    except OSError:
        return None
    return h.hexdigest()


def v_korzinu(puti):
    """Отправляем в Корзину руками Finder - тогда работает «Положить обратно»."""
    ubrano = 0
    for i in range(0, len(puti), 100):
        pachka = puti[i:i + 100]
        spisok = ", ".join(
            'POSIX file "%s"' % p.replace("\\", "\\\\").replace('"', '\\"')
            for p in pachka
        )
        skript = 'tell application "Finder" to delete every item of {%s}' % spisok
        itog = subprocess.run(["osascript", "-e", skript],
                              capture_output=True, text=True)
        if itog.returncode != 0:
            print("  Не удалось убрать пачку:", itog.stderr.strip()[:200])
        else:
            ubrano += len(pachka)
    return ubrano


def main():
    zhurnal_put = sys.argv[1]
    oblast = "lichnoe"
    if "--oblast" in sys.argv:
        oblast = sys.argv[sys.argv.index("--oblast") + 1]
    delat = "--delay" in sys.argv

    kandidaty = []
    ne_proshli = []

    with open(zhurnal_put, encoding="utf-8") as f:
        for stroka in csv.DictReader(f):
            kopiya = stroka["stalo"]
            original = stroka["bylo"]

            if not os.path.exists(kopiya):
                ne_proshli.append((original, "копии нет в архиве"))
                continue
            if not os.path.exists(original):
                continue
            if os.path.getsize(kopiya) != os.path.getsize(original):
                ne_proshli.append((original, "копия отличается по размеру"))
                continue
            if otpechatok(kopiya) != otpechatok(original):
                ne_proshli.append((original, "копия отличается по содержимому"))
                continue

            semya = [original]
            if stroka.get("dubli_originala"):
                semya += [d for d in stroka["dubli_originala"].split(";") if d]

            for put in semya:
                if not os.path.exists(put):
                    continue
                if oblast == "lichnoe" and rabochiy(put):
                    continue
                kandidaty.append(put)

    kandidaty = sorted(set(kandidaty))

    print(f"Область уборки: {'только личные папки' if oblast == 'lichnoe' else 'все папки'}")
    print(f"Готово к переносу в Корзину: {len(kandidaty)} файлов")
    if ne_proshli:
        print(f"Оставлено на месте (копия не подтвердилась): {len(ne_proshli)}")
        for put, prichina in ne_proshli[:5]:
            print(f"   {prichina}: {put}")

    if not delat:
        print("\nЭто предпросмотр. Ничего не тронуто.")
        for p in kandidaty[:15]:
            print("   ", p.replace(HOME, "~"))
        if len(kandidaty) > 15:
            print(f"    … и ещё {len(kandidaty) - 15}")
        return

    ubrano = v_korzinu(kandidaty)
    print(f"\nПеренесено в Корзину: {ubrano}")
    print("Вернуть можно так: открыть Корзину, правой кнопкой по файлу → «Положить обратно».")


if __name__ == "__main__":
    main()
