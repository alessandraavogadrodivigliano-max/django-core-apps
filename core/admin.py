from django import forms
from django.contrib import admin
from django.forms.widgets import MediaDefiningClass
from django.shortcuts import redirect
from django.http import HttpResponse
# IMPORTAZIONI STANDARD E STRUTTURE
from admin_extra_buttons.api import ExtraButtonsMixin, button
# IMPORTAZIONI DA UNFOLD
from unfold.admin import ModelAdmin
import csv
from mptt.admin import MPTTModelAdmin
from djangoql.admin import DjangoQLSearchMixin

class SelettoreColonneFilter(admin.SimpleListFilter):
    """Filtro generico per scambiare la vista tra Base e Avanzata"""
    title = 'Configura Colonne'
    parameter_name = 'tipo_vista'
    def lookups(self, request, model_admin):
        return (
            ('base', '👁️ Vista Base'),
            ('avanzata', '🚀 Vista Avanzata'),
        )
    def queryset(self, request, queryset):
        # Non filtriamo i dati del database, restituiamo tutto inalterato
        return queryset

class BaseTabellaAdmin(ModelAdmin):
    """
    Una classe base riutilizzabile per tutte le tue piccole tabelle.
    Evita di riscrivere lo stesso codice per ogni tabella.
    """
    # 1. Forza Django ad aprire la tabella modificabile anche se vuota
    def changelist_view(self, request, extra_context=None):
        # Se la tabella è completamente vuota, creiamo al volo un record vuoto
        # (o con valori di default) per mostrare subito la griglia editabile.
        if not self.model.objects.exists():
            self.model.objects.create() # Crea una riga vuota iniziale automatica
            return redirect(request.path)
        return super().changelist_view(request, extra_context=extra_context)




class BaseArchivioAdmin(ModelAdmin,ExtraButtonsMixin):
    class Media:
        css = {"all": ("core/css/admin-field-layout.css",)}

    list_display = ["id"]
    list_display_advanced = []

    #import_form_class = ImportForm
    #export_form_class = ExportForm
    actions = ["soft_delete_selezionati"]

    @admin.action(description="🗑️ Elimina logicamente gli elementi selezionati")
    def soft_delete_selezionati(self, request, queryset):
        count = queryset.count()
        for obj in queryset:
            obj.delete()  # <--- Questo chiama il metodo .delete() del tuo SafeDeleteModel!
        self.message_user(request, f"Eliminati logicamente con successo {count} elementi.")

    def get_queryset(self, request):
        """
        Mostra solo i record non cancellati (es. dove deleted è null o False).
        Adatta il filtro in base a come si chiama il campo sul tuo modello (es. 'deleted_at' o 'deleted').
        """
        qs = super().get_queryset(request)
        # Se usi safedelete classico, i record cancellati sono nascosti di default dal manager,
        # ma se usi il manager globale puoi filtrarli esplicitamente qui se necessario:
        # return qs.filter(deleted_at__isnull=True)
        return qs

    def delete_model(self, request, obj):
        """
        Viene eseguito quando clicchi 'Elimina' dentro la scheda del record.
        Esegue la cancellazione logica richiamando il metodo custom del modello o impostando il flag.
        """
        # Se il tuo modello eredita da SafeDeleteModel, .delete() esegue già il soft delete in automatico
        obj.delete()


    def get_list_filter(self, request):
        filtri_figlio = super().get_list_filter(request)
        return [SelettoreColonneFilter] + list(filtri_figlio)

    def get_list_display(self, request):
        scelta = request.GET.get('tipo_vista', 'base')

        if scelta == 'avanzata':
            tutti_i_campi = [field.name for field in self.model._meta.fields]
            colonne_avanzate = list(self.list_display)
            for campo in tutti_i_campi:
                if campo not in colonne_avanzate:
                    colonne_avanzate.append(campo)
            return colonne_avanzate
        return self.list_display

    @button(label="📊 Esporta in CSV", change_list=True)  # Compare solo nella lista dei record
    def esporta_csv(self, request):
        # Prende il queryset corrente (rispettando eventuali filtri o ricerche attive)
        cl = self.get_changelist_instance(request)
        queryset = cl.get_queryset(request)

        # Prepara la risposta HTTP come file scaricabile
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{self.model._meta.model_name}_export.csv"'

        writer = csv.writer(response, delimiter=';')

        # Scrive l'intestazione (i nomi dei campi del modello)
        campi = [field.name for field in self.model._meta.fields]
        writer.writerow(campi)
        # Scrive i dati
        for obj in queryset:
            writer.writerow([getattr(obj, campo) for campo in campi])
        return response






