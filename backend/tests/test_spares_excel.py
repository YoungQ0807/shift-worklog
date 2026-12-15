"""Spare imports protect live quantities and can be confirmed exactly once."""

import io
import json
from decimal import Decimal
from uuid import uuid4

from openpyxl import Workbook, load_workbook

from .test_spares import BASE, amounts, api_part, api_receive, api_stock, api_usage, spare_workshop  # noqa: F401


def workbook(rows):
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def preview(client, w, rows=None, *, data=None, mode="catalog", lang="zh", choices=None, equipment_mode="append"):
    response = client.post(BASE + "/import/preview", headers=w["h"], params={"mode": mode, "lang": lang, "equipment_mode": equipment_mode},
                           data={"choices": json.dumps(choices or {})},
                           files={"file": ("spares.xlsx", data if data is not None else workbook(rows),
                                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert response.status_code == 200, response.text
    return response.json()


def commit(client, w, value):
    return client.post(BASE + "/import/commit", headers=w["h"], json={"token": value["token"]})


def find_part(client, w, code):
    response = client.get(BASE, headers=w["h"], params={"q": code, "page_size": 200})
    assert response.status_code == 200, response.text
    return next((item for item in response.json()["items"] if item["code"] == code), None)


def test_preview_is_read_only_and_confirmation_is_idempotent(client, spare_workshop):
    w = spare_workshop
    rows = [["备件编码", "名称", "规格型号", "单位", "最低库存", "适用设备编号"],
            ["000125", "模拟量输出模块", "6ES7532-5HF00-0AB0", "个", 2, w["equipment"]["code"]]]
    checked = preview(client, w, rows)
    assert checked["valid"] and checked["summary"] == {"created": 1, "updated": 0}
    assert find_part(client, w, "000125") is None
    first = commit(client, w, checked)
    assert first.status_code == 200, first.text
    assert first.json()["applied"] and first.json()["created"] == 1
    second = commit(client, w, checked)
    assert second.status_code == 200 and second.json() == first.json()
    part = find_part(client, w, "000125")
    assert part["model"] == "6ES7532-5HF00-0AB0" and part["equipment_ids"] == [w["equipment"]["id"]]
    assert amounts(part) == (0, 0, 0)


def test_one_bad_row_blocks_the_entire_batch_with_original_row_numbers(client, spare_workshop):
    w = spare_workshop
    checked = preview(client, w, [["备件编码", "名称", "单位", "规格型号"],
                                  ["OK-01", "Good", "个", "M1"], [125, "Numeric loses leading zeros", "个", "M1"],
                                  ["OK-01", "Duplicate", "个", "M1"], ["BAD-UNIT", "Wrong unit", "box", "M1"]])
    assert not checked["valid"]
    assert {error["row"] for error in checked["errors"]} == {3, 4, 5}
    assert commit(client, w, checked).status_code == 400
    assert find_part(client, w, "OK-01") is None
    assert find_part(client, w, "BAD-UNIT") is None


def test_catalog_update_never_overwrites_live_stock_or_blank_translations(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, code="000125", name={"zh": "原名称", "sr": "Modul", "en": "Module"},
                    note={"zh": "中文备注", "sr": "Napomena", "en": "Note"})
    api_receive(client, w, part, 7)
    before = api_stock(client, w, part)
    checked = preview(client, w, [["备件编码", "名称 zh", "名称 sr", "规格型号", "数量", "备注 zh"],
                                  ["000125", "新名称", "", "Changed/model", 999, "新备注"]])
    assert checked["valid"], checked
    response = commit(client, w, checked)
    assert response.status_code == 200, response.text
    after = api_stock(client, w, part)
    assert amounts(after) == amounts(before) == (7, 0, 7)
    assert after["name"]["zh"] == "新名称" and after["name"]["sr"] == "Modul" and after["name"]["en"] == "Module"
    assert after["note"]["zh"] == "新备注" and after["note"]["sr"] == "Napomena"
    assert after["model"] == "Changed/model"


def test_initial_stock_allows_multiple_locations_but_not_reinitialization(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, code="000125")
    rows = [["备件编码", "库位", "期初数量"], ["000125", "A-02", 5], ["000125", "B-01", 2], ["000125", "C-00", 0]]
    checked = preview(client, w, rows, mode="initial")
    assert checked["valid"], checked
    assert amounts(api_stock(client, w, part)) == (0, 0, 0)
    response = commit(client, w, checked)
    assert response.status_code == 200, response.text
    assert commit(client, w, checked).json() == response.json()
    after = api_stock(client, w, part)
    assert amounts(after) == (7, 0, 7)
    assert {b["location"]: Decimal(str(b["quantity"])) for b in after["balances"]} == {"A-02": 5, "B-01": 2, "C-00": 0}
    checked_again = preview(client, w, rows, mode="initial")
    assert not checked_again["valid"]
    assert commit(client, w, checked_again).status_code == 400
    assert amounts(api_stock(client, w, part)) == (7, 0, 7)


def counted_file(client, w, actual, reason):
    response = client.get(BASE + "/count-sheet", headers=w["h"], params={"lang": "en"})
    assert response.status_code == 200, response.text
    wb = load_workbook(io.BytesIO(response.content))
    sheet = wb.active
    labels = {cell.value: cell.column for cell in sheet[1]}
    sheet.cell(2, labels["Counted quantity"], actual)
    sheet.cell(2, labels["Difference reason"], reason)
    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def test_count_import_checks_version_and_writes_only_the_difference(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, code="000125")
    api_receive(client, w, part, 5)
    checked = preview(client, w, data=counted_file(client, w, 4, "Physical count"), mode="count", lang="en")
    assert checked["valid"], checked
    api_receive(client, w, part, 1)
    stale = commit(client, w, checked)
    assert stale.status_code == 409, stale.text
    assert amounts(api_stock(client, w, part)) == (6, 0, 6)
    fresh = preview(client, w, data=counted_file(client, w, 0, "Empty bin"), mode="count", lang="en")
    assert fresh["valid"], fresh
    response = commit(client, w, fresh)
    assert response.status_code == 200, response.text
    assert commit(client, w, fresh).json() == response.json()
    assert amounts(api_stock(client, w, part)) == (0, 0, 0)
    entries = client.get(BASE + "/movements", headers=w["h"], params={"spare_id": part["id"]}).json()["items"]
    counts = [entry for entry in entries if entry["kind"] == "count"]
    assert len(counts) == 1 and Decimal(str(counts[0]["quantity"])) == -6


def test_catalog_conflict_rolls_back_earlier_rows(client, spare_workshop):
    w = spare_workshop
    first = api_part(client, w, code="FIRST", model="Before A")
    second = api_part(client, w, code="SECOND", model="Before B")
    checked = preview(client, w, [["备件编码", "规格型号"], ["FIRST", "Imported A"], ["SECOND", "Imported B"]])
    assert checked["valid"]
    changed = client.patch(f"{BASE}/{second['id']}", headers=w["h"], json={"model": "Concurrent B"})
    assert changed.status_code == 200, changed.text
    response = commit(client, w, checked)
    assert response.status_code == 409, response.text
    assert api_stock(client, w, first)["model"] == "Before A"
    assert api_stock(client, w, second)["model"] == "Concurrent B"


def test_export_keeps_codes_and_formula_like_text_as_text_and_quantity_numeric(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, code="000125", model='=HYPERLINK("https://example.invalid")')
    api_receive(client, w, part, 3)
    response = client.get(BASE + "/export", headers=w["h"], params={"lang": "en"})
    assert response.status_code == 200, response.text
    wb = load_workbook(io.BytesIO(response.content), data_only=False)
    ws = wb.worksheets[0]
    columns = {c.value: c.column for c in ws[1]}
    assert ws.cell(2, columns["Spare code"]).value == "000125"
    assert ws.cell(2, columns["Spare code"]).data_type == "s"
    assert ws.cell(2, columns["Model"]).data_type == "s"
    assert ws.cell(2, columns["Quantity"]).value == 3
    assert ws.cell(2, columns["Quantity"]).data_type == "n"
    assert len(wb.worksheets) == 2
    movements = client.get(BASE + "/movements/export", headers=w["h"], params={"lang": "sr"})
    assert movements.status_code == 200
    assert load_workbook(io.BytesIO(movements.content)).active.max_row == 2


def test_templates_support_all_languages_and_bad_files_are_rejected(client, spare_workshop):
    w = spare_workshop
    for language, code_label in (("zh", "备件编码"), ("sr", "Šifra rezervnog dela"), ("en", "Spare code")):
        response = client.get(BASE + "/template", headers=w["h"], params={"lang": language})
        assert response.status_code == 200, response.text
        sheet = load_workbook(io.BytesIO(response.content)).active
        assert sheet.cell(1, 1).value == code_label
        assert sheet.cell(2, 1).number_format == "@" and sheet.column_dimensions["A"].number_format == "@"
        labels = {cell.value: cell.column for cell in sheet[1]}
        minimum = {"zh": "最低库存", "sr": "Minimalna zaliha", "en": "Minimum stock"}[language]
        parameters = {"zh": "主要技术参数", "sr": "Glavni tehnički parametri", "en": "Main technical parameters"}[language]
        manufacturer = {"zh": "生产厂家", "sr": "Proizvođač", "en": "Manufacturer"}[language]
        assert sheet.cell(2, labels[minimum]).number_format != "@"
        assert sheet.cell(2, labels[parameters]).number_format == "@"
        assert sheet.cell(2, labels[manufacturer]).number_format == "@"
    response = client.post(BASE + "/import/preview", headers=w["h"], files={"file": ("bad.xlsx", b"not a workbook")})
    assert response.status_code == 400
    formulas = preview(client, w, [["备件编码", "名称"], ["=1+1", "Formula code"]])
    assert not formulas["valid"] and formulas["errors"][0]["row"] == 2


def test_import_token_is_bound_to_its_user_and_workshop(client, spare_workshop, admin_h, leader_h):
    w = spare_workshop
    checked = preview(client, w, [["备件编码", "名称", "规格型号"], ["SECURE", "Secure import", "M1"]])
    response = client.post(BASE + "/import/commit", headers=admin_h, json={"token": checked["token"]})
    assert response.status_code == 404, response.text
    response = client.post(BASE + "/import/preview", headers=leader_h,
                           files={"file": ("spares.xlsx", workbook([["备件编码", "名称"], ["NO", "No"]]))})
    assert response.status_code == 403
    assert find_part(client, w, "SECURE") is None


def test_inventory_export_uses_current_search_and_machine_filters(client, spare_workshop):
    w = spare_workshop
    match = api_part(client, w, code="MATCH-0001", model="6ES7532-5HF00-0AB0")
    api_part(client, w, code="OTHER-0002", model="Other", equipment_ids=[])
    response = client.get(BASE + "/export", headers=w["h"], params={
        "q": "6ES7532", "equipment_id": w["equipment"]["id"], "lang": "en",
    })
    assert response.status_code == 200, response.text
    sheet = load_workbook(io.BytesIO(response.content)).worksheets[0]
    assert sheet.max_row == 2 and sheet.cell(2, 1).value == match["code"]


def test_reuploading_the_same_blank_code_sheet_keeps_its_generated_code(client, spare_workshop):
    w = spare_workshop
    content = workbook([["备件编码", "名称", "规格型号", "单位"], ["", "Legacy module", "Old-001", "个"]])
    first = preview(client, w, data=content)
    assert first["valid"] and first["rows"][0]["generated_code"]
    code = first["rows"][0]["code"]
    assert commit(client, w, first).status_code == 200
    second = preview(client, w, data=content)
    assert second["rows"][0]["code"] == code and second["summary"] == {"created": 0, "updated": 0}
    assert second["rows"][0]["action"] == "unchanged"
    assert commit(client, w, second).status_code == 200
    rows = client.get(BASE, headers=w["h"], params={"q": "Old-001"}).json()["items"]
    assert len(rows) == 1 and rows[0]["code"] == code


def test_inventory_export_stock_filter_uses_available_after_reservations(client, spare_workshop):
    w = spare_workshop
    low = api_part(client, w, code="LOW", minimum_qty=2)
    enough = api_part(client, w, code="ENOUGH", minimum_qty=1)
    api_receive(client, w, low, 3)
    api_receive(client, w, enough, 5)
    api_usage(client, w, low, quantity=2)
    response = client.get(BASE + "/export", headers=w["h"], params={"stock_status": "low"})
    assert response.status_code == 200, response.text
    rows = list(load_workbook(io.BytesIO(response.content)).worksheets[0].values)
    assert [row[0] for row in rows[1:]] == ["LOW"]
    api_usage(client, w, low, quantity=1)
    response = client.get(BASE + "/export", headers=w["h"], params={"stock_status": "in_stock"})
    assert response.status_code == 200, response.text
    rows = list(load_workbook(io.BytesIO(response.content)).worksheets[0].values)
    assert [row[0] for row in rows[1:]] == ["ENOUGH"]


def test_catalog_import_queues_translation_only_after_commit_and_keeps_manual_columns(client, spare_workshop, monkeypatch):
    from contextlib import nullcontext
    from app import translation_service, translator
    from app.db import SessionLocal
    from app.models import SpareImportBatch, SparePart

    w = spare_workshop
    def no_synchronous_translation(*_args, **_kwargs):
        raise AssertionError("Catalog import must not call synchronous name translation")
    monkeypatch.setattr(translation_service, "fill_names", no_synchronous_translation)
    checked = preview(client, w, [
        ["备件编码", "名称 zh", "名称 sr", "名称 en", "单位", "备注 zh", "备注 sr", "备注 en", "规格型号"],
        ["ASYNC-01", "模块一", "Ručno ime", "Manual name", "个", "中文备注", "Ručna napomena", "Manual note", "M1"],
        ["ASYNC-02", "模块二", "", "", "个", "备注二", "", "", "M2"],
    ])
    assert checked["valid"], checked
    queued = []
    def enqueue(part_id):
        with SessionLocal() as db:
            part = db.get(SparePart, part_id)
            assert part is not None  # A different connection can see committed catalog rows.
            assert db.get(SpareImportBatch, checked["token"]).status == "committed"
            queued.append((part_id, part.code, part.name_sr, part.name_en, part.note_sr, part.note_en))
    monkeypatch.setattr(translation_service, "enqueue_spare", enqueue)
    response = commit(client, w, checked)
    assert response.status_code == 200, response.text
    assert {row[1] for row in queued} == {"ASYNC-01", "ASYNC-02"}
    manual = next(row for row in queued if row[1] == "ASYNC-01")
    assert manual[2:] == ("Ručno ime", "Manual name", "Ručna napomena", "Manual note")
    assert commit(client, w, checked).json() == response.json()
    assert len(queued) == 2
    translated = []
    def fake_translate(text, *_args, **_kwargs):
        translated.append(text)
        return {"source_lang": "zh", "zh": text, "sr": "[sr]" + text, "en": "[en]" + text}
    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator, "translate", fake_translate)
    monkeypatch.setattr(translation_service, "client_factory", lambda: nullcontext(None))
    assert translation_service.translate_spare(manual[0]) == "done"
    assert translated == []  # A complete manually supplied record never needs machine translation.
    partial = next(row for row in queued if row[1] == "ASYNC-02")
    assert translation_service.translate_spare(partial[0]) == "done"
    with SessionLocal() as db:
        preserved = db.get(SparePart, manual[0])
        assert (preserved.name_sr, preserved.name_en, preserved.note_sr, preserved.note_en) == manual[2:]
        filled = db.get(SparePart, partial[0])
        assert filled.name_zh == "模块二" and filled.name_sr == "[sr]模块二" and filled.note_en == "[en]备注二"
    opening = preview(client, w, [["备件编码", "库位", "期初数量"], ["ASYNC-01", "A-01", 2]], mode="initial")
    assert commit(client, w, opening).status_code == 200
    counted = preview(client, w, data=counted_file(client, w, 2, "No difference"), mode="count", lang="en")
    assert commit(client, w, counted).status_code == 200
    assert len(queued) == 2  # Quantity-only imports never enqueue catalog translations.


def test_device_unit_imports_from_any_language_label(client, spare_workshop):
    w = spare_workshop
    checked = preview(client, w, [["备件编码", "名称", "单位", "规格型号"], ["DEV-01", "变频器", "台", "M1"], ["DEV-02", "Pump", "unit", "M1"],
                                  ["PCS-01", "Fuse", "pcs", "M1"]])
    assert checked["valid"], checked
    assert commit(client, w, checked).status_code == 200
    assert find_part(client, w, "DEV-01")["unit"] == "device" and find_part(client, w, "DEV-02")["unit"] == "device"
    assert find_part(client, w, "PCS-01")["unit"] == "piece"
