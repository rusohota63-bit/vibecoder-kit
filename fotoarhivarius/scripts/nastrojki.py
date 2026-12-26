#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Настройки Фотоархивариуса: куда складывать готовый архив и какие папки
не трогать при уборке оригиналов. Сами настройки лежат в nastrojki.json
в корне проекта, его заполняет агент при первом запуске.
"""

import json
import os

KOREN = os.path.realpath(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAYL = os.path.join(KOREN, "nastrojki.json")


def _put(tekst):
    return os.path.realpath(os.path.expanduser(str(tekst).strip()))


def prochitat():
    try:
        with open(FAYL, encoding="utf-8") as f:
            dannye = json.load(f)
    except (OSError, ValueError):
        dannye = {}
    arhiv = str(dannye.get("arhiv") or "").strip()
    return {
        "arhiv": _put(arhiv) if arhiv else "",
        "ne_trogat": [_put(p) for p in dannye.get("ne_trogat") or [] if str(p).strip()],
    }
