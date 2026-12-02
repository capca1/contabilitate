from django.contrib import admin

from .models import ActAditional, Contract, LinieContract


class LinieContractInline(admin.TabularInline):
    model = LinieContract
    extra = 1


class ActAditionalInline(admin.TabularInline):
    model = ActAditional
    extra = 0


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = ('numar', 'directie', 'partener_afisat', 'data_incheiere', 'data_sfarsit', 'stare', 'firma')
    list_filter = ('firma', 'directie', 'stare', 'periodicitate')
    search_fields = ('numar', 'partener_nume', 'partener_cif', 'obiect')
    inlines = [LinieContractInline, ActAditionalInline]
