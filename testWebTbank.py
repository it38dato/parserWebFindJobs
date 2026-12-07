import requests
import json
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://www.tbank.ru/career/vacancies/all/irkutsk/"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

r = requests.get(url, headers=headers, verify=False)
r.encoding = "utf-8"

scripts = re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', r.text, re.DOTALL)

if scripts:
    # Парсим напрямую без html.unescape
    data = json.loads(scripts[0])
    
    stores = data.get("stores", {})
    print("Ключи в stores:", list(stores.keys()))
    
    for k, v in stores.items():
        s_val = json.dumps(v, ensure_ascii=False)
        if "Data-инженер" in s_val or "vacanc" in k.lower() or "job" in k.lower():
            print(f"\n--- Найдено в ключе '{k}' (размер {len(s_val)}) ---")
            print(s_val[:1200])