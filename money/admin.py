from django.contrib import admin,messages
from unfold.admin import ModelAdmin,TabularInline
from .models import (Categoria, Soggetto, TipoConto, TabellinaMoney, Mese, Conto, Movimento,
                      Trasferimento, CategoriaMovimento)
from .forms import MovimentoForm,TrasferimentoForm,CategoriaMovimentoInlineForm,CategoriaMovimentoInLineFormSet
from safedelete.admin import SafeDeleteAdminFilter, highlight_deleted
from django.urls import reverse
from django.utils.html import format_html
from unfold.decorators import action as unfold_action
from django.apps import apps
from django import forms
from core.admin import BaseTabellaAdmin,BaseArchivioAdmin
from django.utils.safestring import mark_safe
from django.http import HttpResponse,HttpResponseRedirect
from decimal import Decimal
from django.db import models
from django.utils.http import urlencode
from django.forms import Textarea
from django.forms import DateInput
from django.db.models import Q, Sum, OuterRef, Exists
from django.utils import timezone
from datetime import timedelta
from django.urls import path,reverse_lazy
from django.template.loader import render_to_string
import json
from django.forms.models import BaseInlineFormSet
from treebeard.forms import MoveNodeForm, movenodeform_factory
from unfold.decorators import display as  unfold_display
from treebeard.admin import TreeAdmin
from unfold.datasets import BaseDataset
from django.shortcuts import redirect

class StatoContoFilter(admin.SimpleListFilter):
    title = 'Stato del conto'
    parameter_name = 'stato'  # Questo sarà il parametro nell'URL (es: ?stato=attivi)

    def choices(self, changelist):
        # Questo serve per rimuovere la voce di default di Django "Tutti"
        # che creava il bug del loop
        for lookup, title in self.lookup_choices:
            yield {
                'selected': self.value() == lookup or (self.value() is None and lookup == 'attivi'),
                'query_string': changelist.get_query_string({self.parameter_name: lookup}, []),
                'display': title,}

    def lookups(self, request, model_admin):
        # Definiamo le opzioni cliccabili nei filtri dell'interfaccia
        return (('attivi', 'Attivi'),('chiusi', 'Chiusi'),('tutti', 'Tutti'),)

    def queryset(self, request, queryset):
        # Se l'utente clicca su "Attivi", mostriamo i conti NON chiusi (chiuso=False)
        if self.value() == 'attivi' or self.value() is None:
            return queryset.filter(chiuso=False)
        # Se l'utente clicca su "Chiusi", mostriamo i conti chiusi (chiuso=True)
        if self.value() == 'chiusi':
            return queryset.filter(chiuso=True)
        if self.value() == 'tutti':
            return queryset
        # Se l'utente clicca su "Tutti" (o non seleziona nulla), restituiamo l'intera lista
        return queryset

class TornaA_ServizioMixin:
    actions_list = ["action_torna_a_servizio"]
    @unfold_action(description="Torna alle Tabelle di Servizio")
    def action_torna_a_servizio(self, request):
        url = reverse("admin:money_tabellinamoney_changelist")
        return HttpResponseRedirect(url)

#class UltimoNodoFilter(admin.SimpleListFilter):
#    """Filtro per isolare istantaneamente gli ultimi nodi (foglie)."""
#    title = 'Livello Nodo'
#    parameter_name = 'tipo_nodo'
#
#    def lookups(self, request, model_admin):
#        return (('ultimo', 'Solo Ultimi Nodi (Foglie)'),('padre', 'Solo Nodi con Figli'),)
#
#    def queryset(self, request, queryset):
#        if self.value() == 'ultimo':
#            return queryset.filter(children__isnull=True)
#        if self.value() == 'padre':
#            return queryset.filter(children__isnull=False).distinct()
#        return queryset

