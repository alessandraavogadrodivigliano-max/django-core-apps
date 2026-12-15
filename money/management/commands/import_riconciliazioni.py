from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import Riconciliazione

class Command(BaseCommand):
    help = "Importa Riconciliazoni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/riconciliazione.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for n, row in enumerate(reader):
                records.append(row)
        Riconciliazione.aggiornaDaLog('I', records)






