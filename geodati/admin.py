from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import Nazione
from .models import Regione
from .models import Provincia
from .models import Comune
from safedelete.admin import SafeDeleteAdmin, SafeDeleteAdminFilter, highlight_deleted

@admin.register(Nazione)
class NazioneAdmin(ModelAdmin,SafeDeleteAdmin):
    list_display = (highlight_deleted,'code', 'name', 'nmbr', 'code3',)  # Colonne da mostrare nella tabella di riepilogo
    list_display_links = ('code','name') # Campi cliccabili per entrare nella modifica
    list_filter = (SafeDeleteAdminFilter,'code','name',)
    search_fields = ('code', 'name','nmbr','code3') # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 11 # Paginazione automatica a 25 elementi per pagina
    fields = ['code', 'name', 'nmbr','code3',]


@admin.register(Regione)
class RegioneAdmin(ModelAdmin,SafeDeleteAdmin):
    list_display = (highlight_deleted,'sigla', 'nome',)
    list_display_links = ('sigla', 'nome')
    search_fields = ('sigla', 'nome',)
    list_filter = (SafeDeleteAdminFilter,'sigla','nome',)
    list_per_page = 11
    fields = ['sigla', 'nome',]


@admin.register(Provincia)
class ProvinciaAdmin(ModelAdmin,SafeDeleteAdmin):
    list_display = ('sigla', 'nome','regione',highlight_deleted,)
    list_display_links = ('sigla', 'nome')
    search_fields = ('sigla', 'nome','regione__nome')
    list_filter = ('regione',SafeDeleteAdminFilter)
    list_per_page = 11
    fields = ['sigla', 'nome', 'regione','codice_istat',]

@admin.register(Comune)
class ComuneAdmin(ModelAdmin,SafeDeleteAdmin):
    list_display = ('denominazione', 'provincia','zona','codice_istat',highlight_deleted,)
    list_display_links = (['denominazione'])
    search_fields = ('denominazione','provincia__nome','zona','codice_istat',)
    list_filter = ('provincia',SafeDeleteAdminFilter)
    list_per_page = 11
    fields = ['denominazione', 'provincia','zona','codice_istat',]

