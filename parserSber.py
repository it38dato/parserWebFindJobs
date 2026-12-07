import requests
import time
from datetime import datetime, timedelta, timezone
import re

url = "https://rabota.sber.ru/public/app-candidate-public-api-gateway/api/v1/publications"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

# Граница времени: ровно 24 часа назад в UTC (так как даты в API заканчиваются на Z)
cutoff_time = (datetime.now(timezone.utc) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


recent_vacancies = []
skip = 0
take = 50
stop_loading = False

while not stop_loading:
    params = {"skip": skip, "take": take}
    response = requests.get(url, params=params, headers=headers)
    
    if response.status_code != 200:
        print(f"Ошибка запроса: {response.status_code}")
        break
        
    data = response.json().get("data", {})
    vacancies = data.get("vacancies", [])
    
    if not vacancies:
        break
        
    for v in vacancies:
        pub_str = v.get("publicationDate")
        if not pub_str:
            continue
            
        # Переводим строку "2026-12-06T21:37:38.000Z" в объект даты
        pub_date = datetime.fromisoformat(pub_str.replace("Z", "+00:00"))
        
        if pub_date >= cutoff_time:
            recent_vacancies.append(v)
        else:
            # Вакансии идут от новых к старым — дальше пойдут только более старые
            stop_loading = True
            break
            
    skip += take
    time.sleep(0.5)

print(f"Всего свежих вакансий за последние 24 часа: {len(recent_vacancies)}\n")

# Фильтруем свежие вакансии по вашим ключевым словам
#keywords = ["linux", "python", "поддержк", "администратор", "sql", "engineer", "develop", "разработчик", "программист", "it", "ит"]
keywords = ["linux", "python", "поддержк", "администратор", "sql", "engineer", "develop", "разработчик", "программист"]
exact_words = ["it", "ит"] # Эти слова ищем только целиком
filtered = []

for v in recent_vacancies:
    #text = f"{v.get('title', '')} {v.get('specialization', '')} {v.get('requirements', '')}".lower()
    text = f"{v.get('title', '')} {v.get('specialization', '')}".lower()
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)     
    #if any(word in text for word in keywords):
    if has_keyword or has_exact:
        filtered.append(v)

print(f"Подходящих по ключевым словам: {len(filtered)}")
for v in filtered:
    date_fmt = v.get("publicationDate", "")[:16].replace("T", " ")
    #print(f"[{date_fmt} UTC] {v['title']} ({v['city']}) | ЗП от: {v['salary_min']} | https://sber.ru{v['internalId']}")
    print(f"[{date_fmt} UTC] {v['title']} ({v['city']}) | ЗП от: {v['salary_min']} | https://rabota.sber.ru/search/{v['internalId']}")
    