from datetime import date, timedelta

# General Office of the State Council holiday schedules, 2026 and 2027.
# https://www.beijing.gov.cn/cs/gncs/zcwj/202603/t20260327_4568275.html
# https://www.forestry.gov.cn/lyj/1/szxx/20261105/695102.html
HOLIDAYS = {
    2026: ((1, 1, 3), (2, 15, 23), (4, 4, 6), (5, 1, 5), (6, 19, 21), (9, 25, 27), (10, 1, 7)),
    2027: ((1, 1, 3), (2, 5, 13), (4, 3, 5), (5, 1, 5), (6, 9, 9), (9, 15, 15), (10, 1, 7)),
}
MAKEUP_DAYS = {
    2026: {(1, 4), (2, 14), (2, 28), (5, 9), (9, 20), (10, 10)},
    2027: {(1, 31), (2, 14), (5, 8), (9, 26), (10, 9)},
}


def estimate_next_window(after: date, today: date) -> date | None:
    remaining = 10
    day = after
    while remaining:
        day += timedelta(days=1)
        if day.year not in HOLIDAYS:
            return None
        if any(
            month == day.month and start <= day.day <= end
            for month, start, end in HOLIDAYS[day.year]
        ):
            continue
        if day.weekday() < 5 or (day.month, day.day) in MAKEUP_DAYS[day.year]:
            remaining -= 1
    return day if day >= today else None
