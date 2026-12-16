from pathlib import Path
from typing import Any
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment
from openpyxl.utils import get_column_letter


# ============================================================
# Excel 表头
# ============================================================

HEADERS = [
    "接口分类",
    "接口名称",
    "接口作用",
    "Endpoint",
    "请求方式",
    "必填参数",
    "示例参数",
    "数据格式",
    "返回字段",
    "数据来源",
    "更新频率",
]


# ============================================================
# Sheet 名处理
# ============================================================

def safe_sheet_name(name: str) -> str:
    """
    Excel Sheet 名最长 31 个字符，
    且不能包含以下字符：
    : \\ / ? * [ ]
    """

    invalid_chars = [":", "\\", "/", "?", "*", "[", "]"]

    for char in invalid_chars:
        name = name.replace(char, "_")

    name = name.strip()

    if not name:
        name = "未分类"

    return name[:31]


# ============================================================
# Excel 单元格值标准化
# ============================================================

def normalize_value(value: Any) -> str:
    """
    将 None / list / dict 等转换为适合写入 Excel 的字符串。
    """

    if value is None:
        return ""

    if isinstance(value, list):
        return ",".join(str(x) for x in value)

    if isinstance(value, dict):
        return ",".join(
            f"{k}={v}"
            for k, v in value.items()
        )

    return str(value)


# ============================================================
# AnalyzedApi -> Excel 行
# ============================================================

def analyzed_api_to_dict(item: Any) -> dict:
    """
    将 AnalyzedApi 对象转换成最终 Excel 所需格式。

    同时兼容：
    1. Pydantic AnalyzedApi
    2. 普通 dict
    """

    # ---------------------------------------------
    # Pydantic 对象
    # ---------------------------------------------

    if hasattr(item, "model_dump"):
        data = item.model_dump()

    # ---------------------------------------------
    # 普通 dict
    # ---------------------------------------------

    elif isinstance(item, dict):
        data = item.copy()

    else:
        raise TypeError(
            f"不支持的数据类型：{type(item).__name__}"
        )

    # ---------------------------------------------
    # 如果已经是最终中文 Excel 格式
    # ---------------------------------------------

    if "接口分类" in data:

        result = {}

        for header in HEADERS:
            result[header] = normalize_value(
                data.get(header, "")
            )

        return result

    # ---------------------------------------------
    # AnalyzedApi 字段 -> Excel 中文字段
    # ---------------------------------------------

    return {
        "接口分类": normalize_value(
            data.get("module_zh", "")
            or data.get("module_en", "")
        ),

        "接口名称": normalize_value(
            data.get("api_name_zh", "")
            or data.get("api_name_en", "")
        ),

        "接口作用": normalize_value(
            data.get("purpose_zh", "")
        ),

        "Endpoint": normalize_value(
            data.get("endpoint", "")
        ),

        "请求方式": normalize_value(
            data.get("method", "GET")
        ),

        "必填参数": normalize_value(
            data.get("required_params", "")
        ),

        "示例参数": normalize_value(
            data.get("example_params", "")
        ),

        "数据格式": normalize_value(
            data.get("data_format", "JSON")
        ),

        "返回字段": normalize_value(
            data.get("response_fields", "")
        ),

        "数据来源": normalize_value(
            data.get("data_source", "")
        ),

        "更新频率": normalize_value(
            data.get("update_frequency", "")
        ),
    }


# ============================================================
# 获取模块名称
# ============================================================

def get_module_name(item: dict) -> str:
    """
    获取 Excel Sheet 对应的模块名称。
    """

    return (
        item.get("接口分类")
        or item.get("module_zh")
        or item.get("module_en")
        or item.get("module_cn")
        or item.get("module")
        or item.get("category")
        or item.get("module_name")
        or "未分类"
    )


# ============================================================
# 接口 Sheet 格式
# ============================================================

def format_api_sheet(ws) -> None:
    """
    设置接口 Sheet 样式。

    注意：
    不设置任何背景颜色。
    """

    # ---------------------------------------------
    # 表头
    # ---------------------------------------------

    for cell in ws[1]:

        cell.font = Font(
            bold=True
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )

    # ---------------------------------------------
    # 数据区域
    # ---------------------------------------------

    for row in ws.iter_rows(
        min_row=2
    ):

        for cell in row:

            if cell.data_type == "f":
                cell.data_type = "s"
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

    # ---------------------------------------------
    # 冻结第一行
    # ---------------------------------------------

    ws.freeze_panes = "A2"

    # ---------------------------------------------
    # 自动筛选
    # ---------------------------------------------

    if ws.max_row >= 1:
        ws.auto_filter.ref = ws.dimensions

    # ---------------------------------------------
    # 列宽
    # ---------------------------------------------

    column_widths = {
        1: 18,   # 接口分类
        2: 28,   # 接口名称
        3: 55,   # 接口作用
        4: 35,   # Endpoint
        5: 12,   # 请求方式
        6: 30,   # 必填参数
        7: 55,   # 示例参数
        8: 12,   # 数据格式
        9: 70,   # 返回字段
        10: 35,  # 数据来源
        11: 35,  # 更新频率
    }

    for col_idx, width in column_widths.items():

        if col_idx <= ws.max_column:

            column_letter = get_column_letter(
                col_idx
            )

            ws.column_dimensions[
                column_letter
            ].width = width

    # ---------------------------------------------
    # 表头行高
    # ---------------------------------------------

    ws.row_dimensions[1].height = 24


# ============================================================
# 接口总览 Sheet 格式
# ============================================================

