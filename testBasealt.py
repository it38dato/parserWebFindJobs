import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://www." + "basealt.ru/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False, timeout=15)
r.encoding = "utf-8"

print("Статус:", r.status_code, "| Размер:", len(r.text))

idx = r.text.find("Инженер по сопровождению ядра Linux")
if idx != -1:
    print("\nHTML вокруг карточки вакансии:\n")
    print(r.text[max(0, idx - 500):idx + 500])
else:
    print("Не найдено в HTML.")
