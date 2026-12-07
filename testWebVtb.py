import requests
import json
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://rabota-vtb.ru/career"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False)
r.encoding = "utf-8"

match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)

if match:
    data = json.loads(match.group(1))
    raw = json.dumps(data, ensure_ascii=False)
    idx = raw.find("Мобильный банкир")
    if idx != -1:
        print("Вакансии найдены прямо в __NEXT_DATA__!\n")
        print(raw[max(0, idx - 300):idx + 900])
    else:
        print("__NEXT_DATA__ есть, но вакансии подгружаются отдельно через API.")
else:
    print("Блок __NEXT_DATA__ не найден.")
