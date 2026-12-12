import csv
from django.contrib import admin, messages
from django.http import HttpResponse
from django.utils.html import format_html
from .models import Vacancy, ParserSettings

@admin.action(description="⭐ Добавить выбранные в избранное (защитить от удаления)")
def make_favorite(modeladmin, request, queryset):
    updated = queryset.update(is_favorite=True)
    modeladmin.message_user(
        request,
        f"В избранное добавлено вакансий: {updated}. Они не будут удаляться при автоочистке.",
        messages.SUCCESS,
    )


@admin.action(description="☆ Снять отметку «Избранное»")
def remove_favorite(modeladmin, request, queryset):
    updated = queryset.update(is_favorite=False)
    modeladmin.message_user(
        request,
        f"Снята отметка избранного у вакансий: {updated}.",
        messages.INFO,
    )


@admin.action(description="📥 Выгрузить выбранные в CSV (для Excel)")
def export_to_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = 'attachment; filename="vacancies_export.csv"'

    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Компания', 'Должность', 'Город', 'Формат работы', 'Зарплата', 'Избранное', 'Ссылка', 'Дата добавления'])

    for v in queryset:
        writer.writerow([
            v.get_company_display(),
            v.title,
            v.city,
            v.work_format or 'Не указан',
            v.salary,
            'Да' if v.is_favorite else 'Нет',
            v.url,
            v.created_at.strftime('%d.%m.%Y %H:%M') if v.created_at else '',
        ])

    return response

class HasSalaryFilter(admin.SimpleListFilter):
    title = "Наличие зарплаты"
    parameter_name = "has_salary"

    def lookups(self, request, model_admin):
        return (
            ("yes", "💰 С указанной зарплатой"),
            ("no", "— Зарплата не указана"),
        )

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.exclude(salary__iexact="Не указана").exclude(salary="")
        if self.value() == "no":
            return queryset.filter(salary__iexact="Не указана")
        return queryset

@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ('title', 'company', 'city', 'work_format', 'salary', 'is_favorite', 'open_link', 'created_at')
    list_editable = ('is_favorite',)
    #list_filter = ('company', 'is_favorite', 'work_format', 'created_at')
    list_filter = ('company', HasSalaryFilter, 'is_favorite', 'work_format', 'created_at')
    show_full_result_count = True
    search_fields = ('title', 'city', 'salary')
    ordering = ('-created_at',)
    list_per_page = 50
    actions = [make_favorite, remove_favorite, export_to_csv]

    @admin.display(description="Ссылка")
    def open_link(self, obj):
        return format_html('<a href="{}" target="_blank">Открыть ↗</a>', obj.url)

@admin.register(ParserSettings)
class ParserSettingsAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'only_remote_notify', 'days_to_parse')

    def has_add_permission(self, request):
        return not ParserSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False