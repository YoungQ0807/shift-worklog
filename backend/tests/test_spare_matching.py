"""Catalog reconciliation through the authenticated preview and commit endpoints."""

import io
from decimal import Decimal
from uuid import uuid4

import pytest
from openpyxl import load_workbook

from .test_spares import BASE, amounts, api_part, api_receive, api_stock, spare_workshop  # noqa: F401
from .test_spares_excel import commit, find_part, preview, workbook

HEAD = ["名称", "规格型号", "厂家", "订货号", "适用设备编号"]
SKF = ["轴承", "6205-2RS", "SKF"]


def machine(client, w, number):
    response = client.post("/api/equipment", headers=w["h"], json={
        "code": f"M-{w['id']}-{number}", "name": {"zh": f"{number}号电机"}, "lang": "zh",
    })
    assert response.status_code == 201, response.text
    return response.json()


def bearing(client, w, **extra):
    fields = dict(name={"zh": SKF[0]}, model=SKF[1], manufacturer=SKF[2])
    return api_part(client, w, **(fields | extra))


def test_match_append_preserves_stock_and_existing_fields(client, spare_workshop):
    w = spare_workshop
    part = bearing(client, w, code="SP-0001", technical_parameters="原参数", minimum_qty=4)
    api_receive(client, w, part, 10)
    # A manual reservation exercises the same stock ledger without adding a
    # maintenance task to the session-wide background translation backlog.
    usage = client.post(BASE + "/usages", headers=w["h"], json={
        "client_id": str(uuid4()), "spare_id": part["id"], "quantity": 2,
        "equipment_id": w["equipment"]["id"],
    })
    assert usage.status_code == 201, usage.text
    assert usage.json()["task_id"] is None
    before = api_stock(client, w, part)
    movements = client.get(BASE + "/movements", headers=w["h"]).json()["items"]
    machines = [machine(client, w, n) for n in (2, 3)]
    rows = [HEAD + ["主要技术参数", "最低库存", "数量"]]
    for item in machines:
        rows.append([" 轴承 ", "6205-2rs", "skf", "000165", item["code"], "新参数", 8, 99])
    checked = preview(client, w, rows)
    assert checked["valid"], checked
    assert checked["summary"] == {"created": 0, "updated": 1}
    first, second = checked["rows"]
    assert first["reason"] == "identity" and first["code"] == "SP-0001"
    assert first["added"] == [m["code"] for m in machines] and not first["removed"]
    assert first["fields"] == ["order_number"]
    assert second["merged_into"] == first["row"] and first["source_rows"] == [2, 3]
    assert commit(client, w, checked).status_code == 200
    after = api_stock(client, w, part)
    assert set(after["equipment_ids"]) == {w["equipment"]["id"], *(m["id"] for m in machines)}
    assert after["technical_parameters"] == "原参数" and Decimal(after["minimum_qty"]) == 4
    assert after["manufacturer"] == "SKF" and after["order_number"] == "000165"
    assert amounts(before) == amounts(after) == (10, 2, 8)
    assert client.get(BASE + "/movements", headers=w["h"]).json()["items"] == movements
    again = preview(client, w, [HEAD, [*SKF, "000165", machines[1]["code"]]])
    assert again["valid"] and again["rows"][0]["action"] == "unchanged"
    assert commit(client, w, again).status_code == 200


def test_ten_uncoded_rows_one_spare_and_ten_links(client, spare_workshop):
    w = spare_workshop
    items = [machine(client, w, n) for n in range(10)]
    rows = [HEAD] + [[*SKF, "", m["code"]] for m in items]
    checked = preview(client, w, rows)
    assert checked["valid"] and checked["summary"] == {"created": 1, "updated": 0}
    codes = {r["code"] for r in checked["rows"]}
    assert len(codes) == 1 and checked["rows"][0]["source_rows"] == list(range(2, 12))
    assert commit(client, w, checked).json()["total"] == 10
    assert set(find_part(client, w, codes.pop())["equipment_ids"]) == {m["id"] for m in items}
    assert client.get(BASE, headers=w["h"]).json()["total"] == 1


