from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import Categoria
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Categorie"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/categorie.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            righe_csv = []
            for row in reader:
                righe_csv.append(row)
        mappa_righe = {r['id']: r for r in righe_csv if r['id']}

        righe_ordinate = []
        nodi_visitati = set()

        # 3. Algoritmo di Ordinamento Topologico (Risoluzione delle dipendenze)
        # 3. Algoritmo di Ordinamento Topologico (Risoluzione delle dipendenze)
        def visita_nodo(id_nodo):
            if id_nodo in nodi_visitati:
                return

            riga = mappa_righe.get(id_nodo)
            if not riga:
                return  # Il nodo non esiste nel CSV

            # Se ha un padre ed è presente nel file CSV, risolviamo prima il padre
            id_padre = riga.get('parent_id')
            if id_padre and id_padre.strip():
                if id_padre in mappa_righe:
                    visita_nodo(id_padre)

            # Una volta che siamo sicuri che il padre è stato elaborato, aggiungiamo il figlio
            if id_nodo not in nodi_visitati:
                nodi_visitati.add(id_nodo)
                righe_ordinate.append(riga)

        # Eseguiamo la funzione su tutte le righe del CSV
        for riga in righe_csv:
            visita_nodo(riga['id'])
        try:
            with transaction.atomic():
                contatore = 0
                record = {}
                for riga in righe_ordinate:
                    record['nome'] = riga['child_code']
                    record['old_id'] = riga['id']
                    id_padre = riga.get('parent_id')

                    # Cerchiamo il padre nel database (è garantito che esista grazie all'ordinamento precedente)
                    categoria_padre = None
                    if id_padre:
                        categoria_padre = Categoria.objects.get(old_id=id_padre)
                    record['parent'] = None
                    if categoria_padre:
                        record['parent'] = categoria_padre
                    Categoria.objects.get_or_create(
                        nome=record['nome'],
                        old_id=record['old_id'],
                        parent=record['parent'],)
                    contatore += 1
                self.stdout.write(self.style.SUCCESS(f"Importazione completata! Create {contatore} nuove categorie."))

        except Exception as e:
            self.stderr.write(self.style.ERROR(f"Errore durante il salvataggio sul DB: {e}"))