@admin.register(Soggetto)
class SoggettoAdmin(BaseArchivioAdmin):
    list_display = ('denominazione', 'anagrafica', 'categoria_abituale',highlight_deleted)  # Colonne da mostrare nella tabella di riepilogo
    list_display_links = ('denominazione',) # Campi cliccabili per entrare nella modifica
    list_filter = (SafeDeleteAdminFilter,'denominazione',)
    search_fields = ('denominazione',) # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 16 # Paginazione automatica a 25 elementi per pagina
    fields = ['denominazione', 'anagrafica', 'categoria_abituale',]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "categoria_abituale":
            qs = Categoria.objects.filter(attiva=True, numchild=0).order_by("path")
            return CategoriaFogliaChoiceField(
                queryset=qs,
                required=not db_field.blank,
                label=db_field.verbose_name,
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

class CategoriaFogliaChoiceField(forms.ModelChoiceField):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Costruisce una mappa {path: descrizione} con UNA SOLA query su tutto l'albero
        tutte = dict(Categoria.objects.values_list("path", "descrizione"))
        steplen = Categoria.steplen  # Di solito 4 in treebeard
        self.percorsi_cache = {}
        for path, desc in tutte.items():
            # Ricostruisce i prefissi del path (es. '0001', '00010002', '000100020003')
            pezzi = [tutte[path[:i]] for i in range(steplen, len(path) + 1, steplen) if path[:i] in tutte]
            self.percorsi_cache[path] = "/".join(filter(None, pezzi))

    def label_from_instance(self, obj):
        # Restituisce il percorso ereditato nella tendina (es. "Spesa / Ristr. Santa Lucia / Idraulico")
        return self.percorsi_cache.get(obj.path, obj.descrizione)

@admin.register(Categoria)
class CategoriaAdmin(ModelAdmin):
    # Form nativo di Treebeard per scegliere posizione e genitore
    form = movenodeform_factory(Categoria)
    ordering = ["path"]
    list_per_page = 20
    get_form = TreeAdmin.get_form
    list_display = [
        "albero_categoria",
        "descrizione",
        "badge_rendiconto",
        "badge_stato",
        "gruppo_rendiconto",
    ]
    list_display_links = ["albero_categoria"]
    list_filter = ["rendiconto", "attiva", "gruppo_rendiconto"]
    search_fields = ["descrizione", "old_id"]
    readonly_fields = ["old_id", "ins_user", "ins_ts", "mod_ts", "del_ts"]
    actions = ["ripristina_selezionati"]

    @admin.action(description="Ripristina categorie selezionate (e sottocategorie)",) # Icona Material Symbols in Unfold)
    def ripristina_selezionati(self, request, queryset):
        count = 0
        for obj in queryset:
            # Usa il metodo del modello che riattiva sia i discendenti che gli eventuali padri
            obj.undelete(riattiva_antenati=True)
            count += 1

        self.message_user(
            request,
            f"Ripristinate {count} categorie selezionate (incluse sottocategorie e cartelle padre).",
            level=messages.SUCCESS,
        )

    # Organizzazione pulita dei campi nella scheda di modifica di Unfold
    def get_fieldsets(self, request, obj=None):
        return (
            ("Voce e Gerarchia",
                {"fields": (
                        "descrizione",
                        "ordine",
                        "treebeard_position",  # <-- Rimessi qui per farli disegnare da Unfold
                        "treebeard_ref_node",),},),
            ("Dati Contabili e Rendiconto",
                {"fields": (
                        ("rendiconto", "attiva"),
                        ("gruppo_rendiconto", "riclass_id"),),},),
            ("Metadati e Storico",
                {"classes": ["collapse"],
                    "fields": (
                        "old_id",
                        ("ins_user", "ins_ts"),
                        ("mod_ts", "del_ts"),),},),)

    def get_form(self, request, obj=None, change=False, **kwargs):
        # Evita che Django 6 cerchi _position e _ref_node_id tra i campi del DB
        if "fields" in kwargs and kwargs["fields"] is not None:
            kwargs["fields"] = [f for f in kwargs["fields"] if f not in ("_position", "_ref_node_id")]
        return super().get_form(request, obj, change=change, **kwargs)

    @unfold_display(description="Categoria / Gerarchia")
    def albero_categoria(self, obj):
        # Usa mark_safe per le entità HTML fisse, oppure padding-left dinamico
        indent = mark_safe("&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;" * (obj.depth - 1))
        is_folder = obj.numchild > 0
        icon = "folder" if is_folder else "receipt_long"
        weight = "font-semibold" if is_folder else "font-normal"
        return format_html(
            '<span class="inline-flex items-center gap-1.5 {}">'
            '{}<span class="material-symbols-outlined text-base text-gray-400">{}</span> {}'
            "</span>",
            weight,indent,icon,obj.descrizione,)

    @unfold_display(
        description="Rendiconto",
        label={"Incluso": "success","Escluso": "warning",},)

    def badge_rendiconto(self, obj):
        return "Incluso" if obj.rendiconto else "Escluso"

    @unfold_display(description="Stato",label={"Attiva": "info",},)
    def badge_stato(self, obj):
        return "Attiva" if obj.attiva else "Non attiva"

@admin.register(TipoConto)
class TipoContoAdmin(TornaA_ServizioMixin,BaseTabellaAdmin):
    list_display = ('_','codice','descrizione','disponibilita',highlight_deleted)  # Colonne da mostrare nella tabella di riepilogo
    list_filter = (SafeDeleteAdminFilter,)
    list_display_links = None
    search_fields = ('codice','descrizione',)  # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 11  # Paginazione automatica a 25 elementi per pagina
    list_editable = ('codice', 'descrizione',)
    actions_list = ['action_torna_a_servizio']

    @admin.display(description='')
    def _(self, obj):
        # Mostra una cartella, una matita o una freccia per l'eventuale dettaglio
        return mark_safe('✏️')

#class EstrattoContoDinamicoInline(TabularInline):
#    # Usiamo un metodo personalizzato 'link_modifica_contestuale' al posto del campo data standard
#    model = Movimento
#    fields = ('link_modifica_contestuale', 'tipo', 'visualizza_impatto', 'visualizza_saldo_progressivo', 'note')
#    readonly_fields = fields
#    extra = 0
#    can_delete = False
#    verbose_name_plural = "📊 Estratto Conto (Filtro Settimana Attiva)"
#
#
#    def get_queryset(self, request):
#        """Intercetta i filtri data passati nell'URL GET, altrimenti applica la settimana corrente"""
#        conto_id = self.instance.pk
#        if not conto_id:
#            return Movimento.objects.none()
#
#        # Leggiamo eventuali filtri custom passati via GET (es: ?dal=2026-03-01&al=2026-03-07)
#        data_inizio_str = request.GET.get('dal')
#        data_fine_str = request.GET.get('al')
#
#        try:
#            if data_inizio_str and data_fine_str:
#                data_inizio = datetime.strptime(data_inizio_str, "%Y-%m-%d").date()
#                data_fine = datetime.strptime(data_fine_str, "%Y-%m-%d").date()
#            else:
#                data_inizio, data_fine = self.instance.get_date_settimana_corrente()
#        except ValueError:
#            data_inizio, data_fine = self.instance.get_date_settimana_corrente()
#
#        return self.instance.ottieni_estratto_conto(data_inizio, data_fine)
#
#    def link_modifica_contestuale(self, obj):
#        """Genera il link di reindirizzamento intelligente alla form corretta"""
#        if obj.tipo == 'T':
#            # Porta alla form del Proxy Model Trasferimento
#            url = reverse('admin:money_trasferimento_change', args=[obj.pk])
#        else:
#            # Porta alla form del Movimento ordinario
#            url = reverse('admin:money_movimento_change', args=[obj.pk])
#
#        data_str = obj.data.strftime("%d/%m/%Y") if obj.data else "Senza Data"
#        return mark_safe(f'<a href="{url}" class="text-primary-600 font-semibold hover:underline">{data_str} 📝</a>')
#
#    link_modifica_contestuale.short_description = "Data Movimento (Clicca per modificare)"
#
#    def visualizza_impatto(self, obj):
#        valore = getattr(obj, 'impatto', Decimal('0.00'))
#        colore = "text-green-600 font-bold" if valore >= 0 else "text-red-600 font-bold"
#        segno = "+" if valore >= 0 else ""
#        return mark_safe(f'<span class="{colore}">{segno}€ {valore:,.2f}</span>')
#
#    visualizza_impatto.short_description = "Importo"
#
#    def visualizza_saldo_progressivo(self, obj):
#        valore = getattr(obj, 'saldo_progressivo', Decimal('0.00'))
#        return f"€ {valore:,.2f}"
#
#    visualizza_saldo_progressivo.short_description = "Saldo Progressivo"
#
#class DistintaAccorpamentoInline(TabularInline):
#    model = DistintaAccorpamento
#    list_display = ('data', 'nome', highlight_deleted)  # Colonne da mostrare nella tabella di riepilogo
#    list_display_links = ('data','nome')


class MovimentoFlessibileFormSet(BaseInlineFormSet):
    def __init__(self, *args, **kwargs):
        # 1. Definiamo i parametri esatti accettati dal BaseInlineFormSet nativo di Django
        django_allowed_keys = {
            'data', 'files', 'auto_id', 'prefix', 'queryset',
            'initial', 'error_class', 'form_kwargs', 'instance', 'save_as_new'}
        # 2. Salviamo i parametri di Unfold se servissero (es. request o per_page)
        self.request = kwargs.get('request', None)
        self.per_page = kwargs.get('per_page', None)
        # 3. Filtriamo kwargs tenendo SOLO le chiavi native supportate da Django
        clean_kwargs = {k: v for k, v in kwargs.items() if k in django_allowed_keys}
        # 4. Passiamo al costruttore di Django solo i parametri puliti
        super().__init__(*args, **clean_kwargs)

    def get_queryset(self):
        # Se il queryset è già stato calcolato, lo restituiamo subito
        if hasattr(self, '_queryset'):
            return self._queryset
        # Recuperiamo l'ID del conto padre direttamente dall'oggetto istanziato nell'admin
        conto_id = self.instance.pk if self.instance else None
        if conto_id:
            limite_temporale = timezone.now() - timedelta(days=45)
            # Generiamo la query SQL super ottimizzata con l'OR
            self._queryset = (MovimentoInlineProxy.objects.filter(
                Q(conto_id=conto_id) | Q(conto_destinazione_id=conto_id)
            ).filter(data__gte=limite_temporale ).select_related('conto','conto_destinazione'
            ).order_by('-contatore'))
        else:
            self._queryset = MovimentoInlineProxy.objects.none()
        return self._queryset

    def clean(self):
        # 1. Lasciamo che Django esegua la validazione standard...
        super().clean()

        # 2. ...e poi cancelliamo forzatamente TUTTI gli errori generati dalle righe dell'Inline.
        # Questo pulisce gli errori a livello di singolo modulo (campo per campo)
        for form in self.forms:
            form._errors = {}  # Svuota il dizionario degli errori privati del form
                # Svuota anche gli errori globali del formset
        self._non_form_errors = self.error_class()

    def is_valid(self):
        # Forza il FormSet a rispondere sempre True (valido) a Django Admin
        # Questo impedisce alla view dell'admin di bloccare il salvataggio
        super().is_valid()  # Eseguiamo comunque per popolare i dati interni
        return True

    def save(self, commit=True):
        # Inizializza forzatamente tutte le proprietà richieste dal sistema di LogEntry dell'admin
        self.new_objects = []
        self.changed_objects = []
        self.deleted_objects = []
        # Restituiamo una lista vuota per dire a Django che non c'è nulla da salvare sul DB per questa inline
        return []

    def save_existing_objects(self, commit=True):
        # Impedisce a Django Admin di provare ad aggiornare i movimenti da qui
        if not hasattr(self, 'changed_objects'):
            self.changed_objects = []
        return self.changed_objects

    def save_new_objects(self, commit=True):
        # Impedisce a Django Admin di provare a creare nuovi movimenti da qui
        if not hasattr(self, 'new_objects'):
            self.new_objects = []
        return self.new_objects

class MovimentoInline(TabularInline):
    model = Movimento
    extra = 0
    max_num = 0
    can_delete = False  # Evita la cancellazione rapida nella tabella
    show_change_link = True
    #formset = MovimentoFlessibileFormSet
    #template = "admin/money/inline_custom.html"
    fields = ('data', 'tipo_visibile', 'dettaglio_destinazione', 'importo_allineato', 'soggetto','note', 'saldo_progressivo','link_modifica')
    readonly_fields = ('data', 'tipo_visibile', 'dettaglio_destinazione','importo_allineato', 'soggetto','note', 'saldo_progressivo','link_modifica')
    fk_name = 'conto'
    per_page = 10
    djangoql_completion = True
    verbose_name = "Movimento"
    verbose_name_plural = "Lista Movimenti del Conto negli ultimi 45 giorni"
    ordering = ("-data",)
    #_parent_obj = None


    @admin.display(description="Saldo Progressivo")
    def saldo_progressivo(self, obj):
        #if not obj or not obj.pk:
        #    return "-"  # Per i nuovi movimenti non ancora
        saldo = obj.saldoalmovimento
        # Determina il colore (blu se positivo/zero, rosso se negativo)
        colore = "green" if saldo >= 0 else "red"
        # Formatta il numero come valuta
        saldo_formattato = f"{saldo:,.2f} € "
        # Restituisce l'HTML sicuro: allineamento a destra e colore dinamico
        return format_html(
            '<div style="text-align: right; color: {}; font-weight: 500;">{}</div>',
            colore,
            saldo_formattato
        )

        # Calcola la somma cumulativa degli importi
        saldo = movimenti_precedenti.aggregate(totale=Sum("importo"))["totale"]

        return f"€ {saldo:,.2f}" if saldo is not None else "€ 0.00"

    def importo_allineato(self, obj):
        """Prende il saldo matematico e lo formatta come valuta, allineato a destra e colorato"""
        importo = obj.importo
        if not importo:
            importo = Decimal('0.00')
        else:
            #print('contoorig', obj.tipo_movimento,'destinazione', obj.conto_destinazione)
            if obj.tipo=='T'and obj.conto_destinazione_id==obj.conto_id:
                importo = importo
            else:
                importo = importo * obj.segno
        # Determina il colore (blu se positivo/zero, rosso se negativo)
        colore = "green" if importo >= 0 else "red"
        # Formatta il numero come valuta
        importo_allineato = f"{importo:,.2f} €"
        # Restituisce l'HTML sicuro: allineamento a destra e colore dinamico
        css_override = (
            '<style>'
            '  .field-importo_allineato, .field-importo_allineato * {'
            '      text-align: right !important;'
            '      justify-content: flex-end !important;'
            '  }'
            '</style>'
        )

        return format_html(
            '{}<span style="color: {}; font-weight: 500;">{}</span>',
            mark_safe(css_override),
            colore,
            importo_allineato
        )
    importo_allineato.short_description = "Importo"

    def tipo_visibile(self, obj):
        return obj.get_tipo_display()
    tipo_visibile.short_description = "Tipo"

    def dettaglio_destinazione(self, obj):
        if obj.tipo != 'T':
            return ''
        if obj.conto_id ==obj.conto_destinazione_id:
            dati_reali = Movimento.objects.filter(pk=obj.pk).values('conto_id', 'conto_destinazione_id').first()
            conto_provenienza = Conto.objects.filter(pk= dati_reali['conto_id']).first()
            return conto_provenienza.denominazione
        else:
            return f"{obj.conto_destinazione.denominazione}" if obj.conto_destinazione else "-"
    dettaglio_destinazione.short_description = "Dettagli Giroconto"

    def link_modifica(self, obj):
        if not obj.pk:
            return ""
        # 1. CONTROLLO MESE CHIUSO
        if obj.mese_id and obj.mese.chiuso:
            return mark_safe(
                '<span class="text-gray-400 cursor-not-allowed" title="Mese chiuso: modifica disabilitata">'
                'Modifica ↗''</span>')
        # Troviamo l'ID del conto corrente direttamente dal record del movimento.
        # Se il movimento ha un conto_id valorizzato, usiamo quello.
        # Se è un trasferimento ricevuto, usiamo il conto_destinazione_id.
        conto_id = obj.conto_id if obj.conto_id else obj.conto_destinazione_id
        # Selezioniamo l'URL dell'admin corretto (Movimento o Trasferimento Proxy)
        if obj.tipo == 'T':
            url = reverse('admin:money_trasferimento_change', args=[obj.pk])
        else:
            url = reverse('admin:money_movimento_change', args=[obj.pk])
        # Appendiamo in modo sicuro il parametro per il ritorno
        if conto_id:
            url += f"?conto={conto_id}"
        return mark_safe(
            f'<a href="{url}" class="text-primary-600 font-semibold underline">'
            f'Modifica ↗'f'</a>')
    link_modifica.short_description = "Azione"


class CategoriaMovimentoInline(TabularInline):
    model = CategoriaMovimento#
    #form = CategoriaMovimentoInlineForm
    #formset = CategoriaMovimentoInLineFormSet
    extra = 1 # Numero di righe vuote da mostrare per il caricamento rapido
    fields = ["categoria", "importo", "note"]
    formfield_overrides = {
        # Modifica il widget per TUTTI i TextField di questo modello
        models.TextField: {
            "widget": Textarea(attrs={"rows": 2,
                 "class": "w-full rounded-md border-gray-300 shadow-sm focus:border-primary-500 focus:ring-primary-500 text-sm dark:bg-gray-900 dark:border-gray-700"})},}

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "aggiungi-riga-categorie/",
                self.admin_site.admin_view(self.aggiungi_riga_categoria_view),
                name="aggiungi_riga_categoria",
            ),
        ]
        return custom_urls + urls

    def aggiungi_riga_categoria_view(self, request):
        soggetto_id = request.POST.get("soggetto", None)

        # 1. Recuperiamo la categoria abituale se esiste
        categoria_abituale = None
        if soggetto_id:
            try:
                soggetto = Soggetto.objects.get(pk=soggetto_id)
                categoria_abituale = soggetto.categoria_abituale
            except Soggetto.DoesNotExist:
                pass

        # 2. Recuperiamo l'indice attuale.
        # ATTENZIONE: Controlla nel sorgente HTML se il prefisso corretto è 'categoriamovimento_set' o 'categoria_movimento_set'
        prefisso = "categoriamovimento_set"
        totale_forms_chiave = f"{prefisso}-TOTAL_FORMS"

        corrente_indice = int(request.POST.get(totale_forms_chiave, 0))
        nuovo_indice = corrente_indice + 1  # Questo sarà il nuovo TOTAL_FORMS

        # 3. Generiamo l'HTML della singola riga usando l'indice CORRENTE (visto che parte da 0)
        context = {
            "index": corrente_indice,
            "valore_precompilato": categoria_abituale,
            "prefisso": prefisso,  # Passalo al template per rendere i nomi dei campi dinamici
        }
        html_riga = render_to_string("admin/mie_custom_righe/singola_riga.html", context, request=request)

        response = HttpResponse(html_riga)

        # 4. Usiamo HX-Trigger per dire a HTMX di aggiornare il valore di TOTAL_FORMS nel DOM
        response["HX-Trigger"] = json.dumps({
            "aggiornaContatoreFormset": {
                "chiave": totale_forms_chiave,
                "nuovoTotale": nuovo_indice
            }
        })

        return response

