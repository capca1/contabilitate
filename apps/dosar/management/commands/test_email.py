"""Verifică serverul de e-mail: python manage.py test_email destinatar@exemplu.ro"""
import smtplib

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Trimite un e-mail de probă și arată configurarea (fără parolă).'

    def add_arguments(self, parser):
        parser.add_argument('catre')

    def handle(self, *args, catre, **opts):
        if 'console' in settings.EMAIL_BACKEND:
            raise CommandError('EMAIL_HOST nu este setat în .env: e-mailurile se afișează doar în consolă.')
        self.stdout.write(f'Server: {settings.EMAIL_HOST}:{settings.EMAIL_PORT} TLS={settings.EMAIL_USE_TLS} '
                          f'utilizator={settings.EMAIL_HOST_USER or "(gol)"} parola={"setată" if settings.EMAIL_HOST_PASSWORD else "(goală)"}')
        self.stdout.write(f'Expeditor: {settings.DEFAULT_FROM_EMAIL}')
        if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
            raise CommandError('Completează EMAIL_HOST_USER și EMAIL_HOST_PASSWORD în .env.')
        try:
            send_mail('Test Contabilitate', 'Serverul de e-mail al aplicației funcționează.', settings.DEFAULT_FROM_EMAIL, [catre])
        except smtplib.SMTPAuthenticationError as exc:
            raise CommandError(f'Autentificare respinsă (utilizator/parolă greșite sau fără drept SMTP): {exc.smtp_code}')
        except smtplib.SMTPSenderRefused as exc:
            raise CommandError(f'Expeditorul „{settings.DEFAULT_FROM_EMAIL}” e refuzat: {exc.smtp_code} — folosește adresa căsuței autentificate în DEFAULT_FROM_EMAIL.')
        except Exception as exc:
            raise CommandError(f'{type(exc).__name__}: {exc}')
        self.stdout.write(self.style.SUCCESS(f'Trimis la {catre}.'))
