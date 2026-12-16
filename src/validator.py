from __future__ import annotations
from collections import Counter, defaultdict
from .models import ApiLink, RawApi, AnalyzedApi


def validate(discovered: list[ApiLink], raws: list[RawApi], analyzed: list[AnalyzedApi]) -> dict:
    errors, warnings = [], []
    disc_urls = [x.playground_url for x in discovered]
    raw_urls = [x.playground_url for x in raws]
    ana_urls = [x.playground_url for x in analyzed]
    if len(set(disc_urls)) != len(disc_urls): errors.append("Discovery contains duplicate URLs")
    missing_raw = sorted(set(disc_urls) - set(raw_urls))
    missing_analyzed = sorted(set(disc_urls) - set(ana_urls))
    if missing_raw: errors.append(f"Missing raw APIs: {len(missing_raw)}")
    if missing_analyzed: errors.append(f"Missing analyzed APIs: {len(missing_analyzed)}")
    for label, urls in [("raw", raw_urls), ("analyzed", ana_urls)]:
        if len(urls) != len(set(urls)) or set(urls) != set(disc_urls):
            errors.append(f"Unexpected or duplicate {label} URLs")
    raw_by_url = {r.playground_url: r for r in raws}
    for a in analyzed:
        r = raw_by_url.get(a.playground_url)
        if r and (a.endpoint != r.endpoint or a.method != r.method or
                  a.response_fields != ",".join(r.response_fields) or
                  a.required_params != (",".join(p.name for p in r.parameters if p.required) or "无") or
                  a.example_params != (",".join(f"{p.name}={p.example}" for p in r.parameters if p.example) or "无")):
            errors.append(f"Fact mismatch: {a.playground_url}")
    endpoints = [x.endpoint for x in analyzed if x.endpoint]
    dup_ep = [k for k,v in Counter(endpoints).items() if v > 1]
    if dup_ep: warnings.append(f"Duplicate endpoints: {dup_ep}")
    for x in analyzed:
        if not x.api_name_zh or not x.purpose_zh or not x.endpoint:
            errors.append(f"Incomplete analyzed row: {x.playground_url}")
        if not x.response_fields:
            warnings.append(f"Empty response fields: {x.playground_url}")
    by_module = defaultdict(lambda: {"discovered":0,"analyzed":0})
    for x in discovered: by_module[x.module_en]["discovered"] += 1
    for x in analyzed: by_module[x.module_en]["analyzed"] += 1
    for m,c in by_module.items():
        if c["discovered"] != c["analyzed"]:
            errors.append(f"Module count mismatch {m}: {c}")
    return {
        "ok": not errors,
        "discovered": len(discovered),
        "raw": len(raws),
        "analyzed": len(analyzed),
        "by_module": dict(by_module),
        "errors": errors,
        "warnings": warnings,
    }