@admin.register(Movimento)
class MovimentoAdmin(BaseArchivioAdmin):

    list_display = ('data', 'tipo', 'conto', 'importo')
    list_filter = ('tipo', 'conto', 'data')
    search_fields = ('note',)
    fields = ('conto','tipo', 'data', 'importo','soggetto', 'note')
    autocomplete_fields = ('soggetto',)
    show_back_button = False
    change_form_show_cancel_button = True
    form = MovimentoForm
    inlines = [CategoriaMovimentoInline]
    formfield_overrides = {
        # Modifica il widget per TUTTI i TextField di questo modello
        models.TextField: {
            "widget": Textarea(attrs={"rows": 3,
            "class": "w-full rounded-md border-gray-300 shadow-sm focus:border-primary-500 focus:ring-primary-500 text-sm dark:bg-gray-900 dark:border-gray-700"})},
        models.DateField: {
            "widget": DateInput(attrs={"type": "date","class": "vDateField", })},}

    class Media:
        js = ('https://unpkg.com',)
        js = ('js/movimenti_admin.js',)

    def get_queryset(self, request):
        """Nasconde i trasferimenti da questa lista ordinaria"""
        return super().get_queryset(request).exclude(tipo='T')
#
    def get_changeform_initial_data(self, request):
        """ Cattura i parametri GET dall'URL (?conto=...) e li imposta come valori iniziali """
        initial = super().get_changeform_initial_data(request)
        # Se 'conto' è presente nei parametri URL dell'aggiunta, lo passiamo al form
        if "conto" in request.GET:
            initial["conto"] = request.GET.get("conto")
        return initial

    def get_readonly_fields(self, request, obj=None):
        # Partiamo da una lista vuota o dai tuoi campi globali in sola lettura
        readonly_fields = []
        # Se 'obj' ESISTE (siamo in fase di MODIFICA)
        if obj is not None:
            # Blocchiamo sia il conto che gli altri campi desiderati
            return ["conto", "tipo",'data']
        # Se 'obj' è None (siamo in fase di CREAZIONE), non passiamo "conto" qui
        return readonly_fields

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        """Rimuove l'opzione 'Trasferimento' dal menu a tendina"""
        if db_field.name == "tipo":kwargs['choices'] = [('P', 'PAGAMENTO'),('I', 'INCASSO'),]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def add_view(self, request, form_url="", extra_context=None):
        extra_context = extra_context or {}
        extra_context["show_back_button"] = False
        return super().add_view(request, form_url, extra_context=extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        extra_context = extra_context or {}
        extra_context["show_back_button"] = False
        print ('nella change view',form_url,object_id)
        return super().change_view(request, object_id, form_url, extra_context=extra_context)

    # --- FUNZIONE DI UTILITÀ PER TROVARE L'URL DEL CONTO ---
    def get_conto_back_url(self, request, obj=None):
        """Calcola l'URL del conto sia in fase di add (da GET) che di change (da oggetto)"""
        # Se siamo in modifica e l'oggetto ha un conto
        if obj and hasattr(obj, 'conto') and obj.conto:
            return reverse("admin:money_conto_change", args=[obj.conto.pk])
        # Se siamo in inserimento, cerchiamo il parametro ?conto= nell'URL
        conto_id = request.GET.get("conto")
        if conto_id:
            return reverse("admin:money_conto_change", args=[conto_id])
        # Fallback se non si trova nulla
        return reverse("admin:money_movimento_changelist")

        # 2. SE TI LIMITI A GUARDARE O PREMI ANNULLA:
        # Django rimanda l'utente all'URL della lista. Intercettiamo quella vista per rispedirlo al conto corretto.

    def get_preserved_filters(self, request):
        """Memorizza l'ID del conto nei filtri interni per passarlo al pulsante Annulla"""
        conto_id = request.GET.get('conto')
        if conto_id:
            return urlencode({'_changelist_filters': f"conto={conto_id}"})
        return super().get_preserved_filters(request)

    def changelist_view(self, request, extra_context=None):
        conto_id = request.GET.get('conto')
        print ('changelist_view',conto_id,extra_context)
        print (request.path)
        if conto_id:
            return HttpResponseRedirect(reverse('admin:money_conto_change', args=[conto_id]))
        return super().changelist_view(request, extra_context)

    def response_add(self, request, obj, post_url_continue=None):
        conto_id = request.GET.get('conto') or getattr(obj, 'conto_id', None)
        if conto_id:
            return HttpResponseRedirect(reverse('admin:money_conto_change', args=[conto_id]))
        return super().response_add(request, obj, post_url_continue)

    def response_change(self, request, obj):
        if getattr(obj, 'conto_id', None):
            return HttpResponseRedirect(reverse('admin:money_conto_change', args=[obj.conto_id]))
        return super().response_change(request, obj)

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'get-inline-categoria/',
                self.admin_site.admin_view(self.get_inline_categoria_view),
                name='movimento_get_inline_categoria'
            ),
        ]
        # Gli URL custom devono stare in testa per avere la precedenza
        return custom_urls + urls

    def get_inline_categoria_view(self, request):
        soggetto_id = request.GET.get('soggetto_id')
        importo_testata = request.GET.get('importo', '')

        if not soggetto_id:
            return HttpResponse("")

        try:
            soggetto = Soggetto.objects.get(pk=soggetto_id)
            categoria_abituale = soggetto.categoria_abituale
        except Soggetto.DoesNotExist:
            return HttpResponse("")

        # Rigeneriamo il queryset delle categorie foglia per l'inline (la stessa logica dell'admin)
        qs = Categoria.objects.filter(id=categoria_abituale.id)
        categorie_ordinate = sorted(list(qs), key=lambda x: x.descrizione)
        print (categorie_ordinate)
        # Determina gli attributi reali della prima select dell'inline recuperati dinamicamente nei passaggi precedenti
        # Modifica i prefissi se differiscono da categoriamovimento_set
        html_select = ('<select name="categoriamovimento_set-0-categoria" '
                       'id="id_categoriamovimento_set-0-categoria" '
                        'class="appearance-none w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-primary-500 focus:outline-none focus:ring-primary-500 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-100">')
        html_select += '<option value="">---------</option>'

        for cat in categorie_ordinate:
            is_selected = 'selected' if categoria_abituale and cat.id == categoria_abituale.id else ''
            html_select += f'<option value="{cat.id}" {is_selected}>{cat.percorso_completo()}</option>'
        html_select += '</select>'

        # TRUCCO HTMX: Se c'è una categoria abituale, compiliamo in modo asincrono anche l'importo della riga inline (OOB Swap)
        html_importo_oob = ''
        if categoria_abituale and importo_testata:
            html_importo_oob = f"""
            <input type="number" 
                   name="categoriamovimento_set-0-importo" 
                   id="id_categoriamovimento_set-0-importo" 
                   value="{importo_testata}" 
                   step="0.01" 
                   hx-swap-oob="true">
            """

        return HttpResponse(html_select + html_importo_oob)

