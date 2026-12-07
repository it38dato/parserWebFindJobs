import requests
import time
import re
from datetime import datetime, timedelta, timezone

url = "https://job.alfabank.ru/api/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

# Граница времени: начало вчерашнего дня по UTC
cutoff_time = (datetime.now(timezone.utc) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
#cutoff_time = (datetime.now(timezone.utc) - timedelta(days=5)).replace(hour=0, minute=0, second=0, microsecond=0)

all_vacancies = []
skip = 0
take = 50

while True:
    # Убираем isHot=true, чтобы получить ВСЕ вакансии, а не только горячие
    params = {"skip": skip, "take": take}
    response = requests.get(url, params=params, headers=headers)
    
    if response.status_code != 200:
        print(f"Ошибка запроса: {response.status_code}")
        break
        
    data = response.json()
    items = data.get("items", [])
    total = data.get("total", 0)
    
    if not items:
        break
        
    all_vacancies.extend(items)
    print(f"Загружено {len(all_vacancies)} из {total}")
    
    skip += take
    if skip >= total:
        break
        
    time.sleep(0.5)

# 1. Фильтруем по свежести (по дате создания createdAt или обновления updatedAt)
recent_vacancies = []
for v in all_vacancies:
    date_str = v.get("updatedAt") or v.get("createdAt")
    if not date_str:
        continue
    #pub_date = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    # Берем первые 19 символов ("2026-12-04T07:39:13") и добавляем часовой пояс UTC
    pub_date = datetime.fromisoformat(date_str[:19] + "+00:00")
    if pub_date >= cutoff_time:
        recent_vacancies.append(v)

# Сортируем от самых свежих к старым
recent_vacancies.sort(key=lambda v: v.get("updatedAt") or v.get("createdAt", ""), reverse=True)
print(f"\nВсего свежих вакансий Альфа-Банка за последний день: {len(recent_vacancies)}")

# 2. Фильтруем по ключевым словам (только в названии и подразделении, без ложных срабатываний)
keywords = ["linux", "python", "поддержк", "администратор", "sql", "engineer", "develop", "разработчик", "программист"]
exact_words = ["it", "ит"] # Ищем только как отдельные слова

filtered = []
for v in recent_vacancies:
    text = f"{v.get('name', '')} {v.get('groupName', '')}".lower()
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    date_fmt = (v.get("updatedAt") or v.get("createdAt", ""))[:16].replace("T", " ")
    # Извлекаем город и формат из slug (например: /irkutsk/remote-job/...)
    slug = v.get("slug", "")
    city_part = slug.split("/")[1] if len(slug.split("/")) > 1 else "не указан"
    salary = f"от {v['minSalary']}" if v.get("minSalary") else "не указана"
    link = f"https://job.alfabank.ru/vacancies{slug}"
    
    print(f"[{date_fmt} UTC] {v['name']} ({city_part}) | ЗП: {salary} | {link}")
