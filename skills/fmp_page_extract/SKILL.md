---
name: fmp-page-extract
description: 从一个 FMP Playground 页面提取 API 事实元数据。
---
# FMP 页面信息提取

## 目标
将一个 Playground 页面转换为确定性的结构化事实。

## 提取内容
- 英文 API 标题
- 官方英文描述
- `/stable/...` Endpoint 路径
- HTTP 请求方式
- 查询参数：名称、类型、是否必填、示例值
- 准确的返回字段键名

## 规则
- 本 Skill 中不得翻译或改写事实内容。
- 必填参数只能根据 Playground 的必填标记确定。
- 从业务参数输出中移除 `apikey`。
- 如果存在 `FMP_API_KEY`，优先使用 FMP 示例 Endpoint 返回的真实 JSON 键名。
- 否则将 Playground 的 Response Sample 切换为 Raw 并解析 JSON。
- 不得根据人类可读的列标签推断 camelCase 返回字段键名。
- 如果无法提取返回字段，保留 `response_fields=[]`，由校验流程标记问题。
- 每个 API 在 `data/raw/` 中保存元数据检查点，不保存完整响应样本。未找到明确 Endpoint 时停止，不推断路径。
