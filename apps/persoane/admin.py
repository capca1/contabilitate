from django.contrib import admin

from .models import MiscareSold, ObligatiePersoana, Persoana, RolPersoana


class RolPersoanaInline(admin.TabularInline):
    model = RolPersoana
    extra = 0


@admin.register(Persoana)
class PersoanaAdmin(admin.ModelAdmin):
    list_display = ('nume', 'firma', 'roluri', 'cnp', 'activ')
    list_filter = ('firma', 'activ')
    inlines = [RolPersoanaInline]


@admin.register(ObligatiePersoana)
class ObligatiePersoanaAdmin(admin.ModelAdmin):
    list_display = ('data', 'persoana', 'tip', 'suma_bruta', 'suma_neta')
    list_filter = ('firma', 'tip')


@admin.register(MiscareSold)
class MiscareSoldAdmin(admin.ModelAdmin):
    list_display = ('data', 'persoana', 'rol', 'categorie', 'suma', 'descriere')
    list_filter = ('firma', 'persoana', 'categorie')
