from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import TIMEZONE


@dataclass(frozen=True)
class CountdownEvent:
    slug: str
    label: str
    wish: str
    scheduled_at: datetime

    @property
    def key(self) -> str:
        return f"{self.scheduled_at.year}:{self.slug}"


_EVENT_DEFINITIONS = (
    ("14-days", timedelta(days=14), "До Нового года осталось 14 дней",
     "Пусть эти две недели принесут тебе много радости, тёплых встреч и хороших ожиданий."),
    ("7-days", timedelta(days=7), "До Нового года осталась одна неделя",
     "Пусть предновогодняя неделя будет лёгкой и наполненной приятными моментами."),
    ("5-days", timedelta(days=5), "До Нового года осталось 5 дней",
     "Желаю, чтобы самые важные желания уже начинали сбываться."),
    ("3-days", timedelta(days=3), "До Нового года осталось 3 дня",
     "Пусть последние дни года подарят тебе спокойствие, вдохновение и улыбки."),
    ("2-days", timedelta(days=2), "До Нового года осталось 2 дня",
     "Желаю встретить Новый год с теми, кто тебе дорог, и с крепким настроением."),
    ("1-day", timedelta(days=1), "До Нового года остался 1 день",
     "Пусть завтра всё сложится отлично, а Новый год начнётся с хорошего настроения."),
    ("1-hour", timedelta(hours=1), "До Нового года остался 1 час",
     "Скоро волшебство! Пусть в новом году тебя окружают забота, счастье и удача."),
    ("new-year", timedelta(0), "С Новым годом!",
     "Пусть этот год будет добрым и ярким: здоровья, счастья, исполнения желаний и новых побед!"),
)


def countdown_event_templates() -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (slug, label, wish)
        for slug, _, label, wish in _EVENT_DEFINITIONS
    )


def _new_year(year: int, tz: ZoneInfo) -> datetime:
    return datetime(year, 1, 1, tzinfo=tz)


def target_new_year(now: datetime) -> datetime:
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    current = _new_year(now.year, now.tzinfo)
    year = now.year if now <= current else now.year + 1
    return _new_year(year, now.tzinfo)


def events_for_new_year(target: datetime) -> tuple[CountdownEvent, ...]:
    if target.tzinfo is None:
        raise ValueError("target must be timezone-aware")
    return tuple(
        CountdownEvent(
            slug=slug,
            label=label,
            wish=wish,
            scheduled_at=target - remaining,
        )
        for slug, remaining, label, wish in _EVENT_DEFINITIONS
    )


def due_events(now: datetime) -> tuple[CountdownEvent, ...]:
    target = target_new_year(now)
    return tuple(event for event in events_for_new_year(target) if event.scheduled_at <= now)


def next_event(now: datetime) -> CountdownEvent:
    target = target_new_year(now)
    for event in events_for_new_year(target):
        if event.scheduled_at > now:
            return event
    next_target = _new_year(target.year + 1, target.tzinfo)
    return events_for_new_year(next_target)[0]


def local_now() -> datetime:
    return datetime.now(ZoneInfo(TIMEZONE))