def test_order_number_beats_alias_and_round_trips_as_text(client, spare_workshop):
    w = spare_workshop
    p = bearing(client, w, order_number="0000123")
    bearing(client, w, order_number="0000124")
    checked = preview(client, w, [HEAD, ["Bearing", "6205", "SKF", "0000123"]])
    row = checked["rows"][0]
    assert checked["valid"] and row["reason"] == "order" and row["code"] == p["code"]
    assert commit(client, w, checked).status_code == 200
    assert api_stock(client, w, p)["name"]["zh"] == "轴承"
    exported = client.get(BASE + "/export", headers=w["h"], params={"q": "0000123", "lang": "en"})
    sheet = load_workbook(io.BytesIO(exported.content)).active
    assert sheet.max_row == 2
    column = next(c.column for c in sheet[1] if c.value == "Manufacturer part number")
    assert sheet.cell(2, column).value == "0000123" and sheet.cell(2, column).data_type == "s"
    assert not preview(client, w, [HEAD, [*SKF, 123]])["valid"]


@pytest.mark.parametrize("source", [SKF[:2], ["密封件", "6205-2RS", "SKF"], [*SKF, "B"], [*SKF[:2], "FAG"]])
def test_weak_or_conflicting_match_requires_a_real_choice(client, spare_workshop, source):
    w = spare_workshop
    p = bearing(client, w, order_number="A")
    rows = [HEAD, source]
    checked = preview(client, w, rows)
    assert not checked["valid"] and checked["rows"][0]["action"] == "review"
    assert commit(client, w, checked).status_code == 400
    assert not preview(client, w, rows, choices={2: "part:99999999"})["valid"]
    resolved = preview(client, w, rows, choices={2: f"part:{p['id']}"})
    assert resolved["valid"] and resolved["rows"][0]["code"] == p["code"]
    assert commit(client, w, resolved).status_code == 200
    assert api_stock(client, w, p)["order_number"] == "A"


def test_ambiguous_and_inactive_never_match_silently(client, spare_workshop):
    w = spare_workshop
    p = bearing(client, w, is_active=False)
    checked = preview(client, w, [HEAD, SKF], choices={2: f"part:{p['id']}"})
    assert not checked["valid"] and not checked["rows"][0]["candidates"][0]["active"]
    bearing(client, w)
    assert not preview(client, w, [HEAD, SKF])["valid"]
    separate = preview(client, w, [HEAD, SKF], choices={2: "new"})
    assert separate["valid"] and separate["summary"]["created"] == 1
    assert commit(client, w, separate).status_code == 200


def test_only_name_and_model_required_for_new_parts(client, spare_workshop):
    w = spare_workshop
    assert not preview(client, w, [HEAD, ["轴承"]])["valid"]
    assert not preview(client, w, [HEAD, ["", "6205"]])["valid"]
    assert not preview(client, w, [["备件编码", "名称"], ["X", "轴承"]])["valid"]
    checked = preview(client, w, [HEAD, SKF[:2], SKF[:2]])
    assert checked["valid"] and checked["summary"]["created"] == 1
    assert commit(client, w, checked).status_code == 200


def test_explicit_code_lower_in_sheet_wins_and_conflicts_block_commit(client, spare_workshop):
    w = spare_workshop
    rows = [["备件编码", *HEAD], ["", *SKF], ["A", *SKF, "", w["equipment"]["code"]]]
    checked = preview(client, w, rows)
    assert checked["valid"] and checked["summary"]["created"] == 1
    assert all(r["code"] == "A" for r in checked["rows"])
    bad = preview(client, w, rows + [["A", "风机", "Other"]])
    assert not bad["valid"] and commit(client, w, bad).status_code == 400
    assert commit(client, w, checked).status_code == 200


