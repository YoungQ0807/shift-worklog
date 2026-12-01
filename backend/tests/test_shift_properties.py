from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from hypothesis import example, given, settings, strategies as st

from app.shifts import DAY, MIDDLE, NIGHT, OFF, Cycle, Schedule, check_hours, parse_hours, rotating

SHIFTS = (DAY, MIDDLE, NIGHT)
ONE_DAY = timedelta(days=1)
MINUTES_PER_DAY = 24 * 60
NIGHT_START = 23 * 60
MAX_WORK_MINUTES = 16 * 60
BELGRADE = ZoneInfo("Europe/Belgrade")
DEFAULT = Schedule(())
ROTATION = Schedule(tuple(rotating(team_id, offset) for team_id, offset in enumerate((4, 6, 0, 2), 1)))
SAFE_DATES = st.dates(min_value=date.min + ONE_DAY, max_value=date.max - ONE_DAY)
LOCAL_DATES = st.dates(min_value=date(2026, 1, 1), max_value=date(2028, 12, 31))

shift_starts = st.lists(st.times(), min_size=3, max_size=3, unique=True).map(sorted)


def belgrade_wall_time(utc_dt):
    # The engine receives the factory's local wall clock with no timezone attached.
    return utc_dt.replace(tzinfo=timezone.utc).astimezone(BELGRADE).replace(tzinfo=None)


def clock_text(minute):
    hour, minute = divmod(minute % MINUTES_PER_DAY, 60)
    return f"{hour:02d}:{minute:02d}"


@st.composite
def custom_hours(draw):
    """Generate ordered minute offsets from midnight of the ending day."""
    count = draw(st.integers(1, 4))
    first = draw(st.sampled_from(("same day", "previous evening", "cross midnight")))
    segments = []
    cursor = 0
    budget = MAX_WORK_MINUTES

    for remaining in reversed(range(count)):
        available = budget - remaining
        if not segments and first == "previous evening":
            start = draw(st.integers(NIGHT_START - MINUTES_PER_DAY, -1))
            end = draw(st.integers(start + 1, 0))
        elif not segments and first == "cross midnight":
            start = draw(st.integers(-available, -1))
            end = draw(st.integers(0, start + available))
        else:
            # Leave room for each later segment to start before 23:00.
            last_end = NIGHT_START - remaining if remaining else MINUTES_PER_DAY - 1
            start = draw(st.integers(cursor, min(NIGHT_START - 1, last_end - 1)))
            end = draw(st.integers(start + 1, min(last_end, start + available)))
        segments.append((start, end))
        cursor = max(0, end)
        budget -= end - start

    entry = ",".join(f"{clock_text(start)}-{clock_text(end)}" for start, end in segments)
    return entry, segments


@settings(max_examples=150, deadline=None, derandomize=True)
@given(dt=st.datetimes(min_value=datetime(2026, 1, 1), max_value=datetime.max.replace(year=2028)))
@example(dt=belgrade_wall_time(datetime(2026, 3, 29, 0, 59, 59)))
@example(dt=belgrade_wall_time(datetime(2026, 3, 29, 1)))
@example(dt=belgrade_wall_time(datetime(2026, 10, 25, 0, 30)))
@example(dt=belgrade_wall_time(datetime(2026, 10, 25, 1, 30)))
# 班次交界那一刻最容易写错（< 和 <=），随机时刻几乎碰不到整点，所以每个交界前后各钉一个
@example(dt=datetime(2026, 12, 1, 6, 59, 59, 999999))
@example(dt=datetime(2026, 12, 1, 7))
@example(dt=datetime(2026, 12, 1, 14, 59, 59, 999999))
@example(dt=datetime(2026, 12, 1, 15))
@example(dt=datetime(2026, 12, 1, 22, 59, 59, 999999))
@example(dt=datetime(2026, 12, 1, 23))
@example(dt=datetime(2026, 12, 31, 23, 30))  # 跨年的夜班
def test_shift_at_contains_local_datetime(dt):
    start, end = DEFAULT.shift_window(*DEFAULT.shift_at(dt))
    assert start <= dt < end


@settings(max_examples=100, deadline=None, derandomize=True)
@given(d=SAFE_DATES, kind=st.sampled_from(SHIFTS), starts=shift_starts)
def test_shift_windows_are_contiguous_and_navigation_is_invertible(d, kind, starts):
    schedule = Schedule((), *starts)
    following = schedule.next_shift(d, kind)
    previous = schedule.prev_shift(d, kind)

    assert schedule.shift_window(*following)[0] == schedule.shift_window(d, kind)[1]
    assert schedule.prev_shift(*following) == (d, kind)
    assert schedule.next_shift(*previous) == (d, kind)


