"""Catalog reconciliation through the authenticated preview and commit endpoints."""

import io
from decimal import Decimal
from uuid import uuid4

import pytest
from openpyxl import load_workbook

from .test_spares import BASE, amounts, api_part, api_receive, api_stock, spare_workshop  # noqa: F401
from .test_spares_excel import commit, find_part, preview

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
