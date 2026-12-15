import json
import re
import time
import urllib3
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from django.core.management.base import BaseCommand
from findJobs.models import Vacancy, ParserSettings
from django.conf import settings
from curl_cffi import requests as cffi_requests

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
urllib3.util.connection.HAS_IPV6 = False  # Принудительно используем только IPv4

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    #"Accept": "application/json"
    "Accept-Language": "ru-RU,ru;q=0.9"
}

KEYWORDS = [
    "linux", "python", "поддержк", "администратор", "sql",
    "engineer", "develop", "разработчик", "программист",
    "инженер", "сетев", "инфраструктур", "devops", "data"
]
EXACT_WORDS = ["it", "ит", "иб", "waf", "ml"]
STOP_WORDS = [
    "охране труда", "автомобильное хозяйство", "бухгалтер",
    "договорной работе", "бригадир", "монтажник", "энергетик",
    "го и чс", "охране объектов", "строительных", "офиса продаж",
    "прямых продаж", "расклейщик", "руководитель", "зала"
]

MONTHS_RU = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4,
    "мая": 5, "июня": 6, "июля": 7, "августа": 8,
    "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12
}

'''
def is_relevant(text):
    t = text.lower()
    if any(sw in t for sw in STOP_WORDS):
        return False
    has_kw = any(w in t for w in KEYWORDS)
    has_ex = any(re.search(rf'\b{w}\b', t) for w in EXACT_WORDS)
    return has_kw or has_ex
'''
def is_relevant(text, keywords_list, stop_words_list):
    t = text.lower()
    if any(sw in t for sw in stop_words_list if sw):
        return False
    if not keywords_list:
        return True
    for kw in keywords_list:
        if not kw:
            continue
        if len(kw) <= 3:
            if re.search(rf'\b{re.escape(kw)}\b', t):
                return True
        elif kw in t:
            return True
    return False


def parse_ru_date(date_str):
    match = re.search(r'(\d{1,2})\s+([а-я]+)\s+(\d{4})', date_str.lower())
    if not match:
        return None
    day, month_name, year = int(match.group(1)), match.group(2), int(match.group(3))
    month = MONTHS_RU.get(month_name)
    if not month:
        return None
    return datetime(year, month, day, tzinfo=timezone.utc)

