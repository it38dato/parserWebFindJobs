import requests
import re
import time
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Собираем точный URL эндпоинта API Ростелекома
url = "https://job." + "rt.ru/backend/api/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json"
}

all_vacancies = []
seen_ids = set()
page = 0
size = 10

while True:
    params = {
        "searchString": "",
        "page": page,
        "size": size
    }
    r = requests.get(url, params=params, headers=headers, verify=False, timeout=15)
    
    if r.status_code != 200:
        print(f"Ошибка запроса: {r.status_code}")
        break
        
    data = r.json()
    vacancies = data.get("vacancies", [])
    total_pages = data.get("totalPages", 0)
    total_count = data.get("totalCount", 0)
    
    if not vacancies:
        break
        
    new_count = 0
    for v in vacancies:
        if v["id"] not in seen_ids:
            seen_ids.add(v["id"])
            all_vacancies.append(v)
            new_count += 1
            
    print(f"Страница {page}: загружено уникальных {len(all_vacancies)} из {total_count}")
    
    if new_count == 0:
        break
        
    page += 1
    if page >= total_pages:
        break
        
    time.sleep(0.3)

keywords = [
    "linux", "python", "поддержк", "администратор", "sql",
    "engineer", "develop", "разработчик", "программист",
    "инженер", "сетев", "инфраструктур", "devops", "data", "безопасност"
]
exact_words = ["it", "ит", "иб", "waf"]
stop_words = [
    "охране труда", "автомобильное хозяйство", "бухгалтер",
    "договорной работе", "бригадир", "монтажник",
    "энергетик", "го и чс", "охране объектов", "строительных"
]


FORMAT_MAP = {
    "remote": "Удаленка",
    "onsite": "В офисе",
    "hybrid": "Гибрид"
}

filtered = []
for v in all_vacancies:
    name = v.get("name") or ""
    dirs = " ".join(d.get("name", "") for d in (v.get("directions") or []))
    raw_expect = re.sub(r'<[^>]+>', ' ', v.get("whatWeExpect") or "")
    
    title_and_dir = f"{name} {dirs}".lower()
    if any(sw in title_and_dir for sw in stop_words):
        continue
        
    full_text = f"{title_and_dir} {raw_expect}".lower()
    
    has_keyword = any(word in full_text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', full_text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"\nВсего уникальных вакансий Ростелекома: {len(all_vacancies)}")
print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    city = (v.get("city") or {}).get("name", "не указан")
    dirs = ", ".join(d.get("name", "") for d in (v.get("directions") or []))
    work_fmt = FORMAT_MAP.get(v.get("workFormat"), v.get("workFormat") or "")
    
    s_from = v.get("salaryFrom")
    s_to = v.get("salaryTo")
    if s_from or s_to:
        if s_from and s_to and s_from == s_to:
            salary_str = f"{s_from} ₽"
        else:
            salary_str = f"{'от ' + str(s_from) if s_from else ''} {'до ' + str(s_to) if s_to else ''}".strip() + " ₽"
    else:
        salary_str = "не указана"
        
    # Ссылка на вакансию на портале Ростелекома
    link = f"https://rt.ru{v['id']}"
    print(f"• {v['name']} [{dirs}] ({city} | {work_fmt}) | ЗП: {salary_str} | {link}")
