from __future__ import annotations
import json
from openai import OpenAI
from .models import RawApi, AnalyzedApi
from .source_rules import MODULE_ZH, source_frequency

SCHEMA = {
  "type": "object",
  "properties": {
    "results": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "api_name_en": {"type": "string"},
          "api_name_zh": {"type": "string"},
          "purpose_zh": {"type": "string"}
        },
        "required": ["api_name_en","api_name_zh","purpose_zh"],
        "additionalProperties": False
      }
    }
  },
  "required": ["results"],
  "additionalProperties": False
}

INSTRUCTIONS = """你是金融数据产品规划，负责把 FMP API 文档标准化为正式的中文金融数据接口目录。
你只处理语义，不得修改事实字段。
要求：
1. api_name_zh 使用中国金融数据产品常用术语，不做生硬直译。例如 Stock Symbol Search -> 证券代码检索。
2. purpose_zh 使用“获取/根据 + 数据对象/主要内容 + 用于 + 业务或分析场景”的完整一句话。
3. 不虚构网页未提供的指标、监管来源、更新频率。
4. CIK/CUSIP/ISIN/ETF/SEC 等专业缩写保留。
5. 每个输入必须一一对应返回,api_name_en 原样返回。
"""

class FinancialAnalyzer:
    def __init__(self, model: str = "gpt-6.3-astra"):
        self.client = OpenAI()
        self.model = model

    def analyze_batch(self, raws: list[RawApi]) -> list[AnalyzedApi]:
        payload = [{
            "module_en": r.module_en,
            "api_name_en": r.api_name_en,
            "description_en": r.description_en,
            "endpoint": r.endpoint,
            "parameters": [p.model_dump() for p in r.parameters],
            "response_fields": r.response_fields,
        } for r in raws]
        resp = self.client.responses.create(
            model=self.model,
            instructions=INSTRUCTIONS,
            input=json.dumps(payload, ensure_ascii=False),
            text={"format": {
                "type": "json_schema",
                "name": "fmp_financial_analysis",
                "strict": True,
                "schema": SCHEMA,
            }},
        )
        rows = json.loads(resp.output_text)["results"]
        expected = [r.api_name_en for r in raws]
        actual = [x["api_name_en"] for x in rows]
        if len(set(expected)) != len(expected) or sorted(expected) != sorted(actual):
            raise ValueError("Semantic output does not match input API names uniquely")
        semantic = {x["api_name_en"]: x for x in rows}
        out = []
        for r in raws:
            s = semantic[r.api_name_en]
            required = ",".join(p.name for p in r.parameters if p.required) or "无"
            examples = ",".join(f"{p.name}={p.example}" for p in r.parameters if p.example) or "无"
            source, freq = source_frequency(r.module_en, r.api_name_en)
            out.append(AnalyzedApi(
                module_en=r.module_en,
                module_zh=MODULE_ZH.get(r.module_en, r.module_en),
                api_name_en=r.api_name_en,
                api_name_zh=s["api_name_zh"],
                purpose_zh=s["purpose_zh"],
                endpoint=r.endpoint,
                method=r.method,
                required_params=required,
                example_params=examples,
                data_format="JSON",
                response_fields=",".join(r.response_fields),
                data_source=source,
                update_frequency=freq,
                playground_url=r.playground_url,
            ))
        return out
