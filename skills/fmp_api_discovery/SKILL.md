---
name: fmp-api-discovery
description: 自动发现 FMP Playground 中的全部模块和 API 页面，不硬编码模块数或接口数。
---
# FMP API 接口发现

## 目标
根据给定种子页面中展示的导航，建立 FMP Playground 模块和 API 页面 URL 的权威目录。

## 规则
- 以实时 Playground 导航为事实来源。
- 不得硬编码任何固定模块或接口数量。
- 保留页面中的模块顺序和 API 顺序。
- 按规范化后的 Playground URL 去重。
- 不得根据记忆推断缺失的 API。
- 只输出事实发现字段：`module_en`、`api_name_en`、`playground_url`。
- 将检查点保存到 `data/catalog.json`。

## 校验
- URL 必须包含 `/playground/`。
- 每个 API 必须且只能归属于一个发现的模块。
- 发现完成后报告模块数量和 API 数量。
