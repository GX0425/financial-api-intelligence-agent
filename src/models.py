from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional

class ApiLink(BaseModel):
    module_en: str
    api_name_en: str
    playground_url: str

class Parameter(BaseModel):
    name: str
    type: str = ""
    required: bool = False
    example: str = ""

class RawApi(BaseModel):
    module_en: str
    api_name_en: str
    playground_url: str
    description_en: str = ""
    endpoint: str
    method: str = "GET"
    parameters: list[Parameter] = Field(default_factory=list)
    response_fields: list[str] = Field(default_factory=list)
    raw_response_sample: Optional[object] = None

class AnalyzedApi(BaseModel):
    module_en: str
    module_zh: str
    api_name_en: str
    api_name_zh: str
    purpose_zh: str
    endpoint: str
    method: str
    required_params: str
    example_params: str
    data_format: str = "JSON"
    response_fields: str
    data_source: str
    update_frequency: str
    playground_url: str