@admin.register(Trasferimento)
class TrasferimentoAdmin(BaseArchivioAdmin):
    #list_display = ('data', 'conto', 'conto_destinazione', 'importo')
    list_filter = ('conto_da', 'conto_a', 'data')
    search_fields = ('note',)
    show_back_button = False
    change_form_show_cancel_button = True
    #form = TrasferimentoForm
    # Mostriamo i campi perfetti per un giroconto. Il campo "tipo" non serve
    # perché lo forzeremo noi a TRASFERIMENTO nel backend.˙
    fields = ('conto_da','tipo','data', 'conto_a', 'importo', 'note')
    #formfield_overrides = {
    #    # Modifica il widget per TUTTI i TextField di questo modello
    #    models.TextField: {
    #        "widget": Textarea(attrs={"rows": 3,
    #        "class": "w-full rounded-md border-gray-300 shadow-sm focus:border-primary-500 focus:ring-primary-500 text-sm dark:bg-gray-900 dark:border-gray-700"})},
    #    models.DateField: {
    #        "widget": DateInput(attrs={"type": "date","class": "vDateField", })},}

    #def get_queryset(self, request):
    #    """Mostra SOLO i trasferimenti in questa lista"""
    #    qs = super().get_queryset(request)
    #    return qs.filter(tipo='T')

    #def get_changeform_initial_data(self, request):
    #    """ Cattura i parametri GET dall'URL (?conto=...) e li imposta come valori iniziali """
    #    initial = super().get_changeform_initial_data(request)
    #    # Se 'conto' è presente nei parametri URL dell'aggiunta, lo passiamo al form
    #    if "conto" in request.GET:
    #        initial["conto"] = request.GET.get("conto")
    #        print ('initial',initial["conto"])
    #    return initial

    #def changelist_view(self, request, extra_context=None):
    #    conto_id = request.GET.get('conto')
    #    print ('changelist_view',conto_id,extra_context)
    #    print (request.path)
    #    if conto_id:
    #        return HttpResponseRedirect(reverse('admin:money_conto_change', args=[conto_id]))
    #    return super().changelist_view(request, extra_context)


    #def formfield_for_choice_field(self, db_field, request, **kwargs):
    #    """Rimuove l'opzione 'Trasferimento' dal menu a tendina"""
    #    if db_field.name == "tipo":kwargs['choices'] = [('T', 'TRASFERIMENTO')]
    #    return super().formfield_for_choice_field(db_field, request, **kwargs)
