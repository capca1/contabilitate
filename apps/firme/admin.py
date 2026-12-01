from django.contrib import admin

from .models import AccesFirma, Firma


class AccesInline(admin.TabularInline):
    model = AccesFirma
    extra = 0


@admin.register(Firma)
class FirmaAdmin(admin.ModelAdmin):
    list_display = ('denumire', 'cif', 'platitor_tva', 'activa')
    search_fields = ('denumire', 'cif')
    inlines = [AccesInline]
