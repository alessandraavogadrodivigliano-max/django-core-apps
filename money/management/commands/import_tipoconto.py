from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import TipoConto

from django.utils.copy import replace
from money.models import Soggetto,Categoria
from rubrica.models import Anagrafica
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Tipi conto"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/tipo_conto.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            denominazioni = []
            for row in reader:
                record = {}
                record['codice'] = row['codice'].strip()
                record['descrizione'] = row['descrizione']
                record['disponibilta'] = True if row['disponibilta'] == 't' else False
                record['old_id'] = row['id']
                print (record)
                records.append(record)

            istanzes = [TipoConto(**dati) for dati in records]
            for istance in istanzes:
                TipoConto.save(istance)







