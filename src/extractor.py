from __future__ import annotations

import asyncio
import json
import os
import re

from urllib.parse import (
    urlsplit,
    parse_qsl,
    urlencode,
    urlunsplit,
)

import httpx

from playwright.async_api import (
    async_playwright,
    TimeoutError as PlaywrightTimeoutError,
)

from .models import ApiLink, RawApi, Parameter


PAGE_TIMEOUT_MS = 60_000
CONTENT_WAIT_MS = 2_500
ENDPOINT_RETRY_WAIT_MS = 3_000
RAW_WAIT_MS = 1_000
MAX_RETRIES = 2


ENDPOINT_RE = re.compile(
    r"https://financialmodelingprep\.com"
    r"(?P<path>/stable/[^\s?\"']+)"
    r"(?:\?(?P<query>[^\s\"']+))?"
)


def _unique_keep_order(items: list[str]) -> list[str]:
    result = []
    seen = set()

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)

    return result


def _fields_from_json(obj) -> list[str]:
    fields = []

    if isinstance(obj, dict):
        fields.extend(obj.keys())

    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                fields.extend(item.keys())

    return _unique_keep_order(fields)


def _with_api_key(url: str, api_key: str) -> str:
    parts = urlsplit(url)

    query_dict = dict(
        parse_qsl(
            parts.query,
            keep_blank_values=True,
        )
    )

    query_dict["apikey"] = api_key

    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            urlencode(query_dict),
            parts.fragment,
        )
    )


def _extract_example_values(body: str) -> dict[str, str]:
    match = ENDPOINT_RE.search(body)

    if not match:
        return {}

    query = match.group("query")

    if not query:
        return {}

    result = {}

    try:
        for key, value in parse_qsl(
            query,
            keep_blank_values=True,
        ):
            if key.lower() in {"apikey", "api_key", "token", "authorization"}:
                continue

            result[key] = value

    except Exception:
        pass

    return result


def _parse_parameter_text(body: str) -> list[Parameter]:
    if "Parameters" not in body:
        return []

    example_values = _extract_example_values(body)

    section = body.split(
        "Parameters",
        1,
    )[1]

    for stop_word in [
        "Try it",
        "Response",
    ]:
        if stop_word in section:
            section = section.split(
                stop_word,
                1,
            )[0]

    lines = [
        re.sub(r"\s+", " ", line).strip()
        for line in section.splitlines()
        if line.strip()
    ]

    type_words = {
        "string",
        "number",
        "boolean",
        "integer",
        "date",
        "float",
    }

    ignored = {
        "query parameter",
        "query parameters",
        "parameter",
        "parameters",
        "type",
        "value",
        "required",
        "optional",
    }

    params = []

    for index, line in enumerate(lines):
        current = line.lower()

        if current not in type_words:
            continue

        if index == 0:
            continue

        name_raw = lines[index - 1].strip()

        if name_raw.lower() in ignored:
            continue

        required = "*" in name_raw

        name = (
            name_raw
            .replace("*", "")
            .strip()
        )

        if not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_]*",
            name,
        ):
            continue

        params.append(
            Parameter(
                name=name,
                type=current,
                required=required,
                example=example_values.get(
                    name,
                    "",
                ),
            )
        )

    result = []
    seen = set()

    for param in params:
        if param.name.lower() in {"apikey", "api_key", "token", "authorization"} or param.name in seen:
            continue

        seen.add(param.name)
        result.append(param)

    return result


async def _extract_json_blocks(page):
    try:
        blocks = await page.locator(
            "pre, code, textarea"
        ).all_inner_texts()

    except Exception:
        return None, []

    candidates = []

    for text in blocks:
        text = text.strip()

        if not text:
            continue

        if text.startswith("[") or text.startswith("{"):
            candidates.append(text)

    candidates.sort(
        key=len,
        reverse=True,
    )

    for text in candidates:
        try:
            obj = json.loads(text)
            fields = _fields_from_json(obj)

            if fields:
                return obj, fields

        except Exception:
            continue

    return None, []