#
    #def get_readonly_fields(self, request, obj=None):
    #    # Partiamo da una lista vuota o dai tuoi campi globali in sola lettura
    #    readonly_fields = []
    #    print ('passo dall get_readonly_fields',obj)
    #    # Se 'obj' ESISTE (siamo in fase di MODIFICA)
    #    if obj is not None:
    #        # Blocchiamo sia il conto che gli altri campi desiderati
    #        return ["conto", "tipo",'data']
    #    # Se 'obj' è None (siamo in fase di CREAZIONE), non passiamo "conto" qui
    #    return readonly_fields

    #def add_view(self, request, form_url="", extra_context=None):
    #    print('passo add_view',extra_context)
    #    extra_context = extra_context or {}
    #    extra_context["show_back_button"] = False
    #    return super().add_view(request, form_url, extra_context=extra_context)

    #def change_view(self, request, object_id, form_url="", extra_context=None):
    #    print('passo change_view')
    #    extra_context = extra_context or {}
    #    extra_context["show_back_button"] = False
    #    return super().change_view(request, object_id, form_url, extra_context=extra_context)

    # --- FUNZIONE DI UTILITÀ PER TROVARE L'URL DEL CONTO ---
    #def get_conto_back_url(self, request, obj=None):
    #    """Calcola l'URL del conto sia in fase di add (da GET) che di change (da oggetto)"""
    #    # Se siamo in modifica e l'oggetto ha un conto
    #    if obj and hasattr(obj, 'conto') and obj.conto:
    #        return reverse("admin:money_conto_change", args=[obj.conto.pk])
    #    # Se siamo in inserimento, cerchiamo il parametro ?conto= nell'URL
    #    conto_id = request.GET.get("conto")
    #    if conto_id:
    #        return reverse("admin:money_conto_change", args=[conto_id])
    #    # Fallback se non si trova nulla
    #    return reverse("admin:money_movimento_changelist")

    #def get_preserved_filters(self, request):
    #    """Memorizza l'ID del conto nei filtri interni per passarlo al pulsante Annulla"""
    #    conto_id = request.GET.get('conto')
    #    if conto_id:
    #        return urlencode({'_changelist_filters': f"conto={conto_id}"})
    #    return super().get_preserved_filters(request)

    #def changelist_view(self, request, extra_context=None):
    #    conto_id = request.GET.get('conto')
    #    print ('changelist_view',conto_id,extra_context)
    #    print (request.path)
    #    if conto_id:
    #        return HttpResponseRedirect(reverse('admin:money_conto_change', args=[conto_id]))
    #    return super().changelist_view(request, extra_context)
