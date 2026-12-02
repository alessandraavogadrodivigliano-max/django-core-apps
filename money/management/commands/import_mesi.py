from pathlib import Path
from django.core.management.base import BaseCommand
import csv

from django.utils.copy import replace
from money.models import Mese
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Soggetti"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/mesi.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for row in reader:
                record = {}
                record['anno'] = row['anno'].strip()
                record['mese'] = row['mese'].strip()
                record['da_elaborare'] = row['da_elaborare']
                record['chiuso'] = row['chiuso']
                record['old_id'] = row['id']
                print (record)
                records.append(record)

            istanzes = [Mese(**dati) for dati in records]
            for istance in istanzes:
                Mese.save(istance)