async def _extract_fields_from_text(page) -> list[str]:
    try:
        body = await page.locator(
            "body"
        ).inner_text()

    except Exception:
        return []

    body_lower = body.lower()

    positions = []

    for keyword in [
        "raw response",
        "response sample",
        "response",
    ]:
        pos = body_lower.find(keyword)

        if pos >= 0:
            positions.append(pos)

    if positions:
        response_text = body[min(positions):]
    else:
        response_text = body

    fields = re.findall(
        r'"([A-Za-z_][A-Za-z0-9_]*)"\s*:',
        response_text,
    )

    return _unique_keep_order(fields)


async def _extract_response_from_page(page):
    sample = None
    fields = []

    try:
        raw_buttons = page.get_by_text(
            "Raw",
            exact=True,
        )

        count = await raw_buttons.count()

        if count > 0:
            button = raw_buttons.nth(
                count - 1
            )

            await button.click()

            await page.wait_for_timeout(
                RAW_WAIT_MS
            )

    except Exception:
        pass

    sample, fields = await _extract_json_blocks(
        page
    )

    if fields:
        return sample, fields

    fields = await _extract_fields_from_text(
        page
    )

    return sample, fields


async def _extract_title(
    page,
    fallback: str,
) -> str:
    try:
        h1s = page.locator("h1")
        count = await h1s.count()

        if count:
            title = (
                await h1s.nth(
                    count - 1
                ).inner_text()
            ).strip()

            if title:
                return (
                    title
                    .replace(" API", "")
                    .strip()
                )

    except Exception:
        pass

    return fallback


async def _extract_description(
    page,
    title: str,
) -> str:
    try:
        paragraphs = page.locator("p")
        count = await paragraphs.count()

        candidates = []

        for i in range(count):
            text = (
                await paragraphs
                .nth(i)
                .inner_text()
            ).strip()

            if len(text) <= 40:
                continue

            if "cookie" in text.lower():
                continue

            candidates.append(text)

            if (
                "api" in text.lower()
                or "endpoint" in text.lower()
            ):
                return text

        if candidates:
            return candidates[0]

    except Exception:
        pass

    return ""


def _fallback_endpoint_from_slug(
    playground_url: str,
) -> str:
    """
    Playground slug 与 stable endpoint 大多数情况下同名。

    例如：
        /playground/house-trading
        ->
        /stable/house-trading

    注意：
    这是 fallback，不优先于页面真实 Endpoint。
    """

    slug = (
        playground_url
        .rstrip("/")
        .split("/")[-1]
    )

    if not slug:
        return ""

    return f"/stable/{slug}"


async def _wait_for_endpoint(
    page,
    playground_url: str,
):
    """
    优先寻找页面真实 Endpoint。

    如果动态页面始终不展示，
    返回 slug 推导的 fallback Endpoint。
    """

    last_body = ""

    for attempt in range(1, 4):
        try:
            body = await page.locator(
                "body"
            ).inner_text()

        except Exception:
            body = ""

        last_body = body

        match = ENDPOINT_RE.search(body)

        if match:
            return (
                body,
                match.group("path"),
                match.group(0),
                False,
            )

        print(
            f"[endpoint-wait] "
            f"{playground_url} "
            f"({attempt}/3)"
        )

        await page.wait_for_timeout(
            ENDPOINT_RETRY_WAIT_MS
        )

    try:
        html = await page.content()

        match = ENDPOINT_RE.search(html)

        if match:
            return (
                last_body,
                match.group("path"),
                match.group(0),
                False,
            )

    except Exception:
        pass

    fallback_path = None  # Do not infer undocumented endpoint paths.

    if fallback_path:
        print(
            f"[endpoint-fallback] "
            f"{playground_url} "
            f"-> {fallback_path}"
        )

        full_endpoint = (
            "https://financialmodelingprep.com"
            + fallback_path
        )

        return (
            last_body,
            fallback_path,
            full_endpoint,
            True,
        )

    raise ValueError(
        f"Endpoint not found: {playground_url}"
    )


