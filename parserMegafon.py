import requests
from bs4 import BeautifulSoup
import re
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

base_url = "https://job.megafon.ru"
# Можно парсить /vacancy/all/any (все направления) или только /vacancy/all/it-reshenia (ИТ-решения)
catalog_url = f"{base_url}/vacancy/all/any"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

all_vacancies = []
seen_links = set()

# Проходим первые 15 страниц (самые свежие 150 вакансий; для полной выгрузки можно увеличить до 105)
max_pages = 15

for page in range(1, max_pages + 1):
    params = {"page": page} if page > 1 else {}
    r = requests.get(catalog_url, params=params, headers=headers, verify=False, timeout=15)
    r.encoding = "utf-8"
    
    if r.status_code != 200:
        print(f"Ошибка на странице {page}: {r.status_code}")
        break
        
    soup = BeautifulSoup(r.text, "html.parser")
    cards = [a for a in soup.find_all("a", href=True) if "/vacancy/" in a["href"] and "/all/" not in a["href"]]
    
    if not cards:
        break
        
    new_on_page = 0
    for card in cards:
        link = base_url + card["href"]
        if link in seen_links:
            continue
        seen_links.add(link)
        new_on_page += 1
        
        parts = list(card.stripped_strings)
        if len(parts) < 3:
            continue
            
        # Структура parts: [Город, Компания (МегаФон/МегаТех), Название, Специализация, (опционально Удаленка)]
        city = parts[0]
        company = parts[1]
        title = parts[2]
        spec = parts[3] if len(parts) > 3 else ""
        work_format = "Удаленка" if "Удаленка" in parts else "Офис/гибрид"
        
        # Вытаскиваем числовой ID из конца ссылки (например, 4861)
        id_match = re.search(r'-(\d+)$', card["href"])
        vac_id = id_match.group(1) if id_match else ""
        
        all_vacancies.append({
            "id": vac_id,
            "city": city,
            "company": company,
            "title": title,
            "spec": spec,
            "format": work_format,
            "link": link
        })
        
    print(f"Страница {page}: загружено {len(all_vacancies)} вакансий...")
    
    if new_on_page == 0:
        break
        
    time.sleep(0.4)

keywords = [
    "linux", "python", "поддержк", "администратор", "sql",
    "engineer", "develop", "разработчик", "программист",
    "инженер", "сетев", "инфраструктур", "devops", "data", "аналитик"
]
exact_words = ["it", "ит", "ml", "dwh"]
stop_words = ["продаж", "офиса", "салон", "клиентского сервиса"]

filtered = []
for v in all_vacancies:
    text = f"{v['title']} {v['spec']}".lower()
    
    if any(sw in text for sw in stop_words):
        continue
        
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"\nПроверено свежих вакансий МегаФона: {len(all_vacancies)}")
print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    print(f"• [{v['company']}] {v['title']} ({v['city']} | {v['format']}) | {v['link']}")
