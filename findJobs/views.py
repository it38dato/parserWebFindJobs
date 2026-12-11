from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q
from .models import Vacancy
from datetime import timedelta
from django.utils import timezone
from django.core.management import call_command
from django.contrib import messages
from django.views.decorators.http import require_POST

import threading
from django.db import close_old_connections

def index(request):
    qs = Vacancy.objects.all()

    q = request.GET.get('q', '').strip()
    company = request.GET.get('company', '').strip()
    city = request.GET.get('city', '').strip()
    # remote = request.GET.get('remote', '')
    # fav = request.GET.get('fav', '')
    remote = request.GET.get('remote', '').strip()
    fav = request.GET.get('fav', '').strip()

    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(city__icontains=q))
    if company:
        qs = qs.filter(company=company)
    if city:
        qs = qs.filter(city__icontains=city)
    # if remote == '1':
    if remote:
        qs = qs.filter(
            Q(work_format__contains='удален') |
            Q(work_format__contains='Удален') |
            Q(work_format__contains='удалён') |
            Q(work_format__contains='Удалён') |
            Q(work_format__icontains='remote') |
            Q(title__contains='удален') |
            Q(title__contains='Удален') |
            Q(title__contains='удалён') |
            Q(title__contains='Удалён') |
            Q(city__contains='удален') |
            Q(city__contains='Удален') |
            Q(city__contains='удалён') |
            Q(city__contains='Удалён')
        )
    # if fav == '1':
    if fav:
        qs = qs.filter(is_favorite=True)


    context = {
        'findJobs': qs[:200],  # Показываем до 200 последних подходящих вакансий
        'total_count': qs.count(),
        'companies': Vacancy.COMPANY_CHOICES,
        'selected_q': q,
        'selected_company': company,
        'selected_city': city,
        'selected_remote': remote,
        'selected_fav': fav,
        'is_parsing': IS_PARSING,
    }
    return render(request, 'findJobs/index.html', context)

def toggle_favorite(request, pk):
    vac = get_object_or_404(Vacancy, pk=pk)
    vac.is_favorite = not vac.is_favorite
    vac.save()
    return redirect(request.META.get('HTTP_REFERER', '/'))

# Флаг, чтобы не запустить два парсера одновременно при двойном клике
IS_PARSING = False

def _background_parse_task():
    global IS_PARSING
    try:
        close_old_connections()
        cutoff = timezone.now() - timedelta(days=1)
        Vacancy.objects.filter(
            is_favorite=False
        ).filter(
            Q(published_at__lt=cutoff) | Q(published_at__isnull=True, created_at__lt=cutoff)
        ).delete()

        call_command('parse_jobs')
    finally:
        IS_PARSING = False
        close_old_connections()

@require_POST
def run_parser(request):
    # Удаляем не-избранные вакансии старше 24 часов (вчерашние и более старые)
    cutoff = timezone.now() - timedelta(days=1)
    #deleted_count, _ = Vacancy.objects.filter(
    #    is_favorite=False,
    #    created_at__lt=cutoff
    #).delete()
    
    #deleted_count, _ = Vacancy.objects.filter(
    #    is_favorite=False
    #).filter(
    #    Q(published_at__lt=cutoff) | Q(published_at__isnull=True, created_at__lt=cutoff)
    #).delete()

    # Запускаем сбор свежих вакансий со всех 8 источников
    #call_command('parse_jobs')
    #messages.success(request, f"База обновлена! Удалено старых вакансий: {deleted_count}.")

    global IS_PARSING
    if IS_PARSING:
        messages.warning(request, "Парсинг уже запущен в фоне. Подождите 15–20 секунд и обновите страницу.")
        return redirect('index')

    IS_PARSING = True
    thread = threading.Thread(target=_background_parse_task, daemon=True)
    thread.start()

    messages.info(request, "Фоновое обновление запущено! Новые вакансии появятся в таблице через 15–20 секунд (просто обновите страницу).")
    return redirect('index')