#

    #def response_add(self, request, obj, post_url_continue=None):
    #    """Reindirizza al conto dopo la CREAZIONE di un trasferimento"""
    #    conto_id = request.GET.get('conto') or getattr(obj, 'conto_id', None)
    #    if conto_id:
    #        return HttpResponseRedirect(reverse('admin:money_conto_change', args=[conto_id]))
    #    return super().response_add(request, obj, post_url_continue)
#
    #def response_change(self, request, obj):
    #    """Reindirizza al conto dopo la MODIFICA di un trasferimento"""
    #    if getattr(obj, 'conto_id', None):
    #        return HttpResponseRedirect(reverse('admin:money_conto_change', args=[obj.conto.pk]))
    #    return super().response_change(request, obj)


# @admin.register(EstrattoContoProxy)
# class EstrattoContoAdmin(DjangoQLSearchMixin,BaseArchivioAdmin):
#     # Chiamato dal tasto Tutti i movmenti della lisat conti per le ricerche avanzate
#     list_display = ('data', 'contatore','tipo', 'importo_allineato', 'soggetto','dettaglio_destinazione', 'note','visualizza_saldo_progressivo', 'link_modifica',)
#     search_fields = ('note', 'importo')
#     list_filter = (('data', RangeDateFilter),'tipo',)
#     template = "admin/money/inline_custom.html"
#     readonly_fields = ('data', 'contatore', 'tipo', 'importo_allineato','soggetto', 'dettaglio_destinazione', 'note','visualizza_saldo_progressivo', 'link_modifica',)
#     extra = 0
#     max_num = 0
#     per_page = 10
#     verbose_name = "Movimento"
#     verbose_name_plural = "Lista Movimenti del Conto"
#     ordering = ("-data",)
#     _parent_obj = None
#     # Schermata pulita per la ricerca: non mostriamo i pulsanti di creazione/modifica/eliminazione
#     # per evitare di fare pasticci mentre l'utente analizza i dati
#     def has_add_permission(self, request):
#         return False
#
#     def has_change_permission(self, request, obj=None):
#         return False
#
#     def has_delete_permission(self, request, obj=None):
#         return False
#
#     def _inizializza_conto_focus(self, request):
#         """Metodo di utilità interno per blindare l'ID del conto sull'istanza (self)"""
#         if 'conto_focus' in request.GET:
#             request.session['active_conto_focus'] = request.GET.get('conto_focus')
#
#         # Salviamo l'ID direttamente sull'oggetto Admin corrente
#         self.conto_focus_id = request.session.get('active_conto_focus')
#         return self.conto_focus_id
#
#     @admin.display(description="Saldo Prog.")
#     def visualizza_saldo_progressivo(self, obj):
#         """
#         Pescasi il saldo precalcolato dal dizionario. Visto che la chiave è obj.pk,
#         se l'utente inverte le date o ordina per Note, l'interfaccia prenderà
#         comunque il saldo storicamente corretto per quella specifica riga.
#         """
#         # Recuperiamo il valore dal dizionario di cache
#         cache_saldo = getattr(self, '_saldo_cache', {})
#         saldo = cache_saldo.get(obj.pk, 0.0)
#         colore = "green" if saldo >= 0 else "red"
#         stringa_saldo = f"{saldo:,.2f} €"
#         return format_html(
#             '<div class="text-right w-full flex justify-end pr-4">'
#             '   <span style="color: {}; font-weight: 500;">{}</span>'
#             '</div>',
#             colore,
#             stringa_saldo)
#
#     def link_modifica(self, obj):
#         if not obj.pk:
#             return ""
#         # 1. CONTROLLO MESE CHIUSO
#         if obj.mese_id and obj.mese.chiuso:
#             return mark_safe(
#                 '<span class="text-gray-400 cursor-not-allowed" title="Mese chiuso: modifica disabilitata">'
#                 'Modifica ↗''</span>')
#         # Troviamo l'ID del conto corrente direttamente dal record del movimento.
#         # Se il movimento ha un conto_id valorizzato, usiamo quello.
#         # Se è un trasferimento ricevuto, usiamo il conto_destinazione_id.
#         conto_id = obj.conto_id if obj.conto_id else obj.conto_destinazione_id
#         # Selezioniamo l'URL dell'admin corretto (Movimento o Trasferimento Proxy)
#         if obj.tipo == 'T':
#             url = reverse('admin:money_trasferimento_change', args=[obj.pk])
#         else:
#             url = reverse('admin:money_movimento_change', args=[obj.pk])
#         parametri_ritorno = urlencode({'conto_focus': self.conto_focus_id})
#         # Appendiamo in modo sicuro il parametro per il ritorno
#         query_params = {
#             'conto': self.conto_focus_id,
#             # _changelist_filters dice a Django: "Quando chiudi o salvi, ricordati che venivo da qui"
#             '_changelist_filters': parametri_ritorno
#         }
#
#         # Uniamo l'URL ai parametri in modo sicuro
#         url += f"?{urlencode(query_params)}"
#         return mark_safe(
#             f'<a href="{url}" class="text-primary-600 font-semibold underline">'
#             f'Modifica ↗'f'</a>')
#     link_modifica.short_description = "Azione"
#
#     def importo_allineato(self, obj):
#         """Prende il saldo matematico e lo formatta come valuta, allineato a destra e colorato"""
#         parent_obj_id =  getattr(self, 'conto_focus_id', None)
#         if not parent_obj_id:
#             return f"{obj.importo} €"
#         importo = obj.importo
#         if not importo:
#             importo = Decimal('0.00')
#         else:
#             if parent_obj_id and obj.tipo=='T'and obj.conto_destinazione_id==parent_obj_id:
#                 importo = importo
#             else:
#                 importo = importo * obj.segno
#         colore = "green" if importo >= 0 else "red"
#         importo_allineato = f"{importo:,.2f} €"
#         # Restituisce l'HTML sicuro: allineamento a destra e colore dinamico
#         css_override = (
#             '<style>'
#             '  .field-importo_allineato, .field-importo_allineato * {'
#             '      text-align: right !important;'
#             '      justify-content: flex-end !important;'
#             '  }'
#             '</style>')
#         return format_html(
#             '{}<span style="color: {}; font-weight: 500;">{}</span>',
#             mark_safe(css_override), colore, importo_allineato)
#     importo_allineato.short_description = "Importo"
#
#     def dettaglio_destinazione(self, obj):
#         if obj.tipo != 'T':
#             return ''
#         if self.conto_focus_id ==obj.conto_destinazione_id:
#             dati_reali = Movimento.objects.filter(pk=obj.pk).values('conto_id', 'conto_destinazione_id').first()
#             conto_provenienza = Conto.objects.filter(pk= dati_reali['conto_id']).first()
#             return conto_provenienza.denominazione
#         else:
#             return f"{obj.conto_destinazione.denominazione}" if obj.conto_destinazione else "-"
#     dettaglio_destinazione.short_description = "Dettagli Giroconto"
#
#     def get_queryset(self, request):
#         """Query principale standard per Unfold (leggerissima)"""
#         qs = super().get_queryset(request)
#         self.conto_focus_id = self._inizializza_conto_focus(request)
#         if not self.conto_focus_id:
#             return qs.none()
#
#         return qs.filter(Q(conto_id=self.conto_focus_id) | Q(conto_destinazione_id=self.conto_focus_id)).order_by('-contatore')
#
#     @admin.display(description="Controparte (Da / A)")
#     def visualizza_controparte(self, obj):
#         """ Ripropone la stessa logica intelligente per mostrare chi invia e chi riceve """
#         conto_focus_id = self.request.GET.get('conto_focus')
#
#         # Interroghiamo il DB reale per evitare le alterazioni dell'admin
#         dati = EstrattoContoProxy.objects.filter(pk=obj.pk).values('conto_id', 'conto_destinazione_id').first()
#         if dati:
#             r_conto = dati['conto_id']
#             r_trans = dati['conto_destinazione_id']
#
#             if str(r_trans) == str(conto_focus_id) and str(r_conto) != str(conto_focus_id):
#                 return format_html("⬅️ Ricevuto da: <strong>{}</strong>", obj.conto)
#             elif str(r_conto) == str(conto_focus_id) and r_trans:
#                 return format_html("➡️ Inviato a: <strong>{}</strong>", obj.conto_transfer)
#         return "-"
#
#     def changelist_view(self, request, extra_context=None):
#         extra_context = extra_context or {}
#         conto_focus_id = self._inizializza_conto_focus(request)
#
#         # 1. Gestione del titolo/messaggio originale (funzionante)
#         if conto_focus_id:
#             conto = Conto.objects.filter(pk=conto_focus_id).first()
#             if conto:
#                 url_ritorno_conto = reverse('admin:money_conto_change', args=[conto.pk])
#                 messaggio = format_html(
#                     '<div style="display: flex; justify-content: space-between; align-items: center; width: 100%;">'
#                     '   <div>Movimenti: <strong>{}</strong></div>'
#                     '   <a href="{}" style="background: white; color: #374151; padding: 4px 10px; '
#                     '      border: 1px solid #d1d5db; border-radius: 6px; font-size: 12px; font-weight: 500; '
#                     '      text-decoration: none; display: inline-flex; align-items: center; gap: 4px;">'
#                     '       ⬅️ Torna al Conto'
#                     '   </a>'
#                     '</div>',
#                     conto.denominazione,
#                     url_ritorno_conto
#                 )
#                 storage = messages.get_messages(request)
#                 gia_presente = any(str(m.message) == str(messaggio) for m in storage)
#                 storage.used = False
#                 if not gia_presente:
#                     self.message_user(request, messaggio, level=messages.INFO, extra_tags='persistent')
#
#         # 2. CALCOLO COMPLETO DEL SALDO IN MEMORIA (DIZIONARIO CACHE PER ID)
#         # Questo dizionario conterrà una mappa statica: { id_movimento: saldo_progressivo }
#         self._saldo_cache = {}
#
#         if conto_focus_id:
#             c_focus = str(conto_focus_id)
#
#             # Estraiamo TUTTI i movimenti del conto in ordine cronologico ferreo (dal più vecchio al più recente)
#             # Questo garantisce che la matematica del contatore (20190509.000001) e della data sia impeccabile
#             tutti_i_movimenti = self.model.objects.filter(
#                 Q(conto_id=conto_focus_id) | Q(conto_destinazione_id=conto_focus_id)
#             ).order_by('contatore')
#
#             saldo_accumulato = 0.0
#
#             # Eseguiamo il calcolo progressivo una volta sola per tutta la storia del conto
#             for mov in tutti_i_movimenti:
#                 try:
#                     imp = float(mov.importo) if mov.importo else 0.0
#                 except (ValueError, TypeError):
#                     imp = 0.0
#
#                 # Applichiamo la tua regola esatta per determinare l'impatto sul saldo
#                 if mov.tipo == 'T' and str(mov.conto_destinazione_id) == c_focus:
#                     saldo_accumulato += imp
#                 else:
#                     segno_nativo = int(mov.segno) if hasattr(mov, 'segno') and mov.segno is not None else 1
#                     saldo_accumulato += (imp * segno_nativo)
#
#                 # Salviamo il saldo calcolato indicizzandolo con la Primary Key del movimento
#                 self._saldo_cache[mov.pk] = saldo_accumulato
#
#         self.request = request
#         return super().changelist_view(request, extra_context=extra_context)

