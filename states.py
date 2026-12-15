from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class Join(StatesGroup):
    code = State()
    wishlist = State()


class CreateRoom(StatesGroup):
    name = State()
    budget = State()
    deadline = State()
    code = State()


class EditWish(StatesGroup):
    wishlist = State()


class Chat(StatesGroup):
    to_ward = State()
    to_santa = State()


class Admin(StatesGroup):
    budget = State()
    deadline = State()
    broadcast = State()
    add_admin = State()
