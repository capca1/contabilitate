from django.contrib import admin

from .models import (
    AnafCallLog,
    AnafOAuthApp,
    AnafToken,
    AnafTokenFirma,
    CerereSPVFiscal,
    DocumentSPV,
    MesajSPVFiscal,
    TokenAgentSPV,
)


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


@admin.register(TokenAgentSPV)
class TokenAgentSPVAdmin(admin.ModelAdmin):
    list_display = ('user', 'nume', 'activ', 'ultima_activitate', 'creat_la')
    exclude = ('token',)


@admin.register(CerereSPVFiscal)
class CerereSPVFiscalAdmin(admin.ModelAdmin):
    list_display = ('firma', 'tip', 'stare', 'id_solicitare', 'creat_la')
    list_filter = ('firma', 'stare', 'tip')


@admin.register(MesajSPVFiscal)
class MesajSPVFiscalAdmin(admin.ModelAdmin):
    list_display = ('firma', 'id_mesaj', 'tip', 'data_creare', 'nume_fisier')
    list_filter = ('firma', 'tip')
    search_fields = ('id_mesaj', 'id_solicitare', 'detalii', 'nume_fisier')