def format_overview_sheet(ws) -> None:
    """
    设置接口总览 Sheet 样式。

    不设置背景颜色。
    """

    # ---------------------------------------------
    # 表头
    # ---------------------------------------------

    for cell in ws[1]:

        cell.font = Font(
            bold=True
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

    # ---------------------------------------------
    # 数据区域
    # ---------------------------------------------

    for row in ws.iter_rows(
        min_row=2
    ):

        for cell in row:

            if cell.data_type == "f":
                cell.data_type = "s"
            cell.alignment = Alignment(
                vertical="center",
            )

    # ---------------------------------------------
    # 冻结
    # ---------------------------------------------

    ws.freeze_panes = "A2"

    # ---------------------------------------------
    # 自动筛选
    # ---------------------------------------------

    if ws.max_row >= 1:
        ws.auto_filter.ref = ws.dimensions

    # ---------------------------------------------
    # 列宽
    # ---------------------------------------------

    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 30
    ws.column_dimensions["C"].width = 15

    ws.row_dimensions[1].height = 24


# ============================================================
# 主函数
# ============================================================

def write_excel(
    module_results,
    output_path: str,
) -> None:
    """
    将 Agent 分析结果写入 Excel。

    支持 agent.py 当前传入的：

        list[AnalyzedApi]

    同时兼容：

        list[dict]

    和：

        {
            "公司与证券检索": [
                {...},
                {...}
            ]
        }

    最终输出：

        接口总览
        公司与证券检索
        证券基础目录
        上市公司基本资料
        ...
    """

    output_path = Path(
        output_path
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # ========================================================
    # 统一转换成：
    #
    # {
    #     "公司与证券检索": [
    #         {...}
    #     ]
    # }
    # ========================================================

    grouped = defaultdict(list)

    # --------------------------------------------------------
    # 情况 1：
    # agent.py 当前传入 list[AnalyzedApi]
    # --------------------------------------------------------

    if isinstance(
        module_results,
        list,
    ):

        for item in module_results:

            converted = analyzed_api_to_dict(
                item
            )

            module_name = get_module_name(
                converted
            )

            grouped[
                module_name
            ].append(
                converted
            )

    # --------------------------------------------------------
    # 情况 2：
    # 已经是按模块分组的 dict
    # --------------------------------------------------------

    elif isinstance(
        module_results,
        dict,
    ):

        for module_name, api_list in module_results.items():

            if not isinstance(
                api_list,
                list,
            ):
                continue

            for item in api_list:

                converted = analyzed_api_to_dict(
                    item
                )

                # 如果没有接口分类
                # 使用外层模块名称
                if not converted.get(
                    "接口分类"
                ):

                    converted[
                        "接口分类"
                    ] = str(
                        module_name
                    )

                grouped[
                    str(module_name)
                ].append(
                    converted
                )

    else:

        raise TypeError(
            "module_results 必须是 "
            "list 或 dict，"
            f"当前类型为："
            f"{type(module_results).__name__}"
        )

    module_results = dict(
        grouped
    )

    # ========================================================
    # 创建 Excel
    # ========================================================

    wb = Workbook()

    # 删除默认 Sheet
    default_ws = wb.active
    wb.remove(
        default_ws
    )

    # ========================================================
    # 接口总览
    # ========================================================

    overview_ws = wb.create_sheet(
        "接口总览"
    )

    overview_ws.append(
        [
            "序号",
            "接口分类",
            "接口数量",
        ]
    )

    total_count = 0

    for index, (
        module_name,
        api_list,
    ) in enumerate(
        module_results.items(),
        start=1,
    ):

        api_count = len(
            api_list
        )

        total_count += api_count

        overview_ws.append(
            [
                index,
                module_name,
                api_count,
            ]
        )

    # --------------------------------------------------------
    # 总计
    # --------------------------------------------------------

    overview_ws.append(
        [
            "",
            "合计",
            total_count,
        ]
    )

    format_overview_sheet(
        overview_ws
    )

    # ========================================================
    # 每个模块单独一个 Sheet
    # ========================================================

    for (
        module_name,
        api_list,
    ) in module_results.items():

        sheet_name = safe_sheet_name(
            str(module_name)
        )

        # ----------------------------------------------------
        # 防止 Sheet 名重复
        # ----------------------------------------------------

        original_name = sheet_name
        counter = 1

        while sheet_name in wb.sheetnames:

            suffix = f"_{counter}"

            sheet_name = (
                original_name[
                    :31 - len(suffix)
                ]
                + suffix
            )

            counter += 1

        # ----------------------------------------------------
        # 创建 Sheet
        # ----------------------------------------------------

        ws = wb.create_sheet(
            sheet_name
        )

        # ----------------------------------------------------
        # 表头
        # ----------------------------------------------------

        ws.append(
            HEADERS
        )

        # ----------------------------------------------------
        # 数据
        # ----------------------------------------------------

        for api in api_list:

            row = []

            for header in HEADERS:

                value = api.get(
                    header,
                    "",
                )

                row.append(
                    normalize_value(
                        value
                    )
                )

            ws.append(
                row
            )

        # ----------------------------------------------------
        # 格式
        # ----------------------------------------------------

        format_api_sheet(
            ws
        )

    # ========================================================
    # 防止没有数据时 Excel 无 Sheet
    # ========================================================

    if not wb.sheetnames:

        ws = wb.create_sheet(
            "接口总览"
        )

        ws.append(
            [
                "序号",
                "接口分类",
                "接口数量",
            ]
        )

    # ========================================================
    # 保存
    # ========================================================

    wb.save(
        output_path
    )

    print(
        f"[Excel] 已生成：{output_path} "
        f"| 模块数：{len(module_results)} "
        f"| 接口数：{total_count}"
    )