from django.db import models

class Vacancy(models.Model):
    COMPANY_CHOICES = [
        ('sber', 'Сбер'),
        ('alfa', 'Альфа-Банк'),
        ('tbank', 'Т-Банк'),
        ('vtb', 'ВТБ'),
        ('mts', 'МТС'),
        ('beeline', 'Билайн'),
        ('megafon', 'МегаФон'),
        ('rostelecom', 'Ростелеком'),
        ('yandex', 'Яндекс'),
        ('vk', 'VK'),
        ('kaspersky', 'Лаборатория Касперского'),
        ('bulat', 'НТЦ БУЛАТ'),
        ('2gis', '2ГИС'),
        ('basealt', 'Базальт СПО (Альт)'),
        ('aviasales', 'Авиасейлс'),
        ('ink', 'ИНК'),
        ('gazprom', 'Газпром'),
        ('polyus', 'Полюс'),
        ('nornickel', 'Норникель'),
        ('polymetal', 'Полиметалл'),
        ('rwb', 'Wildberries (RWB)'),
    ]

    company = models.CharField("Компания", max_length=20, choices=COMPANY_CHOICES)
    external_id = models.CharField("ID в системе компании", max_length=150)
    title = models.CharField("Должность", max_length=300)
    city = models.CharField("Город", max_length=150, default="Не указан")
    work_format = models.CharField("Формат работы", max_length=100, blank=True)
    salary = models.CharField("Зарплата", max_length=150, default="Не указана")
    url = models.URLField("Ссылка на вакансию", max_length=500)
    published_at = models.DateTimeField("Дата публикации", null=True, blank=True)
    created_at = models.DateTimeField("Добавлено в базу", auto_now_add=True)
    is_favorite = models.BooleanField("В избранном", default=False)

    class Meta:
        verbose_name = "Вакансия"
        verbose_name_plural = "Вакансии"
        # Защита от дублей при повторных запусках парсера
        unique_together = ('company', 'external_id')
        ordering = ['-published_at', '-created_at']

    def __str__(self):
        return f"[{self.get_company_display()}] {self.title} ({self.city})"

class ParserSettings(models.Model):
    keywords = models.TextField(
        "Ключевые слова (через запятую)",
        default="linux, python, поддержк, администратор, sql, engineer, develop, разработчик, программист, инженер, сетев, инфраструктур, devops, data, it, ит, иб, waf, ml",
        help_text="Вакансия сохраняется, если в названии или тегах есть хотя бы одно из этих слов"
    )
    stop_words = models.TextField(
        "Стоп-слова (через запятую)",
        blank=True,
        default="охране труда, бухгалтер, бригадир, монтажник, энергетик, офиса продаж, прямых продаж, руководитель",
        help_text="Вакансия отбрасывается, если содержит любое из этих слов"
    )
    only_remote_notify = models.BooleanField(
        "Уведомлять в MAX только об удалёнке",
        default=True
    )
    days_to_parse = models.PositiveIntegerField(
        "За сколько дней собирать вакансии",
        default=1
    )

    class Meta:
        verbose_name = "Настройки парсера"
        verbose_name_plural = "Настройки парсера"

    def __str__(self):
        return "Глобальные настройки парсера и фильтров"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
