from pathlib import Path
from django.core.management.base import BaseCommand
import csv

from django.utils.copy import replace
from money.models import DistintaAccorpamento,Conto
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Riconciliazioni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/riconciliazioni.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for row in reader:
                print (row)
                record = {}
                record['data'] = row['al']
                record['nome'] = row['descrizione']
                record['conto_addebito'] = Conto.objects.get(old_id=row['conto_id'])
                record['old_id'] = row['id']
                records.append(record)

            istanzes = [DistintaAccorpamento(**dati) for dati in records]
            for istance in istanzes:
                DistintaAccorpamento.save(istance)





