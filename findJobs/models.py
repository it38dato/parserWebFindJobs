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
