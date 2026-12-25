"""Whether a date is really what someone said, such as "कल", "Friday" or "28 तारीख"."""

from datetime import date

from app.evidence.numbers import numbers_in, word_set, word_values, words_of

_DAYS_AHEAD = """
0 आज today aaj
1 कल tomorrow kal
2 परसों parso parson
"""
_WEEKDAYS = """
0 सोमवार मंडे monday somvaar somwar
1 मंगलवार मंगल ट्यूज़डे tuesday mangalvaar mangalwar
2 बुधवार बुध वेडनेसडे wednesday budhvaar budhwar
3 गुरुवार गुरूवार बृहस्पतिवार वीरवार थर्सडे thursday guruvaar guruwar
4 शुक्रवार फ्राइडे friday shukravaar shukrawar
5 शनिवार सैटरडे saturday shanivaar shaniwar
6 रविवार इतवार संडे sunday ravivaar raviwar itvaar itwar
"""
_MONTHS = """
1 जनवरी january jan janvari
2 फरवरी फ़रवरी february feb farvari
3 मार्च march
4 अप्रैल april aprail
5 मई may
6 जून june joon
7 जुलाई july julai
8 अगस्त august aug agast
9 सितंबर सितम्बर september sep sept
10 अक्टूबर अक्तूबर october oct
11 नवंबर नवम्बर november nov
12 दिसंबर दिसम्बर december dec disambar
"""
_AHEAD, _WEEKDAY, _MONTH = map(word_values, (_DAYS_AHEAD, _WEEKDAYS, _MONTHS))
_DAY_WORDS = word_set("दिन दिनों day days din")


def date_was_said(value: date, text: str, called_on: date) -> bool:
    """Someone may name several days. This says only that `value` is one of them."""
    ahead = (value - called_on).days
    plain = " ".join(words_of(text))
    if "day after tomorrow" in plain:
        if ahead == 2:
            return True
        plain = plain.replace("day after tomorrow", "")
    words = plain.split()
    if any(_AHEAD.get(word) == ahead for word in words):
        return True
    if 0 <= ahead <= 7 and any(_WEEKDAY.get(word) == value.weekday() for word in words):
        return True
    numbers = numbers_in(plain)
    if _DAY_WORDS & set(words):
        return ahead in numbers
    months = {_MONTH[word] for word in words if word in _MONTH}
    fits_month = value.month in months if months else value == _next(value.day, called_on)
    return value.day in numbers and fits_month


def _next(day: int, start: date) -> date:
    """The next date with this day of the month. It exists, because `day` came from a date."""
    year, month = start.year, start.month
    while True:
        try:
            found = date(year, month, day)
        except ValueError:
            found = date.min
        if found >= start:
            return found
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
