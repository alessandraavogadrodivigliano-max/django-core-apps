from unfold.admin import ModelAdmin
from django.contrib import admin
from django.urls import path
from django.http import HttpResponse
from django.utils.safestring import mark_safe
from .models import Persona,Societa
from core.admin import BaseTabellaAdmin,BaseArchivioAdmin
from import_export import resources, fields
from import_export.widgets import ForeignKeyWidget
from django import forms
from .services.codice_fiscale import CodiceFiscaleService
from unfold.widgets import UnfoldAdminSelectWidget, UnfoldAdminSelect2Widget
from django.contrib.postgres.fields import ArrayField
from unfold.contrib.forms.widgets import ArrayWidget

class PersonaFormAdmin(forms.ModelForm):
    class Meta:
        model = Persona
        fields = '__all__'
        widgets = {
            'codice_fiscale': forms.TextInput(attrs={
                'hx-trigger': 'blur',
                # 1. Usiamo l'estensione hx-headers per passare il token CSRF dell'Admin standard
                'hx-headers': '{"X-CSRFToken": "{{ csrf_token }}"}',
                # 2. Rendiamo il percorso dinamico spostandoci indietro di un livello
                # Se siamo in /change/ o /add/, salirà correttamente alla rotta definita nel ModelAdmin
                'hx-post': '../valida-codice-interno/?campo=codice_fiscale',
                'hx-target': '#errore-codice',
            }),
            'comune_nascita': UnfoldAdminSelectWidget(),
            'comune_residenza': UnfoldAdminSelectWidget(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['codice_fiscale'].help_text = mark_safe(
            '<div id="errore-codice" style="color: #ba2121; font-weight: bold; margin-top: 5px;"></div>'
        )

@admin.register(Persona)
class PersonaAdmin(BaseArchivioAdmin):
    form = PersonaFormAdmin
    list_display = ('denominazione','cognome', 'nome', 'email', 'cellulare','altri_telefoni')
    list_display_links = ('denominazione',)  # Campi cliccabili per entrare nella modifica
    search_fields = ('denominazione','cognome', 'nome', 'email','comune_nascita__denominazione','comune_residenza__denominazione')  # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 16  # Paginazione automatica a 25 elementi per pagina
    fieldsets = (
        ("Informazioni Principali", {
            "fields": ('cognome', 'nome','codice_fiscale','sesso','data_nascita',
              'comune_nascita','indirizzo','numero_civico','comune_residenza','cap_residenza',
              'cellulare','email',),
            "classes": ("tab",),
        }),
        ("Altri dati", {
            "fields": ("note","altri_telefoni","altre_mail"),
            "classes": ("tab",),  # Rende la sezione comprimibile
        }),
    )
    formfield_overrides = {ArrayField: {"widget": ArrayWidget}, }
    autocomplete_fields = ["comune_nascita",'comune_residenza']
    class Media:
        js = ('https://unpkg.com',)

    # Estendiamo le URL dell'Admin per aggiungere la nostra rotta personalizzata
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            # La rotta sarà accessibile a: /admin/app/miomodello/valida-codice-interno/
            # Usiamo self.admin_site.admin_view per proteggere la rotta (accessibile solo ai loggati)
            path('valida-codice-interno/', self.admin_site.admin_view(self.valida_codice_view),
                 name='valida_codice_admin'),
        ]
        # Le nostre URL custom devono stare PRIMA di quelle standard di Django
        return custom_urls + urls

    # La vista Python vera e propria (diventa un metodo dell'Admin)
    def valida_codice_view(self, request):
        if request.method == "POST":
            campo_da_validare = request.GET.get('campo')
            valore = request.POST.get(campo_da_validare, '').strip()
            if not valore:
                return HttpResponse("")
            if campo_da_validare == 'codice_fiscale':
                valore = request.POST.get('codice_fiscale', '')
                error = CodiceFiscaleService().valida(valore)
                if error:
                    return HttpResponse("⚠️ %s"%error)
                else:
                    result = CodiceFiscaleService().decode(valore)
                    print (result)
                    sesso = result['sesso']
                    data_nascita = result['data_nascita']
                    comune_nascita = result['comune']
                    html_risposta = '<div id="errore-codice"></div>'
                    html_risposta += (
                        f'<select id="id_sesso" name="sesso" hx-swap-oob="true">'
                        f'<option value="M" {"selected" if sesso == "M" else ""}>Maschio</option>'
                        f'<option value="F" {"selected" if sesso == "F" else ""}>Femmina</option>'
                        f'</select>'
                    )
                    html_risposta += f'<input type="text" id="id_comune_nascita" name="comune_nascita" value="{comune_nascita}" hx-swap-oob="true">'
                    html_risposta += f'<input type="date" id="id_data_nascita" name="data_nascita" value="{data_nascita}" hx-swap-oob="true">'

                    return HttpResponse(html_risposta)
            # Se è valido, svuota il div dell'errore

    # 1. Filtra la lista per mostrare solo le persone
    def get_queryset(self, request):
        return super().get_queryset(request).filter(societa=False)

    # 2. Imposta automaticamente il tipo su 'PERSONA' al salvataggio
    def save_model(self, request, obj, form, change):
        obj.societa = False
        super().save_model(request, obj, form, change)

@admin.register(Societa)
class SocietaAdmin(BaseArchivioAdmin):
    list_display = ('ragione_sociale','email', 'cellulare')
    list_display_links = ('denominazione',)  # Campi cliccabili per entrare nella modifica
    search_fields = ('ragione_sociale',)  # Barra di ricerca (cerca nel titolo o nel nome dell'autore correlato)
    list_per_page = 16  # Paginazione automatica a 25 elementi per pagina
    fieldsets = (
        ("Informazioni Principali", {

            "fields": ('ragione_sociale', 'partita_iva','sesso','data_nascita','indirizzo','numero_civico',
                       'comune_residenza','cap_residenza','cellulare','email',),
            "classes": ("tab",),
        }),
        ("Altri dati", {
            "fields": ("note","altri_telefoni","altre_mail"),
            "classes": ("tab",),  # Rende la sezione comprimibile
        }),
    )
    formfield_overrides = {ArrayField: {"widget": ArrayWidget}, }

    # 1. Filtra la lista per mostrare solo le persone
    def get_queryset(self, request):
        return super().get_queryset(request).filter(societa=True)

    # 2. Imposta automaticamente il tipo su 'PERSONA' al salvataggio
    def save_model(self, request, obj, form, change):
        obj.societa = True
        super().save_model(request, obj, form, change)



