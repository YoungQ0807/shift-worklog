"""Technical data is a real catalog field across old and new workbooks."""
import io
from uuid import uuid4

from openpyxl import load_workbook
import pytest

from .test_spares import BASE, amounts, api_part, api_receive, api_stock, spare_workshop
from .test_spares_excel import commit, find_part, preview


@pytest.mark.parametrize("language,parameters_label,maker_label", [
    ("zh", "主要技术参数", "生产厂家"),
    ("sr", "Glavni tehnički parametri", "Proizvođač"),
    ("en", "Main technical parameters", "Manufacturer"),
])
def test_export_catalog_roundtrip_preserves_technical_fields_and_live_stock(client, spare_workshop, language, parameters_label, maker_label):
    w = spare_workshop
    technical = "24 V DC\n8 outputs; 0–20 mA; type A/B"
    maker = "SYNTHETIC Manufacturer 01"
    part = api_part(client, w, code="000125-" + uuid4().hex[:6], technical_parameters=technical, manufacturer=maker)
    api_receive(client, w, part, 3)
    exported = client.get(BASE + "/export", headers=w["h"], params={"lang": language})
    assert exported.status_code == 200, exported.text
    book = load_workbook(io.BytesIO(exported.content), data_only=False)
    for sheet in book:
        labels = {cell.value: cell.column for cell in sheet[1]}
        assert parameters_label in labels and maker_label in labels
        assert sheet.cell(2, labels[parameters_label]).value == technical
        assert sheet.cell(2, labels[maker_label]).value == maker
        assert sheet.cell(2, labels[parameters_label]).data_type == "s"
        assert sheet.cell(2, labels[parameters_label]).alignment.wrap_text
    checked = preview(client, w, data=exported.content, lang=language)
    assert checked["valid"], checked
    assert commit(client, w, checked).status_code == 200
    actual = api_stock(client, w, part)
    assert actual["technical_parameters"] == technical and actual["manufacturer"] == maker
    assert amounts(actual) == (3, 0, 3)
    for path in ("/count-sheet", "/movements/export"):
        response = client.get(BASE + path, headers=w["h"], params={"lang": language})
        assert response.status_code == 200
        sheet = load_workbook(io.BytesIO(response.content)).active
        labels = {cell.value: cell.column for cell in sheet[1]}
        assert sheet.cell(2, labels[parameters_label]).value == technical
        assert sheet.cell(2, labels[maker_label]).value == maker


def test_old_workbooks_and_blank_new_cells_never_clear_existing_technical_data(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, technical_parameters="Original 24 V DC", manufacturer="Original maker")
    api_receive(client, w, part, 7)
    cases = [
        [["备件编码", "名称", "规格型号"], [part["code"], "Renamed", "Changed model"]],
        [["备件编码", "主要技术参数", "生产厂家"], [part["code"], None, ""]],
        [["备件编码", "主要技术参数", "生产厂家"], [part["code"], "  ", " \n"]],
    ]
    for rows in cases:
        checked = preview(client, w, rows)
        assert checked["valid"], checked
        assert commit(client, w, checked).status_code == 200
        result = api_stock(client, w, part)
        assert result["technical_parameters"] == "Original 24 V DC"
        assert result["manufacturer"] == "Original maker"
        assert amounts(result) == (7, 0, 7)


def test_technical_field_limits_are_reported_per_original_row_and_batch_is_atomic(client, spare_workshop):
    w = spare_workshop
    rows = [["备件编码", "名称", "主要技术参数", "生产厂家", "规格型号"],
            ["FIELD-GOOD", "Good row", "24 V DC", "Maker", "M1"],
            ["FIELD-BAD-MAKER", "Long maker", "24 V DC", "M" * 201, "M2"],
            ["FIELD-BAD-PARAM", "Long parameters", "P" * 10001, "Maker", "M3"]]
    checked = preview(client, w, rows)
    assert not checked["valid"]
    assert {error["row"] for error in checked["errors"]} == {3, 4}
    assert "200" in next(error["message"] for error in checked["errors"] if error["row"] == 3)
    assert "10000" in next(error["message"] for error in checked["errors"] if error["row"] == 4)
    assert commit(client, w, checked).status_code == 400
    assert find_part(client, w, "FIELD-GOOD") is None
    boundary = preview(client, w, [["备件编码", "名称", "主要技术参数", "生产厂家", "规格型号"],
                                    ["FIELD-LIMIT", "Boundary", "P" * 10000, "M" * 200, "M4"]])
    assert boundary["valid"], boundary
    assert commit(client, w, boundary).status_code == 200
    saved = find_part(client, w, "FIELD-LIMIT")
    assert saved["technical_parameters"] == "P" * 10000 and saved["manufacturer"] == "M" * 200


def test_inventory_export_searches_parameters_and_maker_like_catalog(client, spare_workshop):
    w = spare_workshop
    match = api_part(client, w, manufacturer="SYNTHETIC Unique Vendor", technical_parameters="Voltage 48 V DC")
    api_part(client, w, manufacturer="Other supplier", technical_parameters="12 V AC")
    for query in ("Unique Vendor", "48 V DC"):
        response = client.get(BASE + "/export", headers=w["h"], params={"q": query, "lang": "en"})
        assert response.status_code == 200
        sheet = load_workbook(io.BytesIO(response.content)).worksheets[0]
        assert sheet.max_row == 2 and sheet.cell(2, 1).value == match["code"]
