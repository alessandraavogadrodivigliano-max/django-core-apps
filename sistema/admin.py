from django.contrib import admin,messages
from .models import GestioneAggiornamenti
from .batch import importa_log
from django.shortcuts import redirect

# Register your models here.
@admin.register(GestioneAggiornamenti)
class GestioneAggiornamentiAdmin(admin.ModelAdmin):
    # Disabilita il bottone "Aggiungi" poiché non è una vera tabella
    def has_add_permission(self, request):
        return False

    # Quando clicchi su "Gestione Aggiornamenti" nel menu Admin:
    def changelist_view(self, request, extra_context=None):
        try:
            importa_log()
            self.message_user(request, "✅ Aggiornamenti generati con successo!", level=messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"❌ Errore durante il batch: {e}", level=messages.ERROR)

        # Ti riporta subito alla home di Gestione del sito
        return redirect('admin:index')