def test_only_explicit_replacement_can_remove_links(client, spare_workshop):
    w = spare_workshop
    p = bearing(client, w)
    m = machine(client, w, 2)
    blank = preview(client, w, [HEAD, SKF], equipment_mode="replace")
    assert blank["rows"][0]["action"] == "unchanged"
    replace = preview(client, w, [HEAD, [*SKF, "", m["code"]]], equipment_mode="replace")
    assert replace["rows"][0]["removed"] == [w["equipment"]["code"]]
    assert commit(client, w, replace).status_code == 200
    assert api_stock(client, w, p)["equipment_ids"] == [m["id"]]


def test_stale_previews_cannot_create_a_second_code(client, spare_workshop):
    w = spare_workshop
    first = preview(client, w, [HEAD, SKF])
    second = preview(client, w, [HEAD, [*SKF, "P-012"]])
    assert first["valid"] and second["valid"]
    assert commit(client, w, first).status_code == 200
    assert commit(client, w, second).status_code == 409
    again = preview(client, w, [HEAD, [*SKF, "P-012"]])
    assert again["summary"] == {"created": 0, "updated": 1}


def test_unit_validation_follows_matched_part(client, spare_workshop):
    w = spare_workshop
    bearing(client, w, unit="kg")
    assert preview(client, w, [HEAD + ["最低库存"], [*SKF, "", "", 1.5]])["valid"]
    assert not preview(client, w, [HEAD + ["单位"], [*SKF, "", "", "个"]])["valid"]


def test_missing_maker_in_another_file_requires_review(client, spare_workshop):
    w = spare_workshop
    checked = preview(client, w, [HEAD, SKF[:2]])
    assert commit(client, w, checked).status_code == 200
    other = preview(client, w, [HEAD, [*SKF[:2], "", "", w["equipment"]["code"]]])
    assert not other["valid"] and other["rows"][0]["action"] == "review"


def test_unknown_machine_and_duplicates_with_conflicting_values_are_blocked(client, spare_workshop):
    w = spare_workshop
    for rows in ([HEAD, [*SKF, "", "NOT-A-MACHINE"]],
                 [HEAD + ["单位"], [*SKF, "", "", "kg"], [*SKF, "", "", "个"]]):
        checked = preview(client, w, rows)
        assert not checked["valid"] and commit(client, w, checked).status_code == 400
    assert client.get(BASE, headers=w["h"]).json()["total"] == 0


def test_workshop_candidates_are_isolated(client, spare_workshop, admin_h):
    w = spare_workshop
    p = bearing(client, w)
    other = {**w, "h": admin_h}
    checked = preview(client, other, [HEAD, SKF], choices={2: f"part:{p['id']}"})
    assert checked["rows"][0]["code"] != p["code"]
    assert all(c["key"] != f"part:{p['id']}" for c in checked["rows"][0].get("candidates", []))


def test_coded_and_uncoded_rows_do_not_authorize_overwriting_other_fields(client, spare_workshop):
    w = spare_workshop
    p = bearing(client, w, technical_parameters="Original")
    rows = [["备件编码", *HEAD, "主要技术参数", "备注"],
            ["", *SKF, "", "", "Do not overwrite", ""],
            [p["code"], "", "", "", "", "", "", "Add a note"]]
    checked = preview(client, w, rows)
    assert checked["valid"] and checked["summary"]["updated"] == 1
    assert checked["rows"][0]["source"]["name"]["zh"] == "轴承"
    assert commit(client, w, checked).status_code == 200
    result = api_stock(client, w, p)
    assert result["technical_parameters"] == "Original" and result["note"]["zh"] == "Add a note"


def test_changed_candidate_set_blocks_a_manual_decision(client, spare_workshop):
    w = spare_workshop
    p = bearing(client, w)
    checked = preview(client, w, [HEAD, SKF[:2]], choices={2: f"part:{p['id']}"})
    assert checked["valid"]
    bearing(client, w)
    assert commit(client, w, checked).status_code == 409


