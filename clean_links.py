import json
from pathlib import Path

INPUT_FILE = Path("hh_python_vacancy_links.json")
OUTPUT_FILE = Path("clean_vacancy_links.txt")

def clean_links(links: list[str]) -> list[str]:
    cleaned = []
    for link in links:
        # Убираем query параметры
        base_link = link.split('?')[0]
        cleaned.append(base_link)
    return cleaned

def main():
    if not INPUT_FILE.exists():
        print(f"Файл {INPUT_FILE} не найден.")
        return

    with open(INPUT_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)

    links = data.get('links', [])
    if not links:
        print("Ссылки не найдены в JSON.")
        return

    cleaned_links = clean_links(links)

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        for link in cleaned_links:
            f.write(link + '\n')

    print(f"Очищенные ссылки сохранены в {OUTPUT_FILE} ({len(cleaned_links)} шт.)")

if __name__ == "__main__":
    main()