async def _try_fmp_api(
    full_endpoint: str,
    timeout_seconds: int,
):
    api_key = os.getenv(
        "FMP_API_KEY",
        "",
    ).strip()

    if not api_key:
        return None, []

    try:
        url = _with_api_key(
            full_endpoint,
            api_key,
        )

        async with httpx.AsyncClient(
            timeout=timeout_seconds
        ) as client:
            response = await client.get(url)

            if not response.is_success:
                return None, []

            sample = response.json()

            fields = _fields_from_json(
                sample
            )

            return sample, fields

    except Exception as exc:
        print(
            "[FMP API warning]",
            type(exc).__name__,
        )

        return None, []


async def _extract_once(
    browser,
    link: ApiLink,
    timeout_seconds: int,
) -> RawApi:
    page = await browser.new_page()

    try:
        await page.goto(
            link.playground_url,
            wait_until="domcontentloaded",
            timeout=PAGE_TIMEOUT_MS,
        )

        await page.wait_for_selector(
            "body",
            timeout=30_000,
        )

        await page.wait_for_timeout(
            CONTENT_WAIT_MS
        )

        (
            body,
            endpoint_path,
            full_endpoint,
            used_fallback,
        ) = await _wait_for_endpoint(
            page,
            link.playground_url,
        )

        title = await _extract_title(
            page,
            link.api_name_en,
        )

        description = await _extract_description(
            page,
            title,
        )

        parameters = _parse_parameter_text(
            body
        )

        sample = None
        fields = []

        (
            api_sample,
            api_fields,
        ) = await _try_fmp_api(
            full_endpoint,
            timeout_seconds,
        )

        if api_fields:
            sample = api_sample
            fields = api_fields

        if not fields:
            (
                page_sample,
                page_fields,
            ) = await _extract_response_from_page(
                page
            )

            if page_sample is not None:
                sample = page_sample

            if page_fields:
                fields = page_fields

        print(
            f"[extract] "
            f"{link.module_en} / "
            f"{title}"
        )

        print(
            f"[endpoint] "
            f"{endpoint_path}"
        )

        if used_fallback:
            print(
                "[endpoint-source] fallback"
            )
        else:
            print(
                "[endpoint-source] page"
            )

        print(
            "[parameters]",
            [
                {
                    "name": p.name,
                    "type": p.type,
                    "required": p.required,
                    "example": p.example,
                }
                for p in parameters
            ],
        )

        print(
            f"[response_fields] "
            f"{fields}"
        )

        return RawApi(
            module_en=link.module_en,
            api_name_en=title,
            playground_url=link.playground_url,
            description_en=description,
            endpoint=endpoint_path,
            method="GET",
            parameters=parameters,
            response_fields=fields,
            raw_response_sample=None,
        )

    finally:
        await page.close()


async def extract_one(
    link: ApiLink,
    headless: bool = True,
    timeout_seconds: int = 40,
) -> RawApi:
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless
        )

        last_error = None

        try:
            total_attempts = (
                MAX_RETRIES + 1
            )

            for attempt in range(
                1,
                total_attempts + 1,
            ):
                try:
                    if attempt > 1:
                        print(
                            f"[retry] "
                            f"{link.playground_url} "
                            f"第 {attempt} 次尝试"
                        )

                        await asyncio.sleep(2)

                    return await _extract_once(
                        browser,
                        link,
                        timeout_seconds,
                    )

                except (
                    PlaywrightTimeoutError,
                    ValueError,
                ) as exc:
                    last_error = exc

                    print(
                        f"[extract-error] "
                        f"{link.playground_url}: "
                        f"{type(exc).__name__}"
                    )

                except Exception as exc:
                    last_error = exc

                    print(
                        f"[extract-error] "
                        f"{link.playground_url}: "
                        f"{type(exc).__name__}"
                    )

            raise RuntimeError(
                f"抓取失败，已尝试 "
                f"{total_attempts} 次："
                f"{link.playground_url}"
            ) from last_error

        finally:
            await browser.close()