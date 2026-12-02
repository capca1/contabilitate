from django.contrib import admin

from .models import (
    ContContabil,
    LinieNotaContabila,
    NotaContabila,
    PerioadaContabila,
    SoldInitial,
)


@admin.register(ContContabil)
class ContContabilAdmin(admin.ModelAdmin):
    list_display = ('cod', 'denumire', 'clasa', 'tip', 'firma', 'este_sistem', 'activ')
    list_filter = ('clasa', 'tip', 'este_sistem', 'firma')
    search_fields = ('cod', 'denumire')


@admin.register(SoldInitial)
class SoldInitialAdmin(admin.ModelAdmin):
    list_display = ('firma', 'data', 'cont', 'debit', 'credit')
    list_filter = ('firma', 'data')


class LinieNotaInline(admin.TabularInline):
    model = LinieNotaContabila
    extra = 1


@admin.register(NotaContabila)
class NotaContabilaAdmin(admin.ModelAdmin):
    list_display = ('numar', 'data', 'firma', 'tip', 'explicatie')
    list_filter = ('firma', 'tip')
    inlines = [LinieNotaInline]


@admin.register(PerioadaContabila)
class PerioadaContabilaAdmin(admin.ModelAdmin):
    list_display = ('firma', 'an', 'luna', 'inchisa', 'inchisa_la')
    list_filter = ('firma', 'inchisa')
