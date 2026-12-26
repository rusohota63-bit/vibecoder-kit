#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Контактные листы: склеивает найденные снимки в обзорные листы по 25 штук,
чтобы агент смотрел их пачками, а не по одному.

Заодно убирает дубликаты: один и тот же снимок, лежащий в разных местах,
попадёт в архив ровно один раз.

Запуск:  python3 listy.py <инвентарь.json> <папка_для_листов> <карта.json>
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

KOLONOK = 5
RYADOV = 5
TAYL = 260            # сторона миниатюры
OTSTUP = 6
SHAPKA = 34           # полоска сверху листа с названием папки-источника
FON = (24, 24, 27)
FON_TAYLA = (39, 39, 42)

# Форматы, которые Pillow сам не открывает - конвертируем средствами macOS
CHEREZ_SIPS = {".heic", ".heif", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2"}


def shrift(razmer, zhirnyy=False):
    kandidaty = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if zhirnyy
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf",
    ]
    for put in kandidaty:
        if os.path.exists(put):
            try:
                return ImageFont.truetype(put, razmer)
            except OSError:
                continue
    return ImageFont.load_default()


def vybrat_luchshiy(gruppa):
    """Из нескольких копий одного снимка берём самую 'настоящую':
    не из выгрузки чата, покрупнее, с более коротким путём."""
    def ves(f):
        musor = ("ChatExport", "Telegram Desktop", "Telegram Lite", "WhatsApp")
        shtraf = 1 if any(m in f["put"] for m in musor) else 0
        return (shtraf, -f["razmer"], len(f["put"]))
    return sorted(gruppa, key=ves)[0]


def ubrat_dublikaty(fayly):
    po_otpechatku = {}
    bez_otpechatka = []
    for f in fayly:
        if f.get("otpechatok"):
            po_otpechatku.setdefault(f["otpechatok"], []).append(f)
        else:
            bez_otpechatka.append(f)
    unikalnye = []
    dubli = {}
    for otp, gruppa in po_otpechatku.items():
        luchshiy = vybrat_luchshiy(gruppa)
        unikalnye.append(luchshiy)
        ostalnye = [g["put"] for g in gruppa if g["put"] != luchshiy["put"]]
        if ostalnye:
            dubli[luchshiy["put"]] = ostalnye
    unikalnye.extend(bez_otpechatka)
    return unikalnye, dubli


def otkryt_kartinku(put, rasshirenie, vremennaya_papka):
    if rasshirenie in CHEREZ_SIPS:
        cel = os.path.join(vremennaya_papka, "conv.jpg")
        try:
            subprocess.run(
                ["sips", "-s", "format", "jpeg", put, "--out", cel],
                check=True, capture_output=True, timeout=60,
            )
            return Image.open(cel).convert("RGB")
        except (subprocess.SubprocessError, OSError):
            return None
    try:
        img = Image.open(put)
        img.load()
        return img.convert("RGB")
    except Exception:
        return None


def mini(img):
    kopiya = img.copy()
    kopiya.thumbnail((TAYL, TAYL), Image.LANCZOS)
    holst = Image.new("RGB", (TAYL, TAYL), FON_TAYLA)
    holst.paste(kopiya, ((TAYL - kopiya.width) // 2, (TAYL - kopiya.height) // 2))
    return holst


def main():
    inventar_put, papka_listov, karta_put = sys.argv[1], sys.argv[2], sys.argv[3]
    dannye = json.load(open(inventar_put, encoding="utf-8"))
    fayly, dubli = ubrat_dublikaty(dannye["fayly"])

    # группируем по папке-источнику: на одном листе окажутся похожие снимки
    fayly.sort(key=lambda f: (f["papka"], f["imya"]))

    os.makedirs(papka_listov, exist_ok=True)
    for staryy in os.listdir(papka_listov):
        os.remove(os.path.join(papka_listov, staryy))

    na_liste = KOLONOK * RYADOV
    shirina = KOLONOK * TAYL + (KOLONOK + 1) * OTSTUP
    vysota = SHAPKA + RYADOV * TAYL + (RYADOV + 1) * OTSTUP

    f_nomer = shrift(30, zhirnyy=True)
    f_shapka = shrift(20, zhirnyy=True)

    karta = {"listy": [], "dubli": dubli}
    nomer_fayla = 0
    nomer_lista = 0
    tekushchiy = None
    risovalka = None
    pozicii = []
    propuszheno = []

    vremennaya = tempfile.mkdtemp(prefix="fotoarhiv-")
    try:
        for f in fayly:
            img = otkryt_kartinku(f["put"], f["rasshirenie"], vremennaya)
            if img is None:
                propuszheno.append(f["put"])
                continue

            if nomer_fayla % na_liste == 0:
                if tekushchiy is not None:
                    sohranit(tekushchiy, papka_listov, nomer_lista, karta, pozicii, f_shapka)
                nomer_lista += 1
                tekushchiy = Image.new("RGB", (shirina, vysota), FON)
                risovalka = ImageDraw.Draw(tekushchiy)
                pozicii = []

            mesto = nomer_fayla % na_liste
            kol, ryad = mesto % KOLONOK, mesto // KOLONOK
            x = OTSTUP + kol * (TAYL + OTSTUP)
            y = SHAPKA + OTSTUP + ryad * (TAYL + OTSTUP)
            tekushchiy.paste(mini(img), (x, y))
            img.close()

            podpis = str(nomer_fayla + 1)
            risovalka.rectangle([x, y, x + 14 + 18 * len(podpis), y + 38], fill=(0, 0, 0))
            risovalka.text((x + 7, y + 3), podpis, fill=(255, 214, 10), font=f_nomer)

            pozicii.append({
                "nomer": nomer_fayla + 1,
                "put": f["put"],
                "papka": f["papka"],
                "imya": f["imya"],
                "razmer": f["razmer"],
                "izmenen": f["izmenen"],
            })
            nomer_fayla += 1

        if tekushchiy is not None and pozicii:
            sohranit(tekushchiy, papka_listov, nomer_lista, karta, pozicii, f_shapka)
    finally:
        shutil.rmtree(vremennaya, ignore_errors=True)

    karta["vsego_snimkov"] = nomer_fayla
    karta["propuszheno"] = propuszheno
    with open(karta_put, "w", encoding="utf-8") as f:
        json.dump(karta, f, ensure_ascii=False, indent=1)

    print(f"Снимков в работе: {nomer_fayla}")
    print(f"Листов сделано:   {nomer_lista}")
    print(f"Дубликатов убрано: {sum(len(v) for v in dubli.values())}")
    print(f"Не открылись:     {len(propuszheno)}")


def sohranit(list_img, papka, nomer, karta, pozicii, f_shapka):
    home = os.path.expanduser("~")
    papki = [os.path.relpath(p["papka"], home) for p in pozicii]
    chastaya = max(set(papki), key=papki.count) if papki else ""
    zagolovok = f"Лист {nomer:03d}  •  {chastaya}"
    ImageDraw.Draw(list_img).text((8, 8), zagolovok[:110], fill=(160, 160, 168), font=f_shapka)

    imya = f"list-{nomer:03d}.jpg"
    list_img.save(os.path.join(papka, imya), "JPEG", quality=82)
    karta["listy"].append({"list": imya, "snimki": pozicii})


if __name__ == "__main__":
    main()
