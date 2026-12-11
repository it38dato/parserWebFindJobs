import requests
import json
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://" + "yandex.ru/jobs/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False, timeout=15)
r.encoding = "utf-8"

match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)

if match:
    raw = match.group(1)
    idx = raw.find("MultiTrack")
    if idx != -1:
        print("Вакансии найдены прямо в __NEXT_DATA__!\n")
        print(raw[max(0, idx - 300):idx + 900])
    else:
        print("__NEXT_DATA__ есть, но список подгружается отдельно.")
else:
    print("Блок __NEXT_DATA__ не найден. Статус:", r.status_code)