@settings(max_examples=100, deadline=None, derandomize=True)
@given(d=SAFE_DATES, starts=shift_starts)
def test_night_shift_belongs_to_ending_day(d, starts):
    assert DEFAULT.shift_at(datetime.combine(d, time(23, 30))) == (d + ONE_DAY, NIGHT)
    assert DEFAULT.shift_at(datetime.combine(d, time(6, 59))) == (d, NIGHT)

    schedule = Schedule((), *starts)
    night_start = datetime.combine(d, schedule.night_start)
    just_before_day = datetime.combine(d, schedule.day_start) - timedelta(microseconds=1)
    assert schedule.shift_at(night_start) == (d + ONE_DAY, NIGHT)
    assert schedule.shift_at(just_before_day) == (d, NIGHT)


@settings(max_examples=150, deadline=None, derandomize=True)
@given(d=LOCAL_DATES, hours=custom_hours())
@example(d=date(2026, 3, 29), hours=("22:00-06:00", [(-120, 360)]))
@example(d=date(2026, 10, 25), hours=("23:30-24:00,00:30-03:30", [(-30, 0), (30, 210)]))
@example(d=date(2026, 1, 1), hours=("22:00-02:00,02:00-06:00,07:00-11:00,14:00-18:00",
                                   [(-120, 120), (120, 360), (420, 660), (840, 1080)]))
def test_custom_hours_validate_and_preserve_segments(d, hours):
    entry, offsets = hours
    normalized = check_hours(entry)
    assert check_hours(normalized) == normalized
    assert len(parse_hours(entry)) == len(offsets)

    segments = DEFAULT.entry_hours(normalized, d)
    assert all(start < end for start, end in segments)
    assert all(end <= next_start for (_, end), (next_start, _) in zip(segments, segments[1:]))
    # Schedule returns naive wall times, so this is wall-clock duration even on DST days.
    assert sum((end - start for start, end in segments), timedelta()) == timedelta(
        minutes=sum(end - start for start, end in offsets)
    )
    midnight = datetime.combine(d, time.min)
    assert segments == [
        (midnight + timedelta(minutes=start), midnight + timedelta(minutes=end))
        for start, end in offsets
    ]


@settings(max_examples=150, deadline=None, derandomize=True)
@given(hours=custom_hours())
@example(hours=("07:00-15:00", [(420, 900)]))
@example(hours=("15:00-23:00", [(900, 1380)]))
@example(hours=("23:00-02:00,03:00-07:00", [(-60, 120), (180, 420)]))
def test_custom_hours_inside_a_shift_take_its_kind(hours):
    entry, offsets = hours
    kind = DEFAULT.entry_kind(entry)
    assert kind in SHIFTS

    d = date(2026, 1, 1)
    midnight = datetime.combine(d, time.min)
    first_start = midnight + timedelta(minutes=offsets[0][0])
    last_end = midnight + timedelta(minutes=offsets[-1][1])
    for expected in SHIFTS:
        start, end = DEFAULT.shift_window(d, expected)
        if start <= first_start and last_end <= end:
            assert kind == expected


@settings(max_examples=100, deadline=None, derandomize=True)
@given(
    pattern=st.lists(st.sampled_from((*SHIFTS, OFF)), min_size=1, max_size=62).map(tuple),
    start=st.dates(),
    d=st.dates(max_value=date.max - timedelta(days=62)),
)
def test_cycle_repeats_from_its_start_date(pattern, start, d):
    cycle = Cycle(pattern, start)
    assert cycle.planned(start) == pattern[0]
    assert cycle.planned(d) == cycle.planned(d + timedelta(days=len(pattern)))


@settings(max_examples=100, deadline=None, derandomize=True)
@given(d=st.dates())
def test_four_team_rotation_covers_each_shift_with_one_team_off(d):
    for kind in SHIFTS:
        main_team = ROTATION.main_team_on(d, kind)
        assert main_team is not None
        assert [team for team in ROTATION.teams_on(d, kind) if team.is_main] == [main_team]
    assert sum(ROTATION.shift_of(team, d) == OFF for team in ROTATION.teams) == 1


def test_custom_hours_boundaries():
    """校验的边界：首尾相接可以，重叠哪怕 1 分钟也不行；正好 16 小时可以，多 1 分钟不行。
    （上面的性质测试只生成合法输入，测不到这些拒绝的边界。）"""
    import pytest

    assert check_hours("07:00-12:00,12:00-15:00") == "07:00-12:00,12:00-15:00"
    with pytest.raises(ValueError):
        check_hours("07:00-12:00,11:59-15:00")
    with pytest.raises(ValueError):
        check_hours("22:00-06:00,05:59-08:00")  # 跨午夜的段后面接着的段
    assert check_hours("06:00-22:00") == "06:00-22:00"  # 正好 16 小时
    with pytest.raises(ValueError):
        check_hours("06:00-22:01")
    with pytest.raises(ValueError):
        check_hours("01:00-02:00,03:00-04:00,05:00-06:00,07:00-08:00,09:00-10:00")  # 最多 4 段