class StatoContoFilter(admin.SimpleListFilter):
    title = "Stato conto"
    parameter_name = "stato"

    def lookups(self, request, model_admin):
        return (("attivi", "Attivi"),("chiusi", "Chiusi"),("tutti", "Tutti"),)

    def choices(self, changelist):
        for lookup, title in self.lookup_choices:
            yield {
                "selected": self.value() == lookup
                or (self.value() is None and lookup == "attivi"),
                "query_string": changelist.get_query_string(
                    {self.parameter_name: lookup}
                ),
                "display": title,
            }

    def queryset(self, request, queryset):
        # Default (None) o "attivi": filtra chiuso=False
        if self.value() is None or self.value() == "attivi":
            return queryset.filter(chiuso=False)
        if self.value() == "chiusi":
            return queryset.filter(chiuso=True)
        return queryset


@admin.register(Conto)
class ContoAdmin(BaseArchivioAdmin):
    list_display = ('denominazione','tipo','conto_appoggio','badge_attivo',highlight_deleted)  # Colonne da mostrare nella tabella di riepilogo
    #readonly_fields = ('barra_strumenti_e_ricerca',)
    inlines = [MovimentoInline]
    actions_detail = ["aggiungi_movimento"]
    list_display_links = ('denominazione',) # Campi cliccabili per entrare nella modifica
    list_filter = (SafeDeleteAdminFilter,StatoContoFilter,)
    search_fields = ('denominazione',) # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 16 # Paginazione automatica a 25 elementi per pagina
    fieldsets = [
        ("Pannello Operativo Conto", {
            "fields": [("codice","denominazione",'tipo' ),  # Codice e Chiuso sulla stessa riga
            ( "conto_appoggio","chiuso",),],}),]
    display = {"denominazione": {"align": "left",},}
    #actions = ['action_torna_a_servizio']
    #actions_detail = ["nuovo_movimento", "nuovo_trasferimento"]
    ordering = ['denominazione', ]

    @unfold_action(description="Nuovo Movimento", icon="add")
    def aggiungi_movimento(self, request, object_id):
        url = reverse_lazy("admin:money_movimento_add")
        return redirect(f"{url}?conto={object_id}&lock_conto=1")

    @unfold_display(description="Stato", label={"Attivo": "success", "Chiuso": "danger"})

    def badge_attivo(self, obj):
        return "Attivo" if not obj.chiuso else "Chiuso"

    #@admin.display(description="Tutti i movimenti")
    #def link_ricerca_avanzata(self, obj):
    #    if not obj or not obj.pk:
    #        return "-"
    #    # 1. Generiamo l'URL in modo pulito
    #    url_estratto = reverse('admin:money_estrattocontoproxy_changelist')
    #    # 2. Usiamo format_html passando le variabili come argomenti DOPO la stringa
    #    # Sostituiamo i vecchi {} delle f-string con {} standard di format_html
    #    return format_html(
    #        '<a href="{}?conto_focus={}" '
    #        'class="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-700 text-white font-medium px-4 py-2 rounded-lg text-sm transition-colors shadow-sm">'
    #        '🔍 Apri Ricerca Avanzata'
    #        '</a>',
    #        url_estratto,
    #        obj.pk)

    #@unfold_action(description="Nuovo Movimento")
    #def nuovo_movimento(self, request, object_id):
    #    if '_5F' in object_id:
    #        object_id = object_id.replace('_5F', '_')
    #    url = reverse('admin:money_movimento_add') + f"?conto={object_id}"
    #    return HttpResponseRedirect(url)

    #@unfold_action(description="Nuovo Trasferimento")
    #def nuovo_trasferimento(self, request, object_id):
    #    if '_5F' in object_id:
    #        object_id = object_id.replace('_5F', '_')
    #    url = reverse('admin:money_trasferimento_add') + f"?conto={object_id}"
    #    return HttpResponseRedirect(url)
