from django.contrib import admin

from .models import AnafCallLog, AnafOAuthApp, AnafToken, AnafTokenFirma, DocumentSPV


@admin.register(AnafOAuthApp)
class AnafOAuthAppAdmin(admin.ModelAdmin):
    list_display = ('nume', 'mediu', 'client_id', 'activ')


class TokenFirmaInline(admin.TabularInline):
    model = AnafTokenFirma
    extra = 0


@admin.register(AnafToken)
class AnafTokenAdmin(admin.ModelAdmin):
    list_display = ('serial_certificat', 'oauth_app', 'stare', 'access_expira_la', 'refresh_expira_la')
    exclude = ('access_token', 'refresh_token')   # secretele nu se afișează
    inlines = [TokenFirmaInline]


@admin.register(AnafCallLog)
class AnafCallLogAdmin(admin.ModelAdmin):
    list_display = ('creat_la', 'endpoint', 'cif', 'http_status', 'ok', 'durata_ms')
    list_filter = ('ok',)
    readonly_fields = [f.name for f in AnafCallLog._meta.fields]


@admin.register(DocumentSPV)
class DocumentSPVAdmin(admin.ModelAdmin):
    list_display = ('data_creare', 'firma', 'tip', 'numar_factura', 'furnizor_nume', 'valoare_totala', 'stare')
    list_filter = ('firma', 'tip', 'stare')
    search_fields = ('numar_factura', 'furnizor_nume', 'furnizor_cif', 'id_anaf')
    readonly_fields = [f.name for f in DocumentSPV._meta.fields]
