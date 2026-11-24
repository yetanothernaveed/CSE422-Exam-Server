import datetime

from .enums import WeekDayEnum


def currentSlot():
    now = datetime.datetime.now()
    current_time = now.time()
    slot = "Special"

    if datetime.time(8, 0) < current_time < datetime.time(11, 0):
        slot = "8"
    elif datetime.time(11, 0) < current_time < datetime.time(14, 0):
        slot = "11"
    elif datetime.time(14, 0) < current_time < datetime.time(17, 0):
        slot = "2"

    return f"{WeekDayEnum(now.weekday()).name}_{slot}"


if __name__ == "__main__":
    print(currentSlot())