class Command(BaseCommand):
    help = "Запускает парсинг вакансий и сохраняет новые в БД"

    def handle(self, *args, **options):
        from django.db.models import Q
        from django.utils import timezone as dj_tz
        
        cfg = ParserSettings.get_solo()
        self.kw = [x.strip().lower() for x in cfg.keywords.split(",") if x.strip()]
        self.sw = [x.strip().lower() for x in cfg.stop_words.split(",") if x.strip()]
        self.days = cfg.days_to_parse
        self.only_remote_notify = cfg.only_remote_notify

        #cutoff = dj_tz.now() - timedelta(days=1)
        #deleted_count, _ = Vacancy.objects.filter(
        #    is_favorite=False
        #).filter(
        #    Q(published_at__lt=cutoff) | Q(published_at__isnull=True, created_at__lt=cutoff)
        #).delete()
        cutoff_pub = dj_tz.now() - timedelta(days=1)
        cutoff_created = dj_tz.now() - timedelta(days=14)
        deleted_count, _ = Vacancy.objects.filter(
            is_favorite=False
        ).filter(
            Q(published_at__lt=cutoff_pub) | Q(published_at__isnull=True, created_at__lt=cutoff_created)
        ).delete()

        self.stdout.write(f"Удалено старых вакансий: {deleted_count}")
        
        parsers = [
            ("Сбер", self.parse_sber),
            ("Альфа-Банк", self.parse_alfa),
            ("Т-Банк", self.parse_tbank),
            ("ВТБ", self.parse_vtb),
            ("МТС", self.parse_mts),
            ("Билайн", self.parse_beeline),
            ("МегаФон", self.parse_megafon),
            ("Ростелеком", self.parse_rostelecom),
            ("Яндекс", self.parse_yandex),
            ("VK", self.parse_vk),
            ("Лаборатория Касперского", self.parse_kaspersky),
            ("НТЦ БУЛАТ", self.parse_bulat),
            ("2ГИС", self.parse_2gis),
            ("Базальт СПО", self.parse_basealt),
            ("Авиасейлс", self.parse_aviasales),
            ("ИНК", self.parse_ink),
            ("Газпром", self.parse_gazprom),
            ("Полюс", self.parse_polyus),
            ("Норникель", self.parse_nornickel),
            ("Полиметалл", self.parse_polymetal),
            ("Wildberries (RWB)", self.parse_rwb),
        ]
        for name, func in parsers:
            try:
                func()
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"Ошибка при парсинге {name}: {e}"))

        self.stdout.write(self.style.SUCCESS("Парсинг всех 8 источников завершён!"))

    '''
    def send_telegram(self, company_name, title, city, work_format, salary, url):
        token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
        chat_id = getattr(settings, "TELEGRAM_CHAT_ID", "")
        if not token or not chat_id:
            return

        fmt_str = f" | {work_format}" if work_format else ""
        text = (
            f"🔥 <b>Новая вакансия ({company_name})</b>\n\n"
            f"💼 <b>{title}</b>\n"
            f"📍 {city}{fmt_str}\n"
            f"💰 {salary}\n\n"
            f"🔗 <a href='{url}'>Открыть вакансию</a>"
        )
        #api_url = f"https://telegram.org{token}/sendMessage"
        api_url = "https://" + "api.telegram.org" + f"/bot{token}/sendMessage"
        try:
            requests.post(
                api_url,
                json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            time.sleep(0.1)  # Небольшая пауза, чтобы не упереться в лимит Telegram
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"Ошибка отправки в Telegram: {e}"))
    '''
    def send_max(self, company_name, title, city, work_format, salary, url):
        token = getattr(settings, "MAX_BOT_TOKEN", "")
        user_id = getattr(settings, "MAX_USER_ID", None)
        if not token or not user_id:
            self.stdout.write(self.style.WARNING("MAX: не задан MAX_BOT_TOKEN или MAX_USER_ID в settings.py"))
            return

        fmt_str = f" | {work_format}" if work_format else ""
        text = (
            f"🔥 **Новая вакансия ({company_name})**\n\n"
            f"💼 **{title}**\n"
            f"📍 {city}{fmt_str}\n"
            f"💰 {salary}\n\n"
            f"🔗 [Открыть вакансию]({url})"
        )
        #api_url = "https://" + "platform-api.max.ru/messages"
        host = "platform-api.max.ru"
        path = "/messages"
        api_url = f"https://{host}{path}"


        try:
            r = requests.post(
                api_url,
                params={"user_id": int(user_id)},
                headers={
                    "Authorization": token,
                    "Content-Type": "application/json",
                },
                json={
                    "text": text,
                    "format": "markdown",
                },
                timeout=10,
            )
            if r.status_code != 200:
                self.stdout.write(self.style.WARNING(f"MAX ответил {r.status_code}: {r.text}"))
            time.sleep(0.1)
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"Ошибка отправки в MAX: {e}"))

    def should_notify_max(self, obj):
        if not self.only_remote_notify:
            return True
        combined = f"{obj.title} {obj.city} {obj.work_format}".lower()
        #is_remote = any(w in combined for w in ("удален", "удалён", "remote"))
        #is_local = any(c in obj.city.lower() for c in ("иркутск", "братск", "москва"))
        #return is_remote or is_local
        return any(w in combined for w in ("удален", "удалён", "remote"))

    def save_vacancy(self, company, ext_id, title, city, work_format, salary, url, pub_date=None):   
        #_, created = Vacancy.objects.update_or_create(
        obj, created = Vacancy.objects.update_or_create(
            company=company,
            external_id=str(ext_id),
            defaults={
                "title": title[:300],
                "city": (city or "Не указан")[:150],
                "work_format": (work_format or "")[:100],
                "salary": (salary or "Не указана")[:150],
                "url": url,
                "published_at": pub_date,
            }
        )
        # Отправляем в Telegram ТОЛЬКО если вакансия впервые попала в базу
        # if created:
        if created and self.should_notify_max(obj):
            #self.send_telegram(
            self.send_max(
                obj.get_company_display(),
                obj.title,
                obj.city,
                obj.work_format,
                obj.salary,
                obj.url,
            )
        return created

    def parse_sber(self):
        self.stdout.write("1 Парсинг Сбера...")
        url = "https://rabota." + "sber.ru/public/app-candidate-public-api-gateway/api/v1/publications"
        cutoff = datetime.now(timezone.utc) - timedelta(days=1)
        added, skip, take = 0, 0, 50
        stop = False
        while not stop:
            r = requests.get(url, params={"skip": skip, "take": take}, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            vacs = r.json().get("data", {}).get("vacancies", [])
            if not vacs:
                break
            for v in vacs:
                pub_str = v.get("publicationDate")
                if not pub_str:
                    continue
                pub_date = datetime.fromisoformat(pub_str[:19] + "+00:00")
                if pub_date < cutoff:
                    stop = True
                    break
                #if not is_relevant(f"{v.get('title', '')} {v.get('specialization', '')}"):
                if not is_relevant(f"{v.get('title', '')} {v.get('specialization', '')}", self.kw, self.sw):
    
                    continue
                sal = f"от {v['salary_min']} ₽" if v.get("salary_min") else "Не указана"
                link = "https://rabota." + f"sber.ru/search/{v['internalId']}"
                #if self.save_vacancy("sber", v["internalId"], v["title"], v.get("city"), "", sal, link, pub_date):                    
                fmt = "Удаленка" if any(w in str(v).lower() for w in ("удален", "удалён", "remote")) else ""
                if self.save_vacancy("sber", v["internalId"], v["title"], v.get("city"), fmt, sal, link, pub_date):                  
                    added += 1
            skip += take
            time.sleep(0.3)
        self.stdout.write(f"  Сбер: добавлено новых {added}")

    def parse_alfa(self):
        self.stdout.write("2 Парсинг Альфа-Банка...")
        url = "https://job." + "alfabank.ru/api/vacancies"
        cutoff = datetime.now(timezone.utc) - timedelta(days=1)
        added, skip, take = 0, 0, 50
        while True:
            r = requests.get(url, params={"skip": skip, "take": take}, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            items = data.get("items", [])
            if not items:
                break
            for v in items:
                date_str = v.get("updatedAt") or v.get("createdAt")
                if not date_str:
                    continue
                pub_date = datetime.fromisoformat(date_str[:19] + "+00:00")
                if pub_date < cutoff:
                    continue
                #if not is_relevant(f"{v.get('name', '')} {v.get('groupName', '')}"):
                if not is_relevant(f"{v.get('name', '')} {v.get('groupName', '')}", self.kw, self.sw):
                    continue
                slug = v.get("slug", "")
                city = slug.split("/")[1] if len(slug.split("/")) > 1 else "Не указан"
                fmt = "Удаленка" if "remote" in slug else "Офис/гибрид"
                sal = f"от {v['minSalary']} ₽" if v.get("minSalary") else "Не указана"
                link = "https://job." + f"alfabank.ru/vacancies{slug}"
                if self.save_vacancy("alfa", v["id"], v["name"], city, fmt, sal, link, pub_date):
                    added += 1
            skip += take
            if skip >= data.get("total", 0):
                break
            time.sleep(0.3)
        self.stdout.write(f"  Альфа-Банк: добавлено новых {added}")

    def parse_tbank(self):
        self.stdout.write("3 Парсинг Т-Банка...")
        urls = [
            ("https://www." + "tbank.ru/career/vacancies/all/irkutsk/", "Иркутск"),
            ("https://www." + "tbank.ru/career/vacancies/it/", "Россия / Удалёнка"),
        ]
        added = 0
        for page_url, default_city in urls:
            r = requests.get(page_url, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            scripts = re.findall(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', r.text, re.DOTALL)
            vacs = []
            for s in scripts:
                if "vacanciesStore" in s:
                    data = json.loads(s)
                    vacs = data.get("stores", {}).get("vacanciesStore", {}).get("vacancies", [])
                    break
            for v in vacs:
                title = v.get("title", "")
                cat = v.get("category", "")
                tags = v.get("tags") or []
                #if not (is_relevant(f"{title} {cat} {' '.join(tags)}") or cat == "tcareer_it"):
                if not is_relevant(f"{title} {cat} {' '.join(tags)}", self.kw, self.sw) or cat == "tcareer_it":
                    continue
                ext_id = v.get("urlSlug") or title
                sal = v.get("salary") or "Не указана"
                fmt = "Удаленка" if any("удален" in t.lower() for t in tags) else "Офис/гибрид"
                seo_slug = v.get("seoSlug", "")
                url_slug = v.get("urlSlug", "")
                #link = v.get("redirectUrl") or ("https://www." + f"tbank.ru/career/vacancies/{seo_slug}/{url_slug}/")
                link = v.get("redirectUrl") or f"https://www.tbank.ru/career/it/vacancy/irkutsk/{seo_slug}/{url_slug}/"
                if self.save_vacancy("tbank", ext_id, title, default_city, fmt, sal, link):
                    added += 1
            time.sleep(0.3)
        self.stdout.write(f"  Т-Банк: добавлено новых {added}")

    def parse_vtb(self):
        self.stdout.write("4 Парсинг ВТБ...")
        base_url = "https://rabota-" + "vtb.ru/career"
        cutoff = datetime.now(timezone.utc) - timedelta(days=1)
        added, page = 0, 1
        stop = False
        while not stop and page <= 15:
            r = requests.get(base_url, params={"page": page}, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break
            match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.DOTALL)
            if not match:
                break
            fallback = json.loads(match.group(1)).get("props", {}).get("pageProps", {}).get("fallback", {})
            items = next((val["items"] for val in fallback.values() if isinstance(val, dict) and "items" in val), [])
            if not items:
                break
            for v in items:
                pub_str = v.get("published_at")
                if not pub_str:
                    continue
                pub_date = datetime.fromisoformat(pub_str[:-2] + ":" + pub_str[-2:])
                if pub_date < cutoff:
                    stop = True
                    break
                name = v.get("name", "")
                roles = " ".join(r.get("name", "") for r in (v.get("professional_roles") or []))
                #if not is_relevant(f"{name} {roles}"):
                if not is_relevant(f"{name} {roles}", self.kw, self.sw):
                    continue
                city = (v.get("area") or {}).get("name", "Не указан")
                sal_obj = v.get("salary_range") or v.get("salary")
                if sal_obj and (sal_obj.get("from") or sal_obj.get("to")):
                    s_from = f"от {sal_obj['from']}" if sal_obj.get("from") else ""
                    s_to = f"до {sal_obj['to']}" if sal_obj.get("to") else ""
                    sal = f"{s_from} {s_to}".strip() + " ₽"
                else:
                    sal = "Не указана"
                #link = "https://rabota-" + f"vtb.ru/career/vacancy/{v['id']}"
                link = f"https://rabota-vtb.ru/career/{v['id']}"
                #if self.save_vacancy("vtb", v["id"], name, city, "", sal, link, pub_date):
                fmt = "Удаленка" if any(w in str(v).lower() for w in ("удален", "удалён", "remote")) else ""
                if self.save_vacancy("vtb", v["id"], name, city, fmt, sal, link, pub_date):
                    added += 1
            page += 1
            time.sleep(0.4)
        self.stdout.write(f"  ВТБ: добавлено новых {added}")
    
    def parse_mts(self):
        self.stdout.write("5 Парсинг МТС...")
        #base_url = "https://job." + "mts.ru/vacancies"
        base_url = "https://job." + "mts.ru"
        cutoff = datetime.now(timezone.utc) - timedelta(days=1)
        categories = ["rabota-v-it", "tekhnicheskiy-blok"]
        added = 0
        seen = set()
        for cat in categories:
            page = 1
            while page <= 15:
                r = requests.get(f"{base_url}/vacancies", params={"cat": cat, "page": page}, headers=HEADERS, verify=False, timeout=15)
                r.encoding = "utf-8"
                if r.status_code != 200:
                    break
                soup = BeautifulSoup(r.text, "html.parser")
                cards = [a for a in soup.find_all("a", href=True) if a["href"].startswith("/vacancy/")]
                if not cards:
                    break
                new_on_page = 0
                stop_cat = False
                for card in cards:
                    link = base_url + card["href"]
                    if link in seen:
                        continue
                    seen.add(link)
                    new_on_page += 1
                    parts = list(card.stripped_strings)
                    if len(parts) < 5:
                        continue
                    pub_date = parse_ru_date(parts[0])
                    if pub_date and pub_date < cutoff:
                        stop_cat = True
                        break
                    title = parts[4]
                    #if not is_relevant(f"{title} {parts[1]}"):
                    if not is_relevant(f"{title} {parts[1]}", self.kw, self.sw):
                        continue
                    ext_id = card["href"].rstrip("/").split("/")[-1]
                    sal = next((p for p in parts if "₽" in p), "Не указана")
                    fmt = "Удаленка" if any("удален" in p.lower() for p in parts) else "Офис/гибрид"
                    if self.save_vacancy("mts", ext_id, title, parts[3], fmt, sal, link, pub_date):
                        added += 1
                if new_on_page == 0 or stop_cat:
                    break
                page += 1
                time.sleep(0.3)
        self.stdout.write(f"  МТС: добавлено новых {added}")

    def parse_beeline(self):
        self.stdout.write("6 Парсинг Билайна...")
        url = "https://job." + "beeline.ru/api/v1/vacancies/"
        added, offset, limit = 0, 0, 100
        while True:
            r = requests.get(url, params={"limit": limit, "offset": offset}, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            results = data.get("results", [])
            if not results:
                break
            for v in results:
                #if not is_relevant(f"{v.get('name', '')} {v.get('role', '')}"):
                if not is_relevant(f"{v.get('name', '')} {v.get('role', '')}", self.kw, self.sw):
                    continue
                cities = ", ".join(v.get("city") or [])
                formats = ", ".join(v.get("work_format") or [])
                s_from, s_to = v.get("gross_salary_from"), v.get("gross_salary_to")
                sal = f"{'от ' + str(s_from) if s_from else ''} {'до ' + str(s_to) if s_to else ''}".strip() + " ₽" if (s_from or s_to) else "Не указана"
                link = f"https://job." + f"beeline.ru/vacancies/{v['id']}/"
                if self.save_vacancy("beeline", v["id"], v["name"], cities, formats, sal, link):
                    added += 1
            offset += limit
            if offset >= data.get("count", 0):
                break
            time.sleep(0.2)
        self.stdout.write(f"  Билайн: добавлено новых {added}")

    def parse_megafon(self):
        self.stdout.write("7 Парсинг МегаФона...")
        base_url = "https://job." + "megafon.ru"
        catalog_url = f"{base_url}/vacancy/all/it-reshenia"
        added = 0
        seen = set()
        for page in range(1, 15):
            params = {"page": page} if page > 1 else {}
            r = requests.get(catalog_url, params=params, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break
            soup = BeautifulSoup(r.text, "html.parser")
            cards = [a for a in soup.find_all("a", href=True) if "/vacancy/" in a["href"] and "/all/" not in a["href"]]
            if not cards:
                break
            new_on_page = 0
            for card in cards:
                link = base_url + card["href"]
                if link in seen:
                    continue
                seen.add(link)
                new_on_page += 1
                parts = list(card.stripped_strings)
                if len(parts) < 3:
                    continue
                city, title = parts[0], parts[2]
                spec = parts[3] if len(parts) > 3 else ""
                #if not is_relevant(f"{title} {spec}"):
                if not is_relevant(f"{title} {spec}", self.kw, self.sw):
                    continue
                id_match = re.search(r'-(\d+)$', card["href"])
                ext_id = id_match.group(1) if id_match else card["href"]
                fmt = "Удаленка" if "Удаленка" in parts else "Офис/гибрид"
                if self.save_vacancy("megafon", ext_id, title, city, fmt, "Не указана", link):
                    added += 1
            if new_on_page == 0:
                break
            time.sleep(0.3)
        self.stdout.write(f"  МегаФон: добавлено новых {added}")

    def parse_rostelecom(self):
        self.stdout.write("8 Парсинг Ростелекома...")
        url = "https://job." + "rt.ru/backend/api/vacancies"
        fmt_map = {"remote": "Удаленка", "onsite": "В офисе", "hybrid": "Гибрид"}
        added = 0
        page = 0
        seen = set()

        while True:
            r = requests.get(url, params={"searchString": "", "page": page, "size": 10}, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            vacs = data.get("vacancies", [])
            if not vacs:
                break
            new_on_page = 0
            for v in vacs:
                if v["id"] in seen:
                    continue
                seen.add(v["id"])
                new_on_page += 1
                dirs = " ".join(d.get("name", "") for d in (v.get("directions") or []))
                #if not is_relevant(f"{v.get('name', '')} {dirs}"):
                if not is_relevant(f"{v.get('name', '')} {dirs}", self.kw, self.sw):
                    continue
                s_from, s_to = v.get("salaryFrom"), v.get("salaryTo")
                sal = f"{'от ' + str(s_from) if s_from else ''} {'до ' + str(s_to) if s_to else ''}".strip() + " ₽" if (s_from or s_to) else "Не указана"
                link = f"https://job." + f"rt.ru/vacancy/{v['id']}"
                if self.save_vacancy("rostelecom", v["id"], v["name"], (v.get("city") or {}).get("name"), fmt_map.get(v.get("workFormat"), ""), sal, link):
                    added += 1
            if new_on_page == 0 or page + 1 >= data.get("totalPages", 0):
                break
            page += 1
            time.sleep(0.2)
        self.stdout.write(f"  Ростелеком: добавлено новых {added}")
        
    def parse_yandex(self):
        self.stdout.write("9 Парсинг Яндекса...")
        base_url = "https://" + "yandex.ru"
        next_url = f"{base_url}/jobs/api/jobs/publications?work_modes=remote&page_size=50"
        cutoff = datetime.now(timezone.utc) - timedelta(days=1)
        added = 0

        while next_url:
            r = requests.get(next_url, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            for v in data.get("results", []):
                mod_str = v.get("modified")
                pub_date = datetime.fromisoformat(mod_str[:19] + "+00:00") if mod_str else None
                if pub_date and pub_date < cutoff:
                    continue

                title = v.get("title", "")
                vac_info = v.get("vacancy") or {}
                skills = " ".join(s.get("name", "") for s in (vac_info.get("skills") or []))
                service = (v.get("public_service") or {}).get("name", "")

                #if not is_relevant(f"{title} {skills} {service}"):
                if not is_relevant(f"{title} {skills} {service}", self.kw, self.sw):
                    continue

                cities = ", ".join(c.get("name", "") for c in (vac_info.get("cities") or [])) or "Удалённо / РФ"
                modes = ", ".join(m.get("name", "") for m in (vac_info.get("work_modes") or [])) or "Удалённый"
                slug = v.get("publication_slug_url", "")
                link = v.get("redirect_url") or f"{base_url}/jobs/vacancies/{slug}"

                if self.save_vacancy("yandex", v["id"], title, cities, modes, "Не указана", link, pub_date):
                    added += 1

            nxt = data.get("next")
            next_url = (base_url + nxt) if (nxt and nxt.startswith("/")) else nxt
            time.sleep(0.3)

        self.stdout.write(f"  Яндекс: добавлено новых {added}")

    def parse_vk(self):
        self.stdout.write("10 Парсинг VK...")
        base_url = "https://team." + "vk.company"
        next_url = f"{base_url}/career/api/v2/vacancies/?limit=50&remote=true"
        added = 0

        while next_url:
            if next_url.startswith("http://"):
                next_url = "https://" + next_url[7:]
            r = requests.get(next_url, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break
            data = r.json()
            for v in data.get("results", []):
                title = v.get("title", "")
                spec = (v.get("specialty") or {}).get("name", "")
                area = (v.get("prof_area") or {}).get("name", "")
                tags = " ".join(t.get("name", "") for t in (v.get("tags") or []))

                #if not is_relevant(f"{title} {spec} {area} {tags}"):
                if not is_relevant(f"{title} {spec} {area} {tags}", self.kw, self.sw):
                    continue

                town = (v.get("town") or {}).get("name", "Удалённо")
                raw_fmt = v.get("work_format") or ""
                fmt = f"Удаленка ({raw_fmt})" if v.get("remote") else raw_fmt
                link = f"{base_url}/vacancy/{v['id']}/"

                if self.save_vacancy("vk", v["id"], title, town, fmt, "Не указана", link):
                    added += 1

            next_url = data.get("next")
            time.sleep(0.2)

        self.stdout.write(f"  VK: добавлено новых {added}")

    def parse_kaspersky(self):
        self.stdout.write("11 Парсинг Лаборатории Касперского...")
        base_url = "https://careers." + "kaspersky.ru"
        added = 0
        seen = set()

        for page in range(1, 15):
            params = {"page": page} if page > 1 else {}
            r = requests.get(f"{base_url}/vacancies", params=params, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break

            soup = BeautifulSoup(r.text, "html.parser")
            links = soup.find_all("a", attrs={"data-testid": "goto-vacancy-link"})
            if not links:
                break

            new_on_page = 0
            for a in links:
                href = a.get("href", "")
                if not href.startswith("/vacancy/") or href in seen:
                    continue
                seen.add(href)
                new_on_page += 1

                title = a.get_text(strip=True)
                card = a.find_parent("div") or a.parent.parent
                cat_tag = card.find(attrs={"data-testid": re.compile(r"^vacancy-tag-category-")}) if card else None
                city_tags = card.find_all(attrs={"data-testid": re.compile(r"^vacancy-tag-city-")}) if card else []

                category = cat_tag.get_text(strip=True) if cat_tag else ""
                cities_list = [c.get_text(strip=True) for c in city_tags]
                cities_str = ", ".join(cities_list) or "Не указан"

                if not is_relevant(f"{title} {category}", self.kw, self.sw):
                    continue

                is_remote = any(w in cities_str.lower() for w in ("вся россия", "удален", "удалён", "remote"))
                fmt = "Удаленка" if is_remote else "Офис/гибрид"
                ext_id = href.rstrip("/").split("/")[-1]
                link = base_url + href

                if self.save_vacancy("kaspersky", ext_id, title, cities_str, fmt, "Не указана", link):
                    added += 1

            if new_on_page == 0:
                break
            time.sleep(0.3)

        self.stdout.write(f"  Лаборатория Касперского: добавлено новых {added}")

    def parse_bulat(self):
        self.stdout.write("12 Парсинг НТЦ БУЛАТ...")
        url = "https://www." + "opk-bulat.ru/about/vacancy/"
        r = requests.get(url, headers=HEADERS, verify=False, timeout=15)
        r.encoding = "utf-8"
        if r.status_code != 200:
            return

        soup = BeautifulSoup(r.text, "html.parser")
        added = 0

        for a in soup.find_all("a", href=True):
            subtitle = a.find("div", class_="subtitle")
            if not subtitle:
                continue

            title = subtitle.get_text(strip=True)
            paragraphs = [p.get_text(strip=True) for p in a.find_all("p") if p.get_text(strip=True)]
            city = paragraphs[0] if len(paragraphs) > 0 else "Москва"
            desc = paragraphs[1] if len(paragraphs) > 1 else ""

            if not is_relevant(f"{title} {desc}", self.kw, self.sw):
                continue

            href = a["href"].split("?")[0]
            ext_id = href.rstrip("/").split("/")[-1] or title
            is_remote = any(w in f"{title} {city} {desc}".lower() for w in ("удален", "удалён", "remote"))
            fmt = "Удаленка" if is_remote else "Офис"

            if self.save_vacancy("bulat", ext_id, title, city, fmt, "Не указана", href):
                added += 1

        self.stdout.write(f"  НТЦ БУЛАТ: добавлено новых {added}")

    def parse_2gis(self):
        self.stdout.write("13 Парсинг 2ГИС...")
        base_url = "https://job." + "2gis.ru"
        added = 0
        seen = set()

        for page in range(1, 10):
            params = {"page": page} if page > 1 else {}
            r = requests.get(f"{base_url}/vacancies", params=params, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break

            soup = BeautifulSoup(r.text, "html.parser")
            links = [a for a in soup.find_all("a", href=True) if re.match(r"^/vacancies/[^/]+/\d+$", a["href"])]
            if not links:
                break

            new_on_page = 0
            for a in links:
                href = a["href"]
                if href in seen:
                    continue
                seen.add(href)
                new_on_page += 1

                h4 = a.find("h4")
                if not h4:
                    continue
                title = h4.get_text(strip=True)
                p = a.find("p")
                desc = p.get_text(strip=True) if p else ""
                chips = [c.get_text(strip=True) for c in a.find_all(attrs={"data-slot": "chip"})]
                chips_str = " ".join(chips)

                if not is_relevant(f"{title} {chips_str} {desc}", self.kw, self.sw):
                    continue

                is_remote = any("удалён" in c.lower() or "удален" in c.lower() for c in chips)
                fmt = "Удаленка" if is_remote else "Офис/гибрид"
                city = chips[-1] if chips else "Не указан"
                ext_id = href.rstrip("/").split("/")[-1]
                link = base_url + href

                if self.save_vacancy("2gis", ext_id, title, city, fmt, "Не указана", link):
                    added += 1

            if new_on_page == 0:
                break
            time.sleep(0.3)

        self.stdout.write(f"  2ГИС: добавлено новых {added}")

    def parse_basealt(self):
        self.stdout.write("14 Парсинг Базальт СПО...")
        base_url = "https://www." + "basealt.ru"
        to_visit = [f"{base_url}/vacancies"]
        visited = set()
        added = 0

        while to_visit:
            curr_url = to_visit.pop(0)
            if curr_url in visited:
                continue
            visited.add(curr_url)

            r = requests.get(curr_url, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                continue

            soup = BeautifulSoup(r.text, "html.parser")

            # Собираем ссылки пагинации (page-2, page-3 и т.д.)
            for pag_a in soup.find_all("a", href=True):
                href = pag_a["href"]
                if "/vacancies/page-" in href:
                    full_pag = href if href.startswith("http") else base_url + href
                    if full_pag not in visited and full_pag not in to_visit:
                        to_visit.append(full_pag)

            for copy_a in soup.find_all("a", class_="copy-url", href=True):
                card = copy_a.find_parent("div")
                while card and not card.find("h2"):
                    card = card.parent
                if not card:
                    continue

                h2 = card.find("h2")
                title = h2.get_text(strip=True) if h2 else ""
                if not title:
                    continue

                card_text = card.get_text(" ", strip=True)
                if not is_relevant(f"{title} {card_text[:400]}", self.kw, self.sw):
                    continue

                # Извлекаем город(а) из верхнего блока карточки до заголовка h2
                header_block = copy_a.find_parent("div").parent if copy_a.find_parent("div") else None
                city = header_block.get_text(" ", strip=True).replace("Cсылка скопирована в буфер обмена", "").strip() if header_block else "Москва"
                city = city or "Москва"

                is_remote = any(w in card_text.lower() for w in ("удален", "удалён", "remote"))
                fmt = "Удаленка" if is_remote else "Офис/гибрид"

                raw_href = copy_a["href"]
                link = raw_href if raw_href.startswith("http") else base_url + raw_href
                ext_id = raw_href.split("#")[-1] if "#" in raw_href else title

                if self.save_vacancy("basealt", ext_id, title, city, fmt, "Не указана", link):
                    added += 1

            time.sleep(0.3)

        self.stdout.write(f"  Базальт СПО: добавлено новых {added}")

    def parse_aviasales(self):
        self.stdout.write("15 Парсинг Авиасейлс...")
        api_url = "https://vacancies-app." + "aviasales.ru/api/vacancies"
        r = requests.get(api_url, params={"language": "ru"}, headers=HEADERS, verify=False, timeout=15)
        if r.status_code != 200:
            return

        added = 0
        for v in r.json():
            title = (v.get("position") or "").strip()
            tags = " ".join(v.get("tags") or [])
            team = (v.get("team") or {}).get("name", "")

            if not is_relevant(f"{title} {tags} {team}", self.kw, self.sw):
                continue

            work_place = v.get("workPlace") or ""
            is_remote = "удалён" in work_place.lower() or "удален" in work_place.lower()
            fmt = "Удаленка" if is_remote else (work_place or "Офис/гибрид")
            city = "Удалённо" if is_remote else "Не указан"
            link = f"https://aviasales.ru/about/vacancies/{v['id']}"

            if self.save_vacancy("aviasales", v["id"], title, city, fmt, "Не указана", link):
                added += 1

        self.stdout.write(f"  Авиасейлс: добавлено новых {added}")

    def parse_ink(self):
        self.stdout.write("16 Парсинг ИНК...")
        base_url = "https://" + "irkutskoil.ru"
        api_url = f"{base_url}/api/vacancies/"
        added = 0
        seen = set()
        page = 1
        total_pages = 1

        while page <= total_pages and page <= 30:
            params = {
                "q": "",
                "organization": "",
                "schedule": "",
                "type": "",
                "education": "false",
                "hot": "false",
                "PAGEN_1": page,
                "page": page,
            }
            r = requests.get(api_url, params=params, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break

            data = r.json()
            total_pages = (data.get("nav") or {}).get("total", 1)
            items = data.get("items") or []
            if not items:
                break

            new_on_page = 0
            for v in items:
                code = v.get("code") or v.get("detailPageUrl", "")
                if not code or code in seen:
                    continue
                seen.add(code)
                new_on_page += 1

                title = (v.get("name") or "").strip()
                orgs = " ".join(o.get("name", "") for o in (v.get("organization") or []))
                v_type = (v.get("type") or {}).get("value", "")

                if not is_relevant(f"{title} {orgs} {v_type}", self.kw, self.sw):
                    continue

                city = (v.get("location") or {}).get("value") or (v.get("city") or {}).get("value") or "Иркутская область"
                sched = (v.get("schedule") or {}).get("value", "").strip()
                is_remote = "удален" in f"{title} {sched}".lower() or "удалён" in f"{title} {sched}".lower()
                fmt = "Удаленка" if is_remote else (sched or "Офис/вахта")

                detail_path = v.get("detailPageUrl") or f"/career/vacancies/{code}/"
                link = detail_path if detail_path.startswith("http") else base_url + detail_path

                if self.save_vacancy("ink", code, title, city, fmt, "Не указана", link):
                    added += 1

            if new_on_page == 0:
                break
            page += 1
            time.sleep(0.2)

        self.stdout.write(f"  ИНК: добавлено новых {added}")

    def parse_gazprom(self):
        self.stdout.write("17 Парсинг Газпрома...")
        base_url = "https://www." + "gazpromvacancy.ru"
        added = 0
        seen = set()

        for page in range(1, 25):
            url = f"{base_url}/vacancies/" if page == 1 else f"{base_url}/vacancies/page/{page}/"
            r = requests.get(url, headers=HEADERS, verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break

            soup = BeautifulSoup(r.text, "html.parser")
            links = [a for a in soup.find_all("a", href=True) if "vacancies/job/" in a["href"]]
            if not links:
                break

            new_on_page = 0
            for a in links:
                href = a["href"].lstrip("/")
                if href in seen:
                    continue
                seen.add(href)
                new_on_page += 1

                title = " ".join(a.get_text(strip=True).split())
                card = a.find_parent("div", class_="body")
                outer = card.parent if card and card.parent else card
                full_text = " ".join(outer.stripped_strings) if outer else title

                if not is_relevant(f"{title} {full_text}", self.kw, self.sw):
                    continue

                # Извлекаем регион (обычно идёт сразу после даты)
                strings = [s.strip() for s in outer.stripped_strings if s.strip() and s.strip() != title] if outer else []
                city = strings[1] if len(strings) > 1 else (strings[0] if strings else "РФ")

                is_remote = any(w in full_text.lower() for w in ("удален", "удалён", "remote"))
                fmt = "Удаленка" if is_remote else "Офис/вахта"

                slug = href.rstrip("/").split("/")[-1]
                ext_id = slug.split("-")[0] if "-" in slug else slug
                link = f"{base_url}/{href}"

                if self.save_vacancy("gazprom", ext_id, title, city, fmt, "Не указана", link):
                    added += 1

            if new_on_page == 0:
                break
            time.sleep(0.3)

        self.stdout.write(f"  Газпром: добавлено новых {added}")
        
    def parse_polyus(self):
        self.stdout.write("18 Парсинг Полюса...")
        base_url = "https://career." + "polyus.com"
        added = 0
        seen = set()

        for page in range(1, 20):
            params = {"PAGEN_1": page} if page > 1 else {}
            r = cffi_requests.get(f"{base_url}/vacancies/", params=params, impersonate="chrome", verify=False, timeout=15)
            r.encoding = "utf-8"
            if r.status_code != 200:
                break

            soup = BeautifulSoup(r.text, "html.parser")
            cards = soup.find_all("a", class_="card-result__link", href=True)
            if not cards:
                break

            new_on_page = 0
            for card in cards:
                href = card["href"]
                if href in seen:
                    continue
                seen.add(href)
                new_on_page += 1

                h3 = card.find(class_="card-result__title")
                title = h3.get_text(strip=True) if h3 else ""
                if not title:
                    continue

                full_text = " ".join(card.stripped_strings)
                if not is_relevant(f"{title} {full_text}", self.kw, self.sw):
                    continue

                strings = [s.strip() for s in card.stripped_strings if s.strip()]
                city = strings[-1] if strings else "РФ"
                is_remote = any(w in full_text.lower() for w in ("удален", "удалён", "remote"))
                fmt = "Удаленка" if is_remote else "Офис/вахта"

                ext_id = href.rstrip("/").split("/")[-1]
                link = base_url + href

                if self.save_vacancy("polyus", ext_id, title, city, fmt, "Не указана", link):
                    added += 1

            if new_on_page == 0:
                break
            time.sleep(0.3)

        self.stdout.write(f"  Полюс: добавлено новых {added}")

    def parse_nornickel(self):
        self.stdout.write("19 Парсинг Норникеля...")
        base_url = "https://career." + "nornickel.ru"
        urls = [f"{base_url}/vacancies/", f"{base_url}/vacancies/it/"]
        added = 0
        seen = set()

        for start_url in urls:
            for page in range(1, 15):
                params = {"PAGEN_1": page} if page > 1 else {}
                r = requests.get(start_url, params=params, headers=HEADERS, verify=False, timeout=15)
                r.encoding = "utf-8"
                if r.status_code != 200:
                    break

                soup = BeautifulSoup(r.text, "html.parser")
                cards = soup.find_all("a", class_="filter-app__result", href=True)
                if not cards:
                    break

                new_on_page = 0
                for card in cards:
                    href = card["href"]
                    if href in seen:
                        continue
                    seen.add(href)
                    new_on_page += 1

                    name_el = card.find(class_="filter-app__result-name")
                    title = name_el.get_text(strip=True) if name_el else ""
                    if not title:
                        continue

                    full_text = " ".join(card.stripped_strings)
                    if not is_relevant(f"{title} {full_text}", self.kw, self.sw):
                        continue

                    sal_el = card.find(class_="filter-app__result-salary-info")
                    sal = " ".join(sal_el.stripped_strings) if sal_el else "Не указана"

                    strings = [s.strip() for s in card.stripped_strings if s.strip()]
                    city = strings[-3] if len(strings) >= 3 else "РФ"
                    is_remote = any(w in full_text.lower() for w in ("удален", "удалён", "remote"))
                    fmt = "Удаленка" if is_remote else "Офис/вахта"

                    slug = href.rstrip("/").split("/")[-1]
                    ext_id = slug.split("-")[0] if "-" in slug else slug
                    link = base_url + href

                    if self.save_vacancy("nornickel", ext_id, title, city, fmt, sal, link):
                        added += 1

                if new_on_page == 0:
                    break
                time.sleep(0.3)

        self.stdout.write(f"  Норникель: добавлено новых {added}")

    def parse_polymetal(self):
        self.stdout.write("20 Парсинг Полиметалла...")
        base_url = "https://www." + "polymetal.ru"
        api_url = f"{base_url}/api/vacancies/"
        added = 0
        seen = set()
        page = 1
        total_pages = 1

        while page <= total_pages and page <= 35:
            params = {
                "name": "",
                "city": "",
                "placement": "",
                "region": "",
                "employment": "",
                "page": page,
            }
            r = requests.get(api_url, params=params, headers=HEADERS, verify=False, timeout=15)
            if r.status_code != 200:
                break

            data = r.json()
            total_pages = (data.get("nav") or {}).get("total", 1)
            items = data.get("items") or []
            if not items:
                break

            new_on_page = 0
            for v in items:
                ext_id = str(v.get("id") or v.get("code") or "")
                if not ext_id or ext_id in seen:
                    continue
                seen.add(ext_id)
                new_on_page += 1

                title = (v.get("name") or "").strip()
                if not is_relevant(title, self.kw, self.sw):
                    continue

                city = (
                    (v.get("placement") or {}).get("value")
                    or (v.get("city") or {}).get("value")
                    or (v.get("region") or {}).get("value")
                    or "РФ"
                )
                emp = (v.get("employment") or {}).get("value", "").strip()
                is_remote = any(w in f"{title} {emp}".lower() for w in ("удален", "удалён", "remote"))
                fmt = "Удаленка" if is_remote else (emp or "Офис/вахта")

                sal_raw = (v.get("salaryFrom") or {}).get("value", "").strip()
                sal = f"от {sal_raw} ₽" if sal_raw else "Не указана"

                detail_path = v.get("detailPageUrl") or ""
                hh_link = (v.get("link") or {}).get("value", "")
                link = (base_url + detail_path) if detail_path else hh_link

                if self.save_vacancy("polymetal", ext_id, title, city, fmt, sal, link):
                    added += 1

            if new_on_page == 0:
                break
            page += 1
            time.sleep(0.2)

        self.stdout.write(f"  Полиметалл: добавлено новых {added}")

    def parse_rwb(self):
        self.stdout.write("21 Парсинг Wildberries (RWB)...")
        base_url = "https://career." + "rwb.ru"
        api_url = f"{base_url}/hr-crm-api/api/v2/pub/vacancies"
        limit = 50
        offset = 0
        total = 1
        added = 0

        while offset < total and offset < 1000:
            r = requests.get(
                api_url,
                params={"limit": limit, "offset": offset},
                headers=HEADERS,
                verify=False,
                timeout=15,
            )
            if r.status_code != 200:
                break

            payload = r.json().get("data") or {}
            total = (payload.get("range") or {}).get("count", 0)
            items = payload.get("items") or []
            if not items:
                break

            for v in items:
                title = (v.get("name") or "").strip()
                direction = (v.get("direction_title") or "").strip()
                role = (v.get("direction_role_title") or "").strip()

                if not is_relevant(f"{title} {direction} {role}", self.kw, self.sw):
                    continue

                emp_titles = [e.get("title", "") for e in (v.get("employment_types") or []) if e.get("title")]
                emp_str = ", ".join(emp_titles)
                is_remote = any("удален" in e.lower() or "удалён" in e.lower() for e in emp_titles)
                fmt = f"Удаленка ({emp_str})" if is_remote else (emp_str or "Офис/гибрид")

                city = (v.get("city_title") or "").strip() or ("Удалённо" if is_remote else "Москва")
                ext_id = v["id"]
                link = f"{base_url}/vacancies/{ext_id}"

                if self.save_vacancy("rwb", ext_id, title, city, fmt, "Не указана", link):
                    added += 1

            offset += limit
            time.sleep(0.2)

        self.stdout.write(f"  Wildberries (RWB): добавлено новых {added}")
