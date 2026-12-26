#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Раскладка: делает КОПИИ снимков в папки-темы под новыми человеческими именами.
Оригиналы не трогает, не двигает и не удаляет - только читает.

Вход:
  карта.json      - какой номер какому файлу соответствует
  решения.tsv     - строки вида:  номер <таб> имя-снимка <таб> Тема
  папка-архив     - куда складываем (например «Мои фото»)
  журнал.csv      - куда записать «было → стало»

Запуск:  python3 razlozhit.py <карта.json> <решения.tsv> <папка-архив> <журнал.csv>
"""

import csv
import json
import os
import re
import shutil
import sys

ZAPRESHCHENNYE = r'[\\/:*?"<>|]'


def chistoe_imya(tekst):
    """Имя файла: слова через дефис."""
    tekst = re.sub(ZAPRESHCHENNYE, "-", tekst.strip())
    tekst = re.sub(r"\s+", "-", tekst)
    tekst = re.sub(r"-{2,}", "-", tekst).strip("-.")
    return tekst[:70] or "снимок"


def chistoe_imya_papki(tekst):
    """Имя папки-темы: человеческое, с пробелами («Отпуск в горах»)."""
    tekst = re.sub(ZAPRESHCHENNYE, "-", tekst.strip())
    tekst = re.sub(r"\s+", " ", tekst).strip(" -.")
    return tekst[:60] or "Разное"


def prochitat_resheniya(put):
    resheniya = {}
    with open(put, encoding="utf-8") as f:
        for stroka in f:
            stroka = stroka.rstrip("\n")
            if not stroka.strip() or stroka.lstrip().startswith("#"):
                continue
            chasti = stroka.split("\t")
            if len(chasti) < 3:
                continue
            try:
                nomer = int(chasti[0].strip())
            except ValueError:
                continue
            resheniya[nomer] = (chistoe_imya(chasti[1]), chistoe_imya_papki(chasti[2]))
    return resheniya


def main():
    karta_put, resheniya_put, arhiv, zhurnal_put = sys.argv[1:5]

    karta = json.load(open(karta_put, encoding="utf-8"))
    resheniya = prochitat_resheniya(resheniya_put)

    po_nomeru = {}
    for list_ in karta["listy"]:
        for s in list_["snimki"]:
            po_nomeru[s["nomer"]] = s

    dubli = karta.get("dubli", {})

    schetchiki = {}
    zapisi = []
    propuszheno = []

    for nomer in sorted(resheniya):
        snimok = po_nomeru.get(nomer)
        if not snimok:
            continue
        imya_base, tema = resheniya[nomer]
        papka_temy = os.path.join(arhiv, tema)
        os.makedirs(papka_temy, exist_ok=True)

        kluch = (tema, imya_base)
        schetchiki[kluch] = schetchiki.get(kluch, 0) + 1
        rasshirenie = os.path.splitext(snimok["imya"])[1].lower()
        novoe_imya = f"{imya_base}-{schetchiki[kluch]:02d}{rasshirenie}"
        cel = os.path.join(papka_temy, novoe_imya)

        # страховка от совпадений имён внутри папки
        zapas = 1
        while os.path.exists(cel):
            zapas += 1
            novoe_imya = f"{imya_base}-{schetchiki[kluch]:02d}-{zapas}{rasshirenie}"
            cel = os.path.join(papka_temy, novoe_imya)

        try:
            shutil.copy2(snimok["put"], cel)
        except OSError as e:
            propuszheno.append(f'{snimok["put"]}: {e}')
            continue

        # проверяем, что копия действительно легла и совпала по размеру
        if os.path.getsize(cel) != snimok["razmer"]:
            propuszheno.append(f'{snimok["put"]}: копия получилась другого размера')
            os.remove(cel)
            continue

        zapisi.append({
            "bylo": snimok["put"],
            "stalo": cel,
            "tema": tema,
            "razmer": snimok["razmer"],
            "dubli_originala": ";".join(dubli.get(snimok["put"], [])),
        })

    # журнал дописываем: в нём память обо всех разборах, не только о последнем
    os.makedirs(os.path.dirname(os.path.abspath(zhurnal_put)), exist_ok=True)
    novyy = not os.path.exists(zhurnal_put) or os.path.getsize(zhurnal_put) == 0
    with open(zhurnal_put, "a", encoding="utf-8", newline="") as f:
        pisatel = csv.DictWriter(
            f, fieldnames=["bylo", "stalo", "tema", "razmer", "dubli_originala"])
        if novyy:
            pisatel.writeheader()
        pisatel.writerows(zapisi)

    po_temam = {}
    for z in zapisi:
        po_temam[z["tema"]] = po_temam.get(z["tema"], 0) + 1

    print(f"Разложено копий: {len(zapisi)}")
    for tema in sorted(po_temam, key=lambda t: -po_temam[t]):
        print(f"  {po_temam[tema]:5d}  {tema}")
    if propuszheno:
        print(f"Не удалось скопировать: {len(propuszheno)}")
        for p in propuszheno[:10]:
            print("   ", p)


if __name__ == "__main__":
    main()
