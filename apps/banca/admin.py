from django.contrib import admin

from .models import ContBancar, ImportExtras, Potrivire, RegulaBanca, TranzactieBancara


@admin.register(ContBancar)
class ContBancarAdmin(admin.ModelAdmin):
    list_display = ('iban', 'banca', 'moneda', 'firma', 'activ')
    list_filter = ('firma', 'banca')


@admin.register(TranzactieBancara)
class TranzactieAdmin(admin.ModelAdmin):
    list_display = ('data', 'data_efectuarii', 'cont', 'suma', 'moneda', 'contrapartida', 'stare')
    list_filter = ('firma', 'cont', 'stare')
    search_fields = ('descriere', 'contrapartida', 'referinta')
    exclude = ('brut',)


@admin.register(ImportExtras)
class ImportAdmin(admin.ModelAdmin):
    list_display = ('nume_original', 'firma', 'cont', 'stare', 'nr_noi', 'nr_duplicate', 'creat_la')


admin.site.register(Potrivire)
admin.site.register(RegulaBanca)
