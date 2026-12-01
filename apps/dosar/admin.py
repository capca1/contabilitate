from django.contrib import admin

from .models import DocumentContabil, Justificare, Recurenta, TrimitereDosar


@admin.register(DocumentContabil)
class DocumentContabilAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'firma', 'luna', 'tip', 'partener', 'suma')
    list_filter = ('firma', 'tip', 'luna')
    search_fields = ('nume_original', 'partener', 'descriere')


admin.site.register(Recurenta)
admin.site.register(Justificare)


@admin.register(TrimitereDosar)
class TrimitereDosarAdmin(admin.ModelAdmin):
    list_display = ('trimis_la', 'firma', 'luna', 'catre', 'nr_fisiere', 'nr_lipsuri', 'ok')
    readonly_fields = [f.name for f in TrimitereDosar._meta.fields]
