import requests
import json
import re
import time
import urllib3
from datetime import datetime, timedelta, timezone

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

base_url = "https://rabota-vtb.ru/career"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

cutoff_time = datetime.now(timezone.utc) - timedelta(days=1)

recent_vacancies = []
page = 1
stop_loading = False

while not stop_loading:
    r = requests.get(base_url, params={"page": page}, headers=headers, verify=False)
    r.encoding = "utf-8"
    
    if r.status_code != 200:
        print(f"Ошибка загрузки страницы {page}: {r.status_code}")
        break
        
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)
    if not match:
        print("Не найден блок __NEXT_DATA__")
        break
        
    data = json.loads(match.group(1))
    # Достаем список из fallback -> /vtb-federal-campaign/vacancies -> items
    fallback = data.get("props", {}).get("pageProps", {}).get("fallback", {})
    items = []
    for key, val in fallback.items():
        if isinstance(val, dict) and "items" in val:
            items = val["items"]
            break
            
    if not items:
        break
        
    for v in items:
        pub_str = v.get("published_at")
        if not pub_str:
            continue
            
        pub_str_fixed = pub_str[:-2] + ":" + pub_str[-2:]
        pub_date = datetime.fromisoformat(pub_str_fixed)
        
        if pub_date >= cutoff_time:
            recent_vacancies.append(v)
        else:
            stop_loading = True
            break
            
    page += 1
    time.sleep(0.5)

print(f"Всего свежих вакансий ВТБ за последние 24 часа: {len(recent_vacancies)}\n")

keywords = ["linux", "python", "поддержк", "администратор", "sql", "engineer", "develop", "разработчик", "программист", "devops", "data"]
exact_words = ["it", "ит"]

filtered = []
for v in recent_vacancies:
    name = v.get("name", "")
    roles = " ".join(r.get("name", "") for r in v.get("professional_roles", []))
    text = f"{name} {roles}".lower()
    
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    
    if has_keyword or has_exact:
        filtered.append(v)

print(f"Подходящих по ключевым словам: {len(filtered)}\n")

for v in filtered:
    date_fmt = v.get("published_at", "")[:16].replace("T", " ")
    city = v.get("area", {}).get("name", "не указан")
    
    sal = v.get("salary_range") or v.get("salary")
    if sal and (sal.get("from") or sal.get("to")):
        s_from = f"от {sal['from']}" if sal.get("from") else ""
        s_to = f"до {sal['to']}" if sal.get("to") else ""
        salary_str = f"{s_from} {s_to}".strip()
    else:
        salary_str = "не указана"
        
    link = f"https://rabota-vtb.ru/career/{v['id']}"
    print(f"[{date_fmt}] {v['name']} ({city}) | ЗП: {salary_str} | {link}")
