from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Regione


class Command(BaseCommand):
    help = "Importa Regioni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Geodati/regioni.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')
            records = []
            for n, row in enumerate(reader):
                record = {}
                for k, v in row.items():
                    if v == '':
                        record [k] = None
                    else:
                        record[k] = v
                del record['id']
                records.append(record)
            istanzes = [Regione(**dati) for dati in records]
            for istance in istanzes:
                Regione.save(istance)
        return