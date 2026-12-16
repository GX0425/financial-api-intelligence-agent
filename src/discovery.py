from __future__ import annotations
from playwright.async_api import async_playwright
from .models import ApiLink


async def discover(seed_url: str, headless: bool = True) -> list[ApiLink]:
    """Discover module -> playground API links from FMP navigation.

    The navigation is scanned in DOM order. A module button sets the current
    module; subsequent /playground/ anchors belong to that module until the
    next module button. Duplicate URLs are removed while preserving order.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        await page.goto(seed_url, wait_until="networkidle", timeout=90_000)
        items = await page.evaluate("""
        () => {
          const out = [];
          let currentModule = null;
          const nodes = Array.from(document.querySelectorAll('button,a'));
          for (const el of nodes) {
            const text = (el.innerText || '').trim();
            if (el.tagName === 'BUTTON' && text && !['Try it','Formatted','Raw','Export'].includes(text)) {
              currentModule = text;
              continue;
            }
            if (el.tagName === 'A') {
              const href = el.href || '';
              if (currentModule && href.includes('/playground/') && text) {
                out.push({module_en: currentModule, api_name_en: text, playground_url: href});
              }
            }
          }
          return out;
        }
        """)
        await browser.close()

    seen = set()
    result = []
    for x in items:
        url = x["playground_url"].split("#")[0]
        if url in seen:
            continue
        # Skip non-module buttons accidentally captured before API nav.
        if x["module_en"] in {"Search", "Sign In", "Sign Up"}:
            continue
        seen.add(url)
        result.append(ApiLink(**{**x, "playground_url": url}))
    return result
