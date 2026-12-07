import requests
import json
import re
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Можно указать /career/vacancies/it/ (все ИТ-вакансии по России, включая удалёнку)
url = "https://www.tbank.ru/career/vacancies/all/irkutsk/?cityId=8eeed222-72e7-47c3-ab3a-9a553c31cf72&direction=it-razrabotka"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

r = requests.get(url, headers=headers, verify=False)
r.encoding = "utf-8"

scripts = re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', r.text, re.DOTALL)

if not scripts:
    print("Ошибка: JSON-блок не найден")
    exit()

data = json.loads(scripts[0])
vacancies = data.get("stores", {}).get("vacanciesStore", {}).get("vacancies", [])
print(f"Загружено вакансий со страницы: {len(vacancies)}")

# Твои ключевые слова
keywords = ["linux", "python", "поддержк", "администратор", "sql", "engineer", "develop", "разработчик", "программист", "devops", "data"]
exact_words = ["it", "ит"]

filtered = []
for v in vacancies:
    # Проверяем название, категорию (например tcareer_it) и теги
    title = v.get("title", "")
    category = v.get("category", "")
    tags = " ".join(v.get("tags", []))
    
    text = f"{title} {category} {tags}".lower()
    
    has_keyword = any(word in text for word in keywords)
    has_exact = any(re.search(rf'\b{word}\b', text) for word in exact_words)
    # Также пропускаем всё, что относится к категории tcareer_it
    is_it_cat = (category == "tcareer_it")
    
    if has_keyword or has_exact or is_it_cat:
        filtered.append(v)

print(f"Подходящих вакансий: {len(filtered)}\n")

for v in filtered:
    title = v.get("title", "Без названия")
    salary = v.get("salary") or "не указана"
    tags_str = ", ".join(v.get("tags", []))
    
    # Формируем прямую ссылку на вакансию
    seo_slug = v.get("seoSlug", "")
    url_slug = v.get("urlSlug", "")
    link = v.get("redirectUrl") or f"https://www.tbank.ru/career/it/vacancy/irkutsk/{seo_slug}/{url_slug}/"
    
    print(f"• {title} [{tags_str}] | ЗП: {salary} | {link}")
