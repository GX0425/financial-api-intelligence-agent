from src.demo import run_demo
from src.extractor import _fields_from_json, _parse_parameter_text
from src.validator import validate
from src.models import ApiLink
from openpyxl import load_workbook


def test_demo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    run_demo()
    wb = load_workbook(tmp_path / "output/demo_catalog.xlsx")
    assert len(wb.sheetnames) == 3
    assert wb.worksheets[0].cell(4, 3).value == 2


def test_fields():
    assert _fields_from_json([{"symbol": "DEMO"}, {"revenue": 1}]) == ["symbol", "revenue"]


def test_auth_parameter_excluded():
    assert [p.name for p in _parse_parameter_text("Parameters\nsymbol*\nstring\napikey\nstring\nResponse")] == ["symbol"]


def test_missing_record():
    assert not validate([ApiLink(module_en="Demo", api_name_en="Test", playground_url="https://example.invalid")], [], [])["ok"]
