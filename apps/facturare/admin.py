from django.contrib import admin

from .models import Client, Factura, LinieFactura, SerieFactura


@admin.register(SerieFactura)
class SerieAdmin(admin.ModelAdmin):
    list_display = ('firma', 'serie', 'urmatorul_numar', 'implicita')
    list_filter = ('firma',)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('denumire', 'cif', 'firma', 'tip')
    list_filter = ('firma', 'tip')
    search_fields = ('denumire', 'cif')


class LinieInline(admin.TabularInline):
    model = LinieFactura
    extra = 0


@admin.register(Factura)
class FacturaAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'firma', 'data_emitere', 'total', 'stare_anaf')
    list_filter = ('firma', 'stare_anaf', 'emisa')
    inlines = [LinieInline]
