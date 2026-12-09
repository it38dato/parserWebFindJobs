import requests
from bs4 import BeautifulSoup
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://job.megafon.ru/vacancy/all/any"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False, timeout=15)
r.encoding = "utf-8"

print("Статус:", r.status_code, "| Размер HTML:", len(r.text))

soup = BeautifulSoup(r.text, "html.parser")
links = [a for a in soup.find_all("a", href=True) if "/vacancy/" in a["href"] and "all" not in a["href"]]

print(f"Найдено ссылок на вакансии в HTML: {len(links)}\n")
for a in links[:4]:
    print("URL:", a["href"])
    print("Текст:", " | ".join(a.stripped_strings))
    print("-" * 50)

# Если ссылок в HTML 0, ищем в script-тегах
if not links:
    idx = r.text.find("Инженер технической поддержки")
    if idx != -1:
        print("\nНайдено внутри текста/скрипта:\n")
        print(r.text[max(0, idx - 300):idx + 700])
