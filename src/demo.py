"""Synthetic, offline demonstration; no vendor data or credentials."""
from .models import ApiLink, RawApi, Parameter, AnalyzedApi
from .validator import validate
from .excel_writer import write_excel
from .io_utils import save_json


def run_demo():
    links, raws, analyzed = [], [], []
    for module, name, zh, slug, fields in [
        ("Company", "Company Profile", "公司资料", "profile", ["symbol", "companyName"]),
        ("Financials", "Annual Revenue", "年度收入", "revenue", ["symbol", "year", "revenue"]),
    ]:
        url = "https://example.invalid/docs/" + slug
        link = ApiLink(module_en=module, api_name_en=name, playground_url=url)
        raw = RawApi(**link.model_dump(), endpoint="/demo/" + slug,
                     parameters=[Parameter(name="symbol", required=True, example="DEMO")],
                     response_fields=fields)
        row = AnalyzedApi(**link.model_dump(), module_zh=module, api_name_zh=zh,
                          purpose_zh="模拟接口，仅用于展示", endpoint=raw.endpoint, method=raw.method,
                          required_params="symbol", example_params="symbol=DEMO",
                          response_fields=",".join(fields), data_source="Synthetic fixture",
                          update_frequency="Not applicable")
        links.append(link); raws.append(raw); analyzed.append(row)
    report = validate(links, raws, analyzed)
    if not report["ok"]:
        raise RuntimeError(report)
    save_json("output/demo_validation.json", report)
    write_excel(analyzed, "output/demo_catalog.xlsx")
