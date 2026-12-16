from __future__ import annotations

MODULE_ZH = {
    "Company Search": "公司与证券检索",
    "Stock Directory": "证券基础目录",
    "Company Information": "上市公司基本资料",
    "Quote": "实时行情",
    "Financial Statements": "财务报表与财务数据",
    "Charts": "历史行情与K线数据",
    "Economics": "宏观经济数据",
    "Earnings, Dividends, Splits": "财报、分红与拆股事件",
    "Earnings Transcript": "业绩说明会与财报电话会",
    "News": "金融行业新闻资讯",
    "Form 13F": "机构持仓披露",
    "Analyst": "分析师预期与评级",
    "Market Performance": "市场表现",
    "Technical Indicators": "技术分析指标",
    "ETF & Mutual Funds": "ETF与共同基金",
    "SEC Filings": "SEC监管披露",
    "Insider Trades": "内部人交易",
    "Indexes": "指数数据",
    "Market Hours": "交易时段与休市日",
    "Commodity": "大宗商品",
    "Discounted Cash Flow": "现金流折现估值",
    "Forex": "外汇",
    "Crypto": "加密资产",
    "Senate": "美国国会议员交易披露",
    "ESG": "ESG",
    "Commitment Of Traders": "交易商持仓报告",
    "Fundraisers": "融资与证券发行",
}

def source_frequency(module_en: str, api_name_en: str) -> tuple[str, str]:
    name = api_name_en.lower()
    if module_en == "SEC Filings":
        return "推断：SEC监管申报文件（待核实）", "未核实"
    if module_en == "Form 13F":
        return "推断：SEC Form 13F（待核实）", "未核实"
    if module_en == "Insider Trades":
        if "transaction type" in name:
            return "推断：SEC Form 3/4/5（待核实）", "未核实"
        return "推断：SEC Form 3/4/5（待核实）", "未核实"
    if module_en == "Quote":
        return "FMP（原始数据来源未核实）", "未核实"
    return "FMP（原始数据来源未核实）", "未核实"
