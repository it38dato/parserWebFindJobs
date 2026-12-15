from curl_cffi import requests
from bs4 import BeautifulSoup
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://" + "career.polyus.com" + "/vacancies/"
r = requests.get(url, impersonate="chrome", verify=False, timeout=15)
r.encoding = "utf-8"

soup = BeautifulSoup(r.text, "html.parser")
card = soup.find(class_="card-result")
if card:
    print(card.prettify()[:1500])

for a in soup.find_all("a", href=True):
    if a.get_text(strip=True) == "2":
        print("\nПагинация на 2 стр.:", a["href"])
        break
