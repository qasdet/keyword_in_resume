import asyncio
import json
import re
from pathlib import Path

from playwright.async_api import async_playwright

SEARCH_URL = (
    "https://hh.ru/search/vacancy?hhtmFrom=main&hhtmFromLabel=vacancy_search_line"
    "&text=QA+Python&search_field=name&search_field=company_name"
    "&search_field=description&enable_snippets=false&L_save_area=true"
)
OUTPUT_FILE = Path("hh_python_vacancy_links.json")
MAX_PAGES = 20


async def extract_python_links(page) -> list[str]:
    return await page.evaluate(r"""
[...document.querySelectorAll('a[data-qa="serp-item__title"]')]
  .map((a) => {
    const text = a.textContent;
    return { href: a.href, text };
  })
  .filter((item) => /python/i.test(item.text))
  .map((item) => item.href)
""")


async def find_next_page(page) -> str | None:
    return await page.evaluate(r"""
const next = document.querySelector('a[data-qa="pager-next"]');
next ? next.href : null
""")


async def collect_links() -> list[str]:
    links: list[str] = []
    seen: set[str] = set()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        url = SEARCH_URL
        for page_number in range(1, MAX_PAGES + 1):
            print(f"[{page_number}] Открываю: {url}")
            await page.goto(url, wait_until="networkidle", timeout=60000)

            page_links = await extract_python_links(page)
            for href in page_links:
                if href not in seen:
                    seen.add(href)
                    links.append(href)

            next_url = await find_next_page(page)
            if not next_url or next_url == url:
                break
            url = next_url

        await browser.close()

    return links


def save_links(links: list[str], path: Path) -> None:
    result = {
        "source": SEARCH_URL,
        "links": links,
        "count": len(links),
    }
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Сохранено {len(links)} ссылок в {path}")


async def main() -> int:
    links = await collect_links()
    if not links:
        print("Ссылки не найдены.")
        return 1

    save_links(links, OUTPUT_FILE)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
