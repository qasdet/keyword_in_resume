import asyncio  # Модуль для асинхронной работы с задачами и событиями.
import json  # Модуль для работы с JSON-данными: чтение и запись.
import math  # Модуль для математических операций, здесь используется ceil().
from collections import Counter, defaultdict  # Counter считает частоту элементов, defaultdict создаёт словари со значением по умолчанию.
from pathlib import Path  # Класс для удобной работы с файловыми путями.

from playwright.async_api import async_playwright  # Асинхронный API Playwright для управления браузером.

LINKS_FILE = Path("vacancy_links.txt")  # Файл со списком ссылок на вакансии.
JSON_OUTPUT = Path("vacancy_skills_results.json")  # Файл для записи результатов в формате JSON.

JS_EXTRACTOR = r"""
const resultSting = [...document.querySelectorAll("li[data-qa]")]
  .map((li) => li.querySelector("div > div").textContent.trim())
  .join(", ");

resultSting;
"""
# JS-скрипт для выполнения на странице: ищет элементы вакансий и собирает текст навыков в одну строку.


def read_links(path: Path) -> list[str]:
    # Читает файл со ссылками и возвращает список непустых строк без комментариев.
    if not path.exists():
        raise FileNotFoundError(f"Links file not found: {path}")
        # Если файл не найден, выбрасываем ясную ошибку.

    links: list[str] = []  # Начинаем со списка ссылок.
    for line in path.read_text(encoding="utf-8").splitlines():
        # Читаем файл целиком, разбиваем на строки и проходим по каждой строке.
        text = line.strip()
        # Убираем пробелы в начале и конце строки.
        if not text or text.startswith("#"):
            continue
            # Пропускаем пустые строки и комментарии.
        links.append(text)
        # Добавляем чистую строку в список ссылок.
    return links


def normalize_skill(skill: str) -> str:
    # Приводит текст навыка к единому виду: без пробелов по краям и в нижний регистр.
    return skill.strip().lower()


def split_skills(skill_string: str) -> list[str]:
    # Если строка пустая, возвращаем пустой список.
    if not skill_string:
        return []
    # Разбиваем строку навыков по запятой, нормализуем каждый навык и отбрасываем пустые элементы.
    return [normalize_skill(item) for item in skill_string.split(",") if item.strip()]


async def extract_skills_from_page(page) -> list[str]:
    # Выполняет JavaScript на странице и возвращает список навыков.
    skill_string = await page.evaluate(JS_EXTRACTOR)
    return split_skills(skill_string)


async def collect_skills(links: list[str]) -> tuple[Counter, dict[str, set[str]]]:
    # Собирает навыки по списку ссылок, возвращает счётчик и словарь вакансий -> навыков.
    counts: Counter[str] = Counter()
    vacancy_to_skills: dict[str, set[str]] = defaultdict(set)

    async with async_playwright() as playwright:
        # Запускаем Playwright и создаём браузер.
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context()

        for index, url in enumerate(links, start=1):
            # Перебираем ссылки с нумерацией.
            print(f"[{index}/{len(links)}] Открываю: {url}")
            page = await context.new_page()
            try:
                await page.goto(url, wait_until="load", timeout=30000)
                # Переходим по ссылке и ждём полной загрузки страницы.
                skills = await extract_skills_from_page(page)
                unique_skills = set(skills)
                # Убираем дубликаты навыков для одной вакансии.
                vacancy_to_skills[url] = unique_skills
                counts.update(unique_skills)
                # Обновляем общий счётчик навыков.
                print(f"    Найдено навыков: {len(unique_skills)}")
            except Exception as exc:
                print(f"    Ошибка при обработке {url}: {exc}")
                # Ловим любые ошибки при загрузке/обработке страницы.
            finally:
                await page.close()
                # Закрываем страницу в любом случае.

        await browser.close()
        # Закрываем браузер после обработки всех ссылок.

    return counts, vacancy_to_skills


def print_summary(counts: Counter[str], vacancy_to_skills: dict[str, set[str]]):
    # Печатает итоговый отчёт по собранным навыкам.
    total_vacancies = len(vacancy_to_skills)
    if total_vacancies == 0:
        print("Нет обработанных вакансий.")
        return

    min_vacancies = max(2, math.ceil(total_vacancies * 0.2))
    # Навык считается частым, если он встречается в минимум 2 вакансиях или в 20% вакансий.
    frequent_skills = [skill for skill, count in counts.items() if count >= min_vacancies]

    print("\n=== Результаты ===")
    print(f"Вакансий обработано: {total_vacancies}")
    print(f"Навыков всего: {len(counts)}")
    print(f"Навыки, встречающиеся как минимум в {min_vacancies} вакансиях: {len(frequent_skills)}")

    print("\nЧасто повторяющиеся навыки:")
    for skill, count in counts.most_common():
        marker = "*" if count >= min_vacancies else " "
        # Пометка звездочкой для навыков, которые считаются частыми.
        print(f"{marker} {skill} — {count} вакансии")

    if frequent_skills:
        print("\nСписок наиболее частых навыков:")
        for skill in sorted(frequent_skills, key=lambda s: (-counts[s], s)):
            # Сортируем частые навыки по убыванию частоты и по алфавиту.
            print(f"- {skill} ({counts[skill]} вакансии)")


def save_results_json(
    counts: Counter[str], vacancy_to_skills: dict[str, set[str]], path: Path
) -> None:
    # Сохраняет результаты анализа в JSON-файл.
    total_vacancies = len(vacancy_to_skills)
    min_vacancies = max(2, math.ceil(total_vacancies * 0.2))
    frequent_skills = [skill for skill, count in counts.items() if count >= min_vacancies]

    output = {
        "total_vacancies": total_vacancies,
        "total_skills": len(counts),
        "min_vacancies_for_frequent": min_vacancies,
        "frequent_skills": [
            {"skill": skill, "count": counts[skill]} for skill in sorted(frequent_skills, key=lambda s: (-counts[s], s))
        ],
        "skill_counts": {skill: count for skill, count in counts.most_common()},
        "vacancy_skills": {
            url: sorted(skills) for url, skills in vacancy_to_skills.items()
        },
    }

    path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    # Записываем JSON с отступами и сохраняем кодировку UTF-8.


async def main() -> int:
    # Главная асинхронная функция скрипта.
    try:
        links = read_links(LINKS_FILE)
    except FileNotFoundError as exc:
        print(exc)
        return 1

    if not links:
        print(f"Файл {LINKS_FILE} пуст или содержит только комментарии.")
        return 0

    counts, vacancy_to_skills = await collect_skills(links)
    print_summary(counts, vacancy_to_skills)
    save_results_json(counts, vacancy_to_skills, JSON_OUTPUT)
    print(f"\nРезультаты сохранены в: {JSON_OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))



