from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Regione


class Command(BaseCommand):
    help = "Importa Regioni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/regioni.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            records = []
            for n,rowList in enumerate(reader):
                record={}
                record['sigla'] = rowList[8]
                record['nome'] = rowList[2]
                records.append(record)
            istanzes = [Regione(**dati) for dati in records]
            for istance in istanzes:
                Regione.save(istance)
        return