@pytest.mark.parametrize("legacy, incoming", [
    ({"model": "PN-001"}, ["Drive", "MX", "ACME", "pn-001"]),
    ({"model": "MX", "order_number": "PN-001"}, ["Drive", "ＰＮ－００１", "ACME"]),
])
def test_number_in_either_column_reuses_existing_spare(client, spare_workshop, legacy, incoming):
    w = spare_workshop
    original = bearing(client, w, manufacturer="Acme", **legacy)
    result = preview(client, w, [HEAD, incoming])
    row, = result["rows"]
    assert result["valid"] and row["reason"] == "order" and row["code"] == original["code"]
    assert commit(client, w, result).status_code == 200
    saved = api_stock(client, w, original)
    assert saved["model"] == original["model"] and saved["name"] == original["name"]
    assert saved["order_number"].upper() == "PN-001"
    assert preview(client, w, [HEAD, incoming])["rows"][0]["action"] == "unchanged"


def test_model_as_number_keeps_display_and_suffixes(client, spare_workshop):
    w = spare_workshop
    table = [HEAD, ["CP", "6GK7 542-5FX00-0XE0", "西门子 Siemens"],
             ["CP", "6GK7542-5FX10-0XE0", "Siemens"],
             ["CPU", "6ES7288-1SR40-0AA0", "西门子"],
             ["CPU", "6ES7288-1SR40-0AA1", "西门子"]]
    first = preview(client, w, table)
    assert first["valid"] and first["summary"]["created"] == 4
    assert len({r["inferred_order"] for r in first["rows"]}) == 4
    assert commit(client, w, first).status_code == 200
    item = find_part(client, w, first["rows"][0]["code"])
    assert item["model"] == table[1][1] and item["order_number"] == "6GK7542-5FX00-0XE0"
    again = preview(client, w, [HEAD, ["Processor", "CP1542-5", "SIEMENS", "6gk7542-5fx00-0xe0"]])
    assert again["valid"] and again["rows"][0]["code"] == item["code"]
    assert again["rows"][0]["action"] == "unchanged"


def test_never_guess_a_number_or_override_a_conflict(client, spare_workshop):
    w = spare_workshop
    for model, maker in [("CP1542-5", "Siemens"), ("6ES7505-OKADO-0AB0", "Siemens"),
                         ("6ES7288-1SR40-0AA1", "Other"), ("001234", "")]:
        row, = preview(client, w, [HEAD, ["CP", model, maker]])["rows"]
        assert not row.get("inferred_order") and not row["source"]["order_number"]
    bad = preview(client, w, [HEAD, ["CP", "6GK7542-5FX00-0XE0", "Siemens", "6GK7542-5FX10-0XE0"]])
    assert not bad["valid"] and bad["rows"][0]["action"] == "error"
    assert commit(client, w, bad).status_code == 400


@pytest.mark.parametrize("reverse", [False, True])
def test_cross_field_same_file_in_either_order(client, spare_workshop, reverse):
    w = spare_workshop
    rows = [["CP", "6GK7 542-5FX00-0XE0", "Siemens"],
            ["CP", "CP1542-5", "西门子", "6GK7542-5FX00-0XE0"]]
    checked = preview(client, w, [HEAD, *(reversed(rows) if reverse else rows)])
    assert checked["valid"] and checked["summary"]["created"] == 1
    assert commit(client, w, checked).status_code == 200
    saved = find_part(client, w, checked["rows"][0]["code"])
    assert saved["model"] == "CP1542-5" and saved["order_number"] == "6GK7542-5FX00-0XE0"


