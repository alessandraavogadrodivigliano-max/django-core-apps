from django.core.management.base import BaseCommand
from rubrica.models import Anagrafica


class Command(BaseCommand):
    help = "Imposta cognome=None se vuoto e rimuove gli spazi iniziali da ragione_sociale"
    def handle(self, *args, **options):
        # 1. Aggiorna in blocco i cognomi vuoti ('') a None
        aggiornati_cognome = Anagrafica.objects.filter(cognome="").update(cognome=None)
        self.stdout.write(f"Cognomi aggiornati a None: {aggiornati_cognome}")
        aggiornati_nome = Anagrafica.objects.filter(nome="").update(nome=None)
        self.stdout.write(f"Nomi aggiornati a None: {aggiornati_nome}")
        # 2. Trova e pulisce le ragioni sociali che iniziano con uno spazio
        record_da_pulire = Anagrafica.objects.filter(ragione_sociale__startswith=" ")
        da_salvare = []
        for obj in record_da_pulire:
            obj.ragione_sociale = obj.ragione_sociale.lstrip()
            da_salvare.append(obj)
        if da_salvare:
            Anagrafica.objects.bulk_update(da_salvare, ["ragione_sociale"], batch_size=500)
        self.stdout.write(
            self.style.SUCCESS(f"Ragioni sociali sistemate: {len(da_salvare)}"))
