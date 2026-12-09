import requests
from bs4 import BeautifulSoup
import re
import time
import urllib3
from datetime import datetime, timedelta

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

base_url = "https://job.mts.ru/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

MONTHS = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4,
    "мая": 5, "июня": 6, "июля": 7, "августа": 8,
    "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12
}

def parse_ru_date(date_str):
    match = re.search(r'(\d{1,2})\s+([а-я]+)\s+(\d{4})', date_str.lower())
    if not match:
        return None
    day, month_name, year = int(match.group(1)), match.group(2), int(match.group(3))
    month = MONTHS.get(month_name)
    return datetime(year, month, day).date() if month else None

today = datetime.now().date()
cutoff_date = today - timedelta(days=1)

categories = ["rabota-v-it", "tekhnicheskiy-blok"]
recent_vacancies = []
seen_links = set() # Защита от дублей и зацикливания

for cat in categories:
    print(f"Проверяю категорию: {cat}...")
    page = 1
    while page <= 20: # Ограничитель на 20 страниц для безопасности
        url = f"{base_url}/vacancies"
        params = {"cat": cat, "page": page}
        r = requests.get(url, params=params, headers=headers, verify=False, timeout=15)
        r.encoding = "utf-8"
        
        if r.status_code != 200:
            print(f"Ошибка статуса: {r.status_code}")
            break
            
        soup = BeautifulSoup(r.text, "html.parser")
        cards = [a for a in soup.find_all("a", href=True) if a["href"].startswith("/vacancy/")]
        
        if not cards:
            break
            
        new_on_page = 0
        stop_cat = False
        
        for card in cards:
            link = base_url + card["href"]
            if link in seen_links:
                continue
            seen_links.add(link)
            new_on_page += 1
            
            parts = list(card.stripped_strings)
            if len(parts) < 5:
                continue
                
            pub_date = parse_ru_date(parts[0])
            if not pub_date:
                continue
                
            if pub_date >= cutoff_date:
                salary = next((p for p in parts if "₽" in p), "не указана")
                recent_vacancies.append({
                    "date": parts[0],
                    "category": parts[1],
                    "city": parts[3],
                    "title": parts[4],
                    "salary": salary,
                    "link": link
                })
            else:
                stop_cat = True
                break
                
        # Если на новой странице не появилось ни одной новой ссылки (сервер вернул ту же первую страницу)
        if new_on_page == 0 or stop_cat:
            break
            
        page += 1
        time.sleep(0.4)

print(f"\nВсего свежих вакансий МТС (IT + Техблок) за последний день: {len(recent_vacancies)}\n")

keywords = [
    "linux", "python", "поддержк", "администратор", "sql",
    "engineer", "develop", "разработчик", "программист",
    "инженер", "сетев", "инфраструктур", "devops", "data"
]
exact_words = ["it", "ит"]

filtered = []
for v in recent_vacancies:
    text = f"{v['title']} {v['category']}".lower()
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    print(f"[{v['date']}] {v['title']} ({v['city']}) | ЗП: {v['salary']} | {v['link']}")