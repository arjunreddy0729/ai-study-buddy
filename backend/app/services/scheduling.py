"""Spaced-repetition scheduling.

An SM-2-flavoured schedule: the interval widens each time a card is recalled
successfully, while 'hard' always pulls it back to tomorrow.
"""

from datetime import date, timedelta

BASE_INTERVALS = {"hard": 1, "medium": 3, "easy": 7}


def next_interval(rating: str, review_count: int) -> int:
    if rating not in BASE_INTERVALS:
        raise ValueError(f"unknown rating: {rating!r}")
    base = BASE_INTERVALS[rating]
    if rating == "hard":
        return base
    return base * max(1, review_count)


def next_due_date(rating: str, review_count: int, today: date | None = None) -> date:
    today = today or date.today()
    return today + timedelta(days=next_interval(rating, review_count))
