#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сканер фотографий: обходит личные папки пользователя и собирает список снимков.
Ничего не меняет, не двигает и не удаляет - только смотрит и считает.

Запуск:  python3 skaner.py [путь_к_файлу_инвентаря.json]
"""

import json
import os
import sys
import hashlib

HOME = os.path.expanduser("~")

# Личные папки, по которым ходим
KORNI = [
    os.path.join(HOME, "Desktop"),
    os.path.join(HOME, "Documents"),
    os.path.join(HOME, "Downloads"),
    os.path.join(HOME, "Pictures"),
]

# Расширения, которые считаем фотографиями/картинками
FOTO_RASSHIRENIYA = {
    ".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff",
    ".webp", ".bmp", ".gif", ".dng", ".cr2", ".cr3", ".nef",
    ".arw", ".raf", ".orf", ".rw2",
}

# Имена папок, в которые не заходим ни при каких условиях
ZAPRET_IMENA = {
    "Library", "node_modules", ".git", ".venv", "venv", "env",
    "__pycache__", ".cache", "Caches", ".Trash", "site-packages",
    ".next", "dist", "build", ".npm", ".nvm", ".gradle", ".m2",
    "Applications", ".DS_Store", ".claude", ".cursor", ".vscode",
    "Photo Booth Library", "vendor", ".pnpm-store", ".terraform",
}

# Окончания имён папок-контейнеров, внутрь которых лезть нельзя
ZAPRET_OKONCHANIYA = (
    ".photoslibrary",   # закрытая библиотека «Фото» на Mac - не трогаем
    ".photolibrary",
    ".aplibrary",
    ".app",
    ".framework",
    ".bundle",
    ".sparsebundle",
    ".photoslibrary-shm",
)

# Сюда не заходим: папка самого проекта (там листы-миниатюры) и готовый архив.
# Путь к архиву задаётся в nastrojki.json.
from nastrojki import KOREN, prochitat
PROPUSK_PUTI = [p for p in (KOREN, prochitat()["arhiv"]) if p]


def vnutri_propuska(put):
    put = os.path.realpath(put)
    return any(put == p or put.startswith(p + os.sep) for p in PROPUSK_PUTI)

# Файлы меньше этого размера - почти наверняка иконки/элементы интерфейса
MELKIY_BAYT = 50 * 1024


def papku_propuskaem(put_k_papke, imya):
    if imya in ZAPRET_IMENA:
        return True
    if imya.startswith("."):
        return True
    nizhniy = imya.lower()
    for okonchanie in ZAPRET_OKONCHANIYA:
        if nizhniy.endswith(okonchanie):
            return True
    return False


def pohozhe_na_skrinshot(imya, papka):
    n = imya.lower()
    markery = ("screenshot", "снимок экрана", "screen shot", "cleanshot",
               "снимок_экрана", "запись экрана")
    if any(m in n for m in markery):
        return True
    if "screenshot" in papka.lower():
        return True
    return False


def bystryy_otpechatok(put_k_faylu, razmer):
    """Отпечаток файла: размер + начало и конец содержимого.
    Нужен, чтобы находить дубликаты, не читая гигабайты целиком."""
    h = hashlib.md5()
    h.update(str(razmer).encode())
    try:
        with open(put_k_faylu, "rb") as f:
            h.update(f.read(65536))
            if razmer > 131072:
                f.seek(-65536, os.SEEK_END)
                h.update(f.read(65536))
    except OSError:
        return None
    return h.hexdigest()


def skanirovat():
    naydeno = []
    for koren in KORNI:
        if not os.path.isdir(koren):
            continue
        for tekushchaya, papki, fayly in os.walk(koren):
            # обрезаем запрещённые ветки прямо на ходу
            papki[:] = [
                p for p in papki
                if not papku_propuskaem(tekushchaya, p)
                and not vnutri_propuska(os.path.join(tekushchaya, p))
            ]
            if vnutri_propuska(tekushchaya):
                continue
            for imya in fayly:
                if imya.startswith("."):
                    continue
                rasshirenie = os.path.splitext(imya)[1].lower()
                if rasshirenie not in FOTO_RASSHIRENIYA:
                    continue
                polnyy = os.path.join(tekushchaya, imya)
                if os.path.islink(polnyy):
                    continue
                try:
                    st = os.stat(polnyy)
                except OSError:
                    continue
                naydeno.append({
                    "put": polnyy,
                    "imya": imya,
                    "papka": tekushchaya,
                    "koren": os.path.basename(koren),
                    "razmer": st.st_size,
                    "izmenen": int(st.st_mtime),
                    "rasshirenie": rasshirenie,
                    "skrinshot": pohozhe_na_skrinshot(imya, tekushchaya),
                    "melkiy": st.st_size < MELKIY_BAYT,
                    "otpechatok": bystryy_otpechatok(polnyy, st.st_size),
                })
    return naydeno


def svodka(naydeno):
    po_kornyam = {}
    for f in naydeno:
        k = f["koren"]
        z = po_kornyam.setdefault(k, {"vsego": 0, "bayt": 0})
        z["vsego"] += 1
        z["bayt"] += f["razmer"]

    otpechatki = {}
    for f in naydeno:
        if f["otpechatok"]:
            otpechatki.setdefault(f["otpechatok"], []).append(f["put"])
    dublikaty = sum(len(v) - 1 for v in otpechatki.values() if len(v) > 1)

    return {
        "vsego": len(naydeno),
        "bayt": sum(f["razmer"] for f in naydeno),
        "skrinshoty": sum(1 for f in naydeno if f["skrinshot"]),
        "melkie": sum(1 for f in naydeno if f["melkiy"]),
        "dublikaty": dublikaty,
        "po_kornyam": po_kornyam,
    }


def main():
    kuda = sys.argv[1] if len(sys.argv) > 1 else "inventar.json"
    naydeno = skanirovat()
    itog = {"svodka": svodka(naydeno), "fayly": naydeno}
    os.makedirs(os.path.dirname(os.path.abspath(kuda)), exist_ok=True)
    with open(kuda, "w", encoding="utf-8") as f:
        json.dump(itog, f, ensure_ascii=False, indent=1)
    print(json.dumps(itog["svodka"], ensure_ascii=False, indent=1))
    print("Инвентарь записан:", kuda)


if __name__ == "__main__":
    main()
