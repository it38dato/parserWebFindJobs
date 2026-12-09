import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://job.mts.ru/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False)
r.encoding = "utf-8"

soup = BeautifulSoup(r.text, "html.parser")

# Ищем ссылки, ведущие на конкретные вакансии (/vacancy/ или /vacancies/)
links = [a for a in soup.find_all("a", href=True) if "/vacanc" in a["href"] and a["href"] != "/vacancies"]

print(f"Найдено ссылок на вакансии: {len(links)}\n")
for a in links[:3]:
    print("URL:", a["href"])
    print("Текст карточки:", " | ".join(a.stripped_strings))
    print("-" * 50)
