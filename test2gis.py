import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "https://job." + "2gis.ru/vacancies"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

r = requests.get(url, headers=headers, verify=False, timeout=15)
r.encoding = "utf-8"

print("Статус:", r.status_code, "| Размер:", len(r.text))

idx = r.text.find("Kubernetes Platform Engineer")
if idx != -1:
    print("\nHTML вокруг карточки вакансии:\n")
    print(r.text[max(0, idx - 450):idx + 550])
else:
    print("Фраза не найдена в HTML (данные подгружаются отдельным API-запросом при клике на 'Показать ещё').")
