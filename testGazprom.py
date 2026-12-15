import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://www." + "gazpromvacancy.ru/vacancies/"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False, timeout=15)
r.encoding = "utf-8"

soup = BeautifulSoup(r.text, "html.parser")
skip = ("/page/", "/cat/", "/type/", "/region/", "/org/")
links = [
    a for a in soup.find_all("a", href=True)
    if a["href"].startswith("vacancies/")
    and a["href"] != "vacancies/"
    and not any(s in a["href"] for s in skip)
]

print(f"Реальных карточек на странице: {len(links)}\n")
for a in links[:2]:
    print("HREF:", a["href"])
    print("CARD HTML:\n", a.find_parent(["div", "li", "article"]).prettify()[:1000])
    print("-" * 50)
