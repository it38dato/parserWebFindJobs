import requests
import re
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Собираем полный URL API Билайна
url = "https://job.beeline.ru/api/v1/vacancies/?"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

all_vacancies = []
limit = 100
offset = 0

while True:
    params = {"limit": limit, "offset": offset}
    r = requests.get(url, params=params, headers=headers, verify=False, timeout=15)
    
    if r.status_code != 200:
        print(f"Ошибка запроса: {r.status_code}")
        break
        
    data = r.json()
    results = data.get("results", [])
    total = data.get("count", 0)
    
    if not results:
        break
        
    all_vacancies.extend(results)
    print(f"Загружено {len(all_vacancies)} из {total}")
    
    offset += limit
    if offset >= total:
        break
        
    time.sleep(0.3)

keywords = [
    "linux", "python", "поддержк", "администратор", "sql",
    "engineer", "develop", "разработчик", "программист",
    "инженер", "сетев", "инфраструктур", "devops", "data"
]
exact_words = ["it", "ит"]
stop_words = ["офиса продаж", "прямых продаж", "расклейщик"]

filtered = []
for v in all_vacancies:
    name = v.get("name") or ""
    role = v.get("role") or ""
    text = f"{name} {role}".lower()
    
    if any(sw in text for sw in stop_words):
        continue
        
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"\nВсего вакансий Билайна: {len(all_vacancies)}")
print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    cities = ", ".join(v.get("city") or []) or "не указан"
    formats = ", ".join(v.get("work_format") or [])
    grade = v.get("grade") or ""
    
    s_from = v.get("gross_salary_from")
    s_to = v.get("gross_salary_to")
    if s_from or s_to:
        salary_str = f"{'от ' + str(s_from) if s_from else ''} {'до ' + str(s_to) if s_to else ''}".strip() + " ₽ (gross)"
    else:
        salary_str = "не указана"
        
    link = f"https://beeline.ru{v['id']}/"
    print(f"• {v['name']} ({cities} | {formats} | {grade}) | ЗП: {salary_str} | {link}")
