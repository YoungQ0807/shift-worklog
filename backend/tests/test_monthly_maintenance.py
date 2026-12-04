"""Monthly maintenance keeps factory wall-clock minutes and existing task flows."""

from datetime import datetime, timedelta, timezone

import pytest

from tests.test_work_planning import (BASE, clock, current_team, ids, make_task, overdue_ids, task, workshop)


def post_window(client, workshop, **fields):
    return client.post(f"{BASE}/windows", headers=workshop["h"], json=fields)


def test_minute_window_enters_current_board_at_start_and_expires_at_end(client, workshop, clock):
    main = current_team(workshop, clock[0])
    item = make_task(client, workshop, team_id=main, work_plan={"mode": "monthly"})
    response = post_window(client, workshop, starts_at="2027-01-15T10:15", ends_at="2027-01-15T17:40")
    assert response.status_code == 201, response.text
    window = response.json()
    assert window["kind"] == "monthly"
    assert window["starts_local"] == "2027-01-15T10:15"
    assert window["ends_local"] == "2027-01-15T17:40"
    assert datetime.fromisoformat(window["starts_at"]) == datetime(2027, 1, 15, 9, 15, tzinfo=timezone.utc)
    assert datetime.fromisoformat(window["ends_at"]) == datetime(2027, 1, 15, 16, 40, tzinfo=timezone.utc)
    clock[0] = datetime(2027, 1, 15, 9, 14, 59, tzinfo=timezone.utc)
    assert task(client, workshop, item)["work_plan"]["waiting"]
    board = client.get("/api/board", headers=workshop["h"], params={"team_id": main}).json()
    assert item["id"] not in ids(board["todo"] + board["received"])
    clock[0] += timedelta(seconds=1)
    current = task(client, workshop, item)
    assert not current["work_plan"]["waiting"] and not current["overdue"]
    assert current["work_plan"]["due_local"] == "2027-01-15T17:40"
    assert current["work_plan"]["due_on"] == "2027-01-15"
    board = client.get("/api/board", headers=workshop["h"], params={"team_id": main}).json()
    assert item["id"] in ids(board["todo"] + board["received"])
    clock[0] = datetime(2027, 1, 15, 16, 39, 59, tzinfo=timezone.utc)
    assert not task(client, workshop, item)["overdue"]
    clock[0] += timedelta(seconds=1)
    assert item["id"] in overdue_ids(client, workshop)


def test_offset_input_and_factory_local_round_trip_do_not_shift_the_window(client, workshop):
    response = post_window(client, workshop, starts_at="2027-01-15T17:15+08:00", ends_at="2027-01-15T22:45+08:00")
    assert response.status_code == 201, response.text
    window = response.json()
    assert window["starts_local"] == "2027-01-15T10:15"
    assert window["ends_local"] == "2027-01-15T15:45"
    updated = client.put(f"{BASE}/windows/{window['id']}", headers=workshop["h"], json={
        "starts_at": window["starts_local"], "ends_at": window["ends_local"],
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["starts_at"] == window["starts_at"]
    assert updated.json()["ends_at"] == window["ends_at"]


def test_ended_window_is_not_selected_for_new_waiting_work(client, workshop, clock):
    ended = post_window(client, workshop, starts_at="2027-01-13T14:15", ends_at="2027-01-13T14:30").json()
    upcoming = post_window(client, workshop, starts_at="2027-01-14T07:10", ends_at="2027-01-14T15:20").json()
    clock[0] = datetime(2027, 1, 13, 13, 30, tzinfo=timezone.utc)
    item = make_task(client, workshop, work_plan={"mode": "monthly"})
    assert item["work_plan"]["maintenance_window_id"] == upcoming["id"] != ended["id"]
    response = post_window(client, workshop, starts_at="2027-01-13T12:15", ends_at="2027-01-13T14:30")
    assert response.status_code == 400 and response.json()["detail"] == "maintenance window is in the past"


def test_dst_gap_is_rejected_and_autumn_repeat_uses_first_occurrence(client, workshop):
    gap = post_window(client, workshop, starts_at="2027-03-28T02:30", ends_at="2027-03-28T04:00")
    assert gap.status_code == 400 and gap.json()["detail"] == "maintenance time invalid"
    repeated = post_window(client, workshop, starts_at="2027-10-31T02:30", ends_at="2027-10-31T03:30")
    assert repeated.status_code == 201, repeated.text
    assert datetime.fromisoformat(repeated.json()["starts_at"]) == datetime(2027, 10, 31, 0, 30, tzinfo=timezone.utc)
    assert repeated.json()["starts_local"] == "2027-10-31T02:30"


@pytest.mark.parametrize("body", [
    {}, {"starts_at": "2027-01-15T10:00"}, {"ends_at": "2027-01-15T11:00"},
    {"starts_at": None, "ends_at": "2027-01-15T11:00"},
    {"starts_at": "2027-01-15T10:00", "ends_at": "2027-01-15T10:00"},
    {"starts_at": "2027-01-15T11:00", "ends_at": "2027-01-15T10:00"},
])
def test_missing_or_empty_precise_ranges_are_rejected(client, workshop, body):
    response = post_window(client, workshop, **body)
    assert response.status_code == 400, response.text


def test_midnight_end_keeps_legacy_inclusive_date_summary(client, workshop):
    response = post_window(client, workshop, starts_at="2027-01-15T07:00", ends_at="2027-01-16T00:00")
    assert response.status_code == 201, response.text
    window = response.json()
    assert window["end_date"] == "2027-01-15"
    assert window["ends_local"] == "2027-01-16T00:00"
    item = make_task(client, workshop, work_plan={"mode": "monthly"})
    assert item["work_plan"]["due_on"] == "2027-01-15"
    assert item["work_plan"]["due_local"] == "2027-01-16T00:00"