def test_missing_maker_short_code_and_multiple_candidates_require_review(client, spare_workshop):
    w = spare_workshop
    model = "6ES7315-2EH14-0AB0"
    bearing(client, w, model="315-2EH14-0AB0", manufacturer="Siemens")
    table = [HEAD, ["轴承", model, "西门子"]]
    assert preview(client, w, table)["rows"][0]["action"] == "review"
    bearing(client, w, model="CPU", manufacturer="Siemens", order_number=model)
    assert preview(client, w, [HEAD, ["CPU", model]])["rows"][0]["action"] == "review"
    bearing(client, w, model="6ES7 315-2EH14-0AB0", manufacturer="西门子")
    row, = preview(client, w, table)["rows"]
    assert row["action"] == "review" and row["candidate_count"] == 3


def test_cross_field_candidate_insert_invalidates_pending_preview(client, spare_workshop):
    w = spare_workshop
    table = [HEAD, ["CP", "ABC-001", "Acme"]]
    checked = preview(client, w, table)
    assert checked["valid"]
    bearing(client, w, model="Other", manufacturer="Acme", order_number="abc-001")
    assert commit(client, w, checked).status_code == 409


@pytest.mark.parametrize("note", ["简称\n疑似重复，请核对订货号", "Possible duplicate", "Mogući duplikat"])
def test_review_note_prevents_blind_creation(client, spare_workshop, note):
    w = spare_workshop
    # Replay uses the file hash, including the XLSX archive timestamps.
    data = workbook([["名称", "规格型号", "备注"], ["模块", "Series", note]])
    result = preview(client, w, data=data)
    assert not result["valid"] and result["rows"][0]["action"] == "review"
    assert commit(client, w, result).status_code == 400
    confirmed = preview(client, w, data=data, choices={2: "new"})
    assert confirmed["valid"] and confirmed["summary"]["created"] == 1
    assert commit(client, w, confirmed).status_code == 200
    assert preview(client, w, data=data)["rows"][0]["action"] == "unchanged"


def test_order_added_to_existing_part_is_visible_to_other_rows(client, spare_workshop):
    w = spare_workshop
    stored = bearing(client, w, model="MX", manufacturer="Acme")
    table = [HEAD, ["轴承", "PN-001", "ACME"], ["轴承", "MX", "Acme", "PN-001"]]
    checked = preview(client, w, table)
    assert checked["valid"] and checked["summary"] == {"created": 0, "updated": 1}
    assert {r["code"] for r in checked["rows"]} == {stored["code"]}
    assert commit(client, w, checked).status_code == 200
    saved = api_stock(client, w, stored)
    assert saved["order_number"] == "PN-001" and saved["model"] == "MX"


def test_conflicting_legacy_order_cannot_win_an_automatic_match(client, spare_workshop):
    w = spare_workshop
    bearing(client, w, model="6GK7542-5FX00-0XE0", order_number="6GK7542-5FX10-0XE0", manufacturer="Siemens")
    checked = preview(client, w, [HEAD, ["CP", "6GK7542-5FX10-0XE0", "西门子"]])
    assert not checked["valid"] and checked["rows"][0]["action"] == "review"


def test_placeholder_models_do_not_identify_spares(client, spare_workshop):
    from types import SimpleNamespace

    from app import spare_duplicates

    w = spare_workshop
    assert not preview(client, w, [HEAD, ["电源", "/", "ACME"]])["valid"]
    items = [SimpleNamespace(id=i, code=f"OLD-{i}", name_zh="电源", name_sr="", name_en="",
                             manufacturer="ACME", model="/", order_number="", is_active=True,
                             unit="piece", technical_parameters="") for i in (1, 2)]
    assert list(spare_duplicates.findings(items)) == []


def test_plain_models_keep_voltages_distinct_and_do_not_get_orders(client, spare_workshop):
    w = spare_workshop
    result = preview(client, w, [HEAD, ["电源", "PS-24", "Acme"], ["电源", "PS-48", "Acme"]])
    assert result["valid"] and result["summary"]["created"] == 2
    assert all(not r["source"]["order_number"] for r in result["rows"])
    assert commit(client, w, result).status_code == 200
    assert all(not find_part(client, w, r["code"])["order_number"] for r in result["rows"])
