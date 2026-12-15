from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class Cb(CallbackData, prefix="u"):
    a: str
    r: str = ""


class AdmCb(CallbackData, prefix="a"):
    a: str
    r: str = ""


class SuperCb(CallbackData, prefix="s"):
    a: str
    r: str = ""
    u: int = 0
    p: int = 0
