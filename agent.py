from __future__ import annotations

import argparse
import asyncio
import os
from dotenv import load_dotenv

from pathlib import Path

import yaml

from src.discovery import discover
from src.extractor import extract_one
from src.validator import validate
from src.excel_writer import write_excel
from src.io_utils import load_json, save_json
from src.models import (
    ApiLink,
    RawApi,
    AnalyzedApi,
)


def filter_by_mode(
    discovered: list[ApiLink],
    mode: str,
) -> list[ApiLink]:

    if mode == "company_search":
        return [
            item
            for item in discovered
            if item.module_en == "Company Search"
        ]

    if mode == "forex":
        return [
            item
            for item in discovered
            if item.module_en == "Forex"
        ]

    if mode == "all":
        return discovered

    return discovered


def get_output_path(
    cfg: dict,
    mode: str,
) -> Path:

    base_output = Path(
        cfg["output_file"]
    )

    output_dir = base_output.parent

    if mode == "company_search":
        return (
            output_dir
            / "FMP_CompanySearch接口分析_Agent.xlsx"
        )

    if mode == "forex":
        return (
            output_dir
            / "FMP_Forex接口分析_Agent.xlsx"
        )

    return base_output


def load_failed_links(
    catalog: list[ApiLink],
) -> list[ApiLink]:

    failed_file = Path(
        "logs/extract_failed.json"
    )

    if not failed_file.exists():
        raise SystemExit(
            "logs/extract_failed.json 不存在，"
            "没有可重试的失败接口。"
        )

    failed = load_json(
        failed_file,
        [],
    )

    failed_urls = {
        item.get("url")
        for item in failed
        if item.get("url")
    }

    result = [
        link
        for link in catalog
        if link.playground_url
        in failed_urls
    ]

    return result


