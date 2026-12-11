from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Nazione


class Command(BaseCommand):
    help = "Importa Nazioni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Geodati/nazioni.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')
            records = []
            for n, row in enumerate(reader):
                record = row
                del record['id']
                records.append(record)


            istanzes = [Nazione(**dati) for dati in records]
            for istance in istanzes:
                Nazione.save(istance)
        return