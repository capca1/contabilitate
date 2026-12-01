from django.contrib import admin

from .models import MiscareSold, Persoana


@admin.register(Persoana)
class PersoanaAdmin(admin.ModelAdmin):
    list_display = ('nume', 'firma', 'roluri', 'activ')
    list_filter = ('firma',)


@admin.register(MiscareSold)
class MiscareSoldAdmin(admin.ModelAdmin):
    list_display = ('data', 'persoana', 'categorie', 'suma', 'descriere')
    list_filter = ('firma', 'persoana', 'categorie')