async def main():

    load_dotenv()
    parser = argparse.ArgumentParser(
        description=(
            "FMP Interface Analysis Agent"
        )
    )

    parser.add_argument(
        "--config",
        default="config.yaml",
    )

    parser.add_argument(
        "--mode",
        choices=[
            "company_search",
            "forex",
            "retry_failed",
            "all",
        ],
        default=None,
    )

    parser.add_argument("--demo", action="store_true", help="Run synthetic offline demo")
    args = parser.parse_args()
    if args.demo:
        from src.demo import run_demo
        run_demo()
        return

    config_path = Path(
        args.config
    )

    if not config_path.exists():
        raise FileNotFoundError(
            f"找不到配置文件："
            f"{config_path}"
        )

    cfg = yaml.safe_load(
        config_path.read_text(
            encoding="utf-8"
        )
    )

    mode = (
        args.mode
        or cfg.get(
            "trial_mode",
            "company_search",
        )
    )

    print(
        f"[mode] {mode}"
    )

    Path("data").mkdir(
        parents=True,
        exist_ok=True,
    )

    Path("data/raw").mkdir(
        parents=True,
        exist_ok=True,
    )

    Path("data/analyzed").mkdir(
        parents=True,
        exist_ok=True,
    )

    Path("logs").mkdir(
        parents=True,
        exist_ok=True,
    )

    Path("output").mkdir(
        parents=True,
        exist_ok=True,
    )

    catalog_file = Path(
        "data/catalog.json"
    )

    if (
        cfg.get("resume", True)
        and catalog_file.exists()
    ):
        full_catalog = [
            ApiLink(**item)
            for item in load_json(
                catalog_file,
                [],
            )
        ]

        print(
            f"[catalog-cache] "
            f"{len(full_catalog)} APIs"
        )

    else:
        full_catalog = await discover(
            cfg["seed_url"],
            cfg.get(
                "headless",
                True,
            ),
        )

        save_json(
            catalog_file,
            [
                item.model_dump()
                for item in full_catalog
            ],
        )

    if mode == "retry_failed":
        discovered = load_failed_links(
            full_catalog
        )

    else:
        discovered = filter_by_mode(
            full_catalog,
            mode,
        )

    print(
        f"[discovery] "
        f"{len(discovered)} APIs"
    )

    if not discovered:
        raise SystemExit(
            "当前模式没有待处理接口。"
        )

    raw_dir = Path(
        "data/raw"
    )

    concurrency = int(
        cfg.get(
            "concurrency",
            3,
        )
    )

    print(
        f"[concurrency] "
        f"{concurrency}"
    )

    semaphore = asyncio.Semaphore(
        concurrency
    )

    async def extract_single(
        link: ApiLink,
    ) -> RawApi:

        slug = (
            link.playground_url
            .rstrip("/")
            .split("/")[-1]
        )

        raw_file = (
            raw_dir
            / f"{slug}.json"
        )

        # retry_failed 强制重新抓失败接口
        use_cache = (
            mode != "retry_failed"
            and cfg.get("resume", True)
            and raw_file.exists()
        )

        if use_cache:
            cached = RawApi(
                **load_json(
                    raw_file
                )
            )

            print(
                f"[raw-cache] "
                f"{cached.module_en} / "
                f"{cached.api_name_en}"
            )

            return cached

        async with semaphore:

            result = await extract_one(
                link,
                cfg.get(
                    "headless",
                    True,
                ),
                int(
                    cfg.get(
                        "request_timeout_seconds",
                        40,
                    )
                ),
            )

            save_json(
                raw_file,
                result.model_dump(),
            )

            print(
                f"[extract-done] "
                f"{result.module_en} / "
                f"{result.api_name_en}"
            )

            return result

    extraction_results = (
        await asyncio.gather(
            *(
                extract_single(link)
                for link in discovered
            ),
            return_exceptions=True,
        )
    )

    raws = []
    failed_links = []

    for link, result in zip(
        discovered,
        extraction_results,
    ):

        if isinstance(
            result,
            Exception,
        ):
            failed_links.append(
                {
                    "module": link.module_en,
                    "api": link.api_name_en,
                    "url": link.playground_url,
                    "error": type(result).__name__,
                }
            )

            print(
                f"[failed] "
                f"{link.module_en} / "
                f"{link.api_name_en}"
            )

        else:
            raws.append(
                result
            )

    print(
        f"[extract-summary] "
        f"成功 {len(raws)} / "
        f"{len(discovered)}, "
        f"失败 {len(failed_links)}"
    )

    failed_log = Path(
        "logs/extract_failed.json"
    )

    if failed_links:

        save_json(
            failed_log,
            failed_links,
        )

        print(
            "[stop] "
            "仍存在抓取失败接口，"
            "本次不调用 OpenAI。"
        )

        raise SystemExit(
            "失败接口已写入 "
            "logs/extract_failed.json"
        )

    # retry_failed 全部补齐后：
    # 不马上 GPT 分析，先提示回到 all
    if mode == "retry_failed":

        if failed_log.exists():
            try:
                failed_log.unlink()
            except Exception:
                pass

        print(
            "[retry-done] "
            "失败接口已全部补抓成功。"
        )

        print(
            "[next] "
            "请运行："
            "py agent.py --mode all"
        )

        return

    if failed_log.exists():
        try:
            failed_log.unlink()
        except Exception:
            pass

    analyzed_file = Path(
        "data/analyzed/result.json"
    )

    if (
        cfg.get("resume", True)
        and analyzed_file.exists()
    ):
        cached_analyzed = [
            AnalyzedApi(**item)
            for item in load_json(
                analyzed_file,
                [],
            )
        ]

        analyzed_by_url = {
            item.playground_url: item
            for item in cached_analyzed
        }

        print(
            f"[analyzed-cache] "
            f"{len(analyzed_by_url)} APIs"
        )

    else:
        analyzed_by_url = {}

    missing = [
        raw
        for raw in raws
        if raw.playground_url
        not in analyzed_by_url
    ]

    print(
        f"[analyze-missing] "
        f"{len(missing)} APIs"
    )

    if missing:

        from src.analyzer import FinancialAnalyzer
        analyzer = FinancialAnalyzer(
            os.getenv("OPENAI_MODEL") or cfg.get("model", "gpt-6.3-astra")
        )

        batch_size = int(
            cfg.get(
                "llm_batch_size",
                8,
            )
        )

        for start in range(
            0,
            len(missing),
            batch_size,
        ):

            current_batch = (
                missing[
                    start:
                    start + batch_size
                ]
            )

            batch_result = (
                analyzer.analyze_batch(
                    current_batch
                )
            )

            for item in batch_result:
                analyzed_by_url[
                    item.playground_url
                ] = item

            save_json(
                analyzed_file,
                [
                    item.model_dump()
                    for item
                    in analyzed_by_url.values()
                ],
            )

            finished = min(
                start + batch_size,
                len(missing),
            )

            print(
                f"[analyze] "
                f"{finished}/"
                f"{len(missing)}"
            )

    else:
        print(
            "[analyze] "
            "全部使用缓存，"
            "不调用 OpenAI"
        )

    analyzed = []

    for link in discovered:

        item = analyzed_by_url.get(
            link.playground_url
        )

        if item:
            analyzed.append(
                item
            )

    report = validate(
        discovered,
        raws,
        analyzed,
    )

    save_json(
        "logs/validation_report.json",
        report,
    )

    print(
        "[validate]",
        report,
    )

    if not report["ok"]:
        raise SystemExit(
            "Validation failed."
        )

    output_path = get_output_path(
        cfg,
        mode,
    )

    write_excel(
        analyzed,
        str(output_path),
    )

    print(
        f"[done] "
        f"{output_path}"
    )


if __name__ == "__main__":
    asyncio.run(
        main()
    )