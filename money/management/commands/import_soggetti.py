from pathlib import Path
from django.core.management.base import BaseCommand
import csv

from django.utils.copy import replace
from money.models import Soggetto,Categoria
from rubrica.models import Anagrafica
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Soggetti"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/soggetto.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            denominazioni = []
            for row in reader:
                record = {}
                record['denominazione'] = row['denominazione'].replace('||chr(39)||',',')
                if record['denominazione'] in denominazioni:
                    print ('duplicate denominazione',record['denominazione'])
                    record['denominazione'] = '%s (%s)'%(record['denominazione'],'duplicato')
                denominazioni.append(record['denominazione'])
                old_anagrafica_id = row['anagrafica_id']
                if old_anagrafica_id:
                    anagrafica = Anagrafica.objects.get(old_id=old_anagrafica_id)
                    row['anagrafica'] =anagrafica
                old_categoria_abituale_id = row['categoria_abituale_id']
                if old_categoria_abituale_id:
                    categoria_abituale = Categoria.objects.get(old_id=old_categoria_abituale_id)
                    record['categoria_abituale'] = categoria_abituale
                record['old_id'] = row['id']
                print (record)
                records.append(record)

            istanzes = [Soggetto(**dati) for dati in records]
            for istance in istanzes:
                Soggetto.save(istance)





