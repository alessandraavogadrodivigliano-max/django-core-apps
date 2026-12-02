from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Nazione


class Command(BaseCommand):
    help = "Importa Nazioni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/stati.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            records = []
            for n,rowList in enumerate(reader):
                print (rowList)
                record={}
                record['code'] = rowList[0]
                record['name'] = rowList[1]
                record['nmbr'] = rowList[2]
                record['code3'] = rowList[3]
                records.append(record)
            istanzes = [Nazione(**dati) for dati in records]
            for istance in istanzes:
                Nazione.save(istance)
        return