#
    #def get_queryset(self, request):
    #   print ('request', request)
    #   return super().get_queryset(request).con_saldo()

    @admin.display(description='Saldo', ordering='_saldo_calcolato')
    def visualizza_saldo(self, obj):
        """Prende il saldo matematico e lo formatta come valuta, allineato a destra e colorato"""
        saldo = obj.saldo
        # Determina il colore (blu se positivo/zero, rosso se negativo)
        colore = "green" if saldo >= 0 else "red"
        # Formatta il numero come valuta
        saldo_formattato = f"{saldo:,.2f} € "
        # Restituisce l'HTML sicuro: allineamento a destra e colore dinamico
        return format_html(
            '<div style="text-align: right; color: {}; font-weight: 500;">{}</div>',
            colore,
            saldo_formattato
        )

    @admin.display(description='Saldo reale')
    def visualizza_saldo_reale(self, obj):
        """Prende il saldo matematico e lo formatta come valuta, allineato a destra e colorato"""
        saldo = obj.saldo_reale
        # Determina il colore (blu se positivo/zero, rosso se negativo)
        colore = "green" if saldo >= 0 else "red"
        # Formatta il numero come valuta
        saldo_formattato = f"{saldo:,.2f} € "
        # Restituisce l'HTML sicuro: allineamento a destra e colore dinamico
        return format_html(
            '<div style="text-align: right; color: {}; font-weight: 500;">{}</div>',
            colore,
            saldo_formattato
        )
    def change_view(self, request, object_id, form_url='', extra_context=None):
        response = super().change_view(request, object_id, form_url, extra_context)

        # Se la richiesta è un POST e la pagina restituisce il form con errori (senza reindirizzare)
        if request.method == 'POST' and response.status_code == 200:
            print("\n" + "=" * 50)
            print("!!! DEBUG ERRORI DI VALIDAZIONE !!!")

            # Cerca gli errori nel form principale
            if 'adminform' in response.context_data:
                form = response.context_data['adminform'].form
                if form.errors:
                    print("Errori Form Principale:", form.errors.as_data())

            # Cerca gli errori negli Inline (modelli correlati)
            if 'inline_admin_formsets' in response.context_data:
                for inline_formset in response.context_data['inline_admin_formsets']:
                    formset = inline_formset.formset
                    if formset.errors:
                        print(f"Errori Inline [{inline_formset.opts.verbose_name}]:", formset.errors)

            print("=" * 50 + "\n")

        return response

@admin.register(Mese)
class MeseAdmin(BaseArchivioAdmin):
    list_display = ('chiave','anno', 'mese','da_elaborare','chiuso',highlight_deleted)  # Colonne da mostrare nella tabella di riepilogo
    list_display_links = ('chiave',) # Campi cliccabili per entrare nella modifica
    list_filter = (SafeDeleteAdminFilter,'anno','mese','chiave')
    search_fields = ('chiave',) # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 16 # Paginazione automatica a 25 elementi per pagina
    fields = ['anno','mese','chiave','da_elaborare','chiuso']
    readonly_fields = 'anno','mese','chiave','da_elaborare','chiuso'
    ordering = ["-chiave",]

@admin.register(TabellinaMoney)
class TabellinaMoneyAdmin(ModelAdmin):
    # Usiamo i campi reali del modello finto nella list_display
    list_display = ("nome_tabella", "azione_link")
    list_display_links = None

    def get_queryset(self, request):
        return super().get_queryset(request).none()

    def has_add_permission(self, request): return False

    def has_delete_permission(self, request, obj=None): return False

    def has_change_permission(self, request, obj=None): return False

    def changelist_view(self, request, extra_context=None):
        cl = self.get_changelist_instance(request)
        modelli_rilevati = []
        app_models = apps.get_app_config("money").get_models()
        for model in app_models:
            # Controlliamo se nella classe del modello è presente la nostra variabile
            if getattr(model, "is_tabellina", False):
                modelli_rilevati.append(model)
        modelli_reali = sorted(modelli_rilevati, key=lambda m: m._meta.verbose_name_plural)
        fake_rows = []

        for i, model in enumerate(modelli_reali):
            # Creiamo un oggetto a runtime senza salvarlo nel DB
            row = TabellinaMoney(
                id=i + 1,
                nome_tabella=model._meta.verbose_name_plural.capitalize(),
                slug_modello=f"{model._meta.app_label}_{model._meta.model_name}"
            )
            print (row.nome_tabella, row.slug_modello)
            fake_rows.append(row)


        # 2. Assegniamo la lista di istanze a Unfold
        cl.result_list = fake_rows

        # 3. Forziamo i contatori per bloccare la paginazione SQL
        cl.full_result_count = len(cl.result_list)
        cl.result_count = len(cl.result_list)
        cl.show_full_result_count = False

        extra_context = extra_context or {}
        extra_context['cl'] = cl
        return super().changelist_view(request, extra_context=extra_context)

    # Colonna Azione: adesso legge in sicurezza lo 'slug_modello' dall'istanza (obj)
    def azione_link(self, obj):
        url = reverse(f"admin:{obj.slug_modello}_changelist")
        return format_html(
            '<a href="{}" class="font-semibold text-primary-600 dark:text-primary-400 hover:underline">Gestisci Record ➔</a>',
            url)
    azione_link.short_description = "Azione"