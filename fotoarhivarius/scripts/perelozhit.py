#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Правки по живому: переложить снимки между полками, объединить полки,
убрать полку целиком. Работает с уже разложенным архивом - заново ничего
не копирует.

Файл правок - простые строки (поля через табуляцию):

  объединить <таб> Откуда        <таб> Куда
  перенести  <таб> Откуда        <таб> начало-имени,ещё-начало <таб> Куда
  удалить    <таб> Полка

«удалить» отправляет в Корзину и копии, и оригиналы - вернуть можно
кнопкой «Положить обратно».

Запуск:
  python3 perelozhit.py <правки.txt> <архив> <журнал.csv> <решения.tsv>          # показать
  python3 perelozhit.py <правки.txt> <архив> <журнал.csv> <решения.tsv> --delay  # выполнить
"""

import csv
import os
import subprocess
import sys

from nastrojki import KOREN, prochitat

# Оригиналы из этих папок «удалить» не трогает (ne_trogat в nastrojki.json и сам проект)
NE_TROGAT = prochitat()["ne_trogat"] + [KOREN]


def ne_trogat(put):
    put = os.path.realpath(put)
    return any(put == k or put.startswith(k + os.sep) for k in NE_TROGAT)


def v_korzinu(puti):
    ubrano = 0
    for i in range(0, len(puti), 100):
        pachka = [p for p in puti[i:i + 100] if os.path.exists(p)]
        if not pachka:
            continue
        spisok = ", ".join(
            'POSIX file "%s"' % p.replace("\\", "\\\\").replace('"', '\\"')
            for p in pachka
        )
        itog = subprocess.run(
            ["osascript", "-e",
             'tell application "Finder" to delete every item of {%s}' % spisok],
            capture_output=True, text=True)
        if itog.returncode != 0:
            print("  не удалось убрать пачку:", itog.stderr.strip()[:200])
        else:
            ubrano += len(pachka)
    return ubrano


def prochitat_pravki(put):
    pravki = []
    for stroka in open(put, encoding="utf-8"):
        stroka = stroka.rstrip("\n")
        if not stroka.strip() or stroka.lstrip().startswith("#"):
            continue
        pravki.append([c.strip() for c in stroka.split("\t") if c.strip() != ""])
    return pravki


def podhodit(imya_fayla, nachala):
    return any(imya_fayla.startswith(n) for n in nachala)


def main():
    pravki_put, arhiv, zhurnal_put, resheniya_put = sys.argv[1:5]
    delat = "--delay" in sys.argv

    zapisi = list(csv.DictReader(open(zhurnal_put, encoding="utf-8")))
    pravki = prochitat_pravki(pravki_put)

    peremeshcheniya = []   # (запись, новая тема)
    na_udalenie = []       # записи

    for p in pravki:
        deystvie = p[0].lower()

        if deystvie == "объединить":
            otkuda, kuda = p[1], p[2]
            for z in zapisi:
                if z["tema"] == otkuda:
                    peremeshcheniya.append((z, kuda))

        elif deystvie == "перенести":
            otkuda, nachala, kuda = p[1], [n.strip() for n in p[2].split(",")], p[3]
            for z in zapisi:
                if z["tema"] == otkuda and podhodit(os.path.basename(z["stalo"]), nachala):
                    peremeshcheniya.append((z, kuda))

        elif deystvie == "удалить":
            polka = p[1]
            for z in zapisi:
                if z["tema"] == polka:
                    na_udalenie.append(z)

        else:
            print("непонятная правка:", p)

    udalyaemye = {id(z) for z in na_udalenie}
    peremeshcheniya = [(z, t) for z, t in peremeshcheniya if id(z) not in udalyaemye]

    print(f"Переложить снимков: {len(peremeshcheniya)}")
    po_temam = {}
    for _, t in peremeshcheniya:
        po_temam[t] = po_temam.get(t, 0) + 1
    for t, n in sorted(po_temam.items(), key=lambda x: -x[1]):
        print(f"   {n:5d}  → {t}")

    kopii = [z["stalo"] for z in na_udalenie]
    vse_originaly = []
    for z in na_udalenie:
        vse_originaly.append(z["bylo"])
        if z.get("dubli_originala"):
            vse_originaly += [d for d in z["dubli_originala"].split(";") if d]
    originaly = [o for o in vse_originaly if not ne_trogat(o)]
    ostavleno = len(set(vse_originaly)) - len(set(originaly))
    if ostavleno:
        print(f"Оригиналы из папок «не трогать» останутся на месте: {ostavleno}")
    print(f"Убрать в Корзину: {len(kopii)} копий и {len(set(originaly))} оригиналов")

    if not delat:
        print("\nЭто предпросмотр. Ничего не тронуто.")
        return

    # перекладываем
    for z, tema in peremeshcheniya:
        papka = os.path.join(arhiv, tema)
        os.makedirs(papka, exist_ok=True)
        cel = os.path.join(papka, os.path.basename(z["stalo"]))
        zapas = 1
        koren, rassh = os.path.splitext(cel)
        while os.path.exists(cel):
            zapas += 1
            cel = f"{koren}-{zapas}{rassh}"
        if os.path.exists(z["stalo"]):
            os.rename(z["stalo"], cel)
        z["stalo"], z["tema"] = cel, tema

    ubrano_k = v_korzinu(kopii)
    ubrano_o = v_korzinu(sorted(set(originaly)))
    print(f"\nВ Корзину отправлено: {ubrano_k} копий, {ubrano_o} оригиналов")

    ostavshiesya = [z for z in zapisi if id(z) not in udalyaemye]
    with open(zhurnal_put, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=["bylo", "stalo", "tema", "razmer", "dubli_originala"])
        w.writeheader()
        w.writerows(ostavshiesya)

    # чистим опустевшие папки
    for imya in sorted(os.listdir(arhiv)):
        papka = os.path.join(arhiv, imya)
        if os.path.isdir(papka) and not os.listdir(papka):
            os.rmdir(papka)
            print("убрана опустевшая полка:", imya)

    print("Готово. Записей в архиве:", len(ostavshiesya))


if __name__ == "__main__":
    main()
