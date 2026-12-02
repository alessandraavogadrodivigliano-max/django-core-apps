from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Provincia,Regione


class Command(BaseCommand):
    help = "Importa Provincie"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/provincie.csv')
        mappa_regioni = {obj.nome: obj for obj in Regione.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.reader(f,delimiter=';')
            records = []
            for n,rowList in enumerate(reader):
                record={}
                if '/' in rowList[2]:
                    regione = rowList[2].split('/')[0]
                else:
                    regione = rowList[2]
                regione = mappa_regioni[regione]
                record['sigla'] = rowList[0]
                record['nome'] = rowList[1]
                record['regione'] =regione
                records.append(record)
            istanzes = [Provincia(**dati) for dati in records]
            for istance in istanzes:
                Provincia.save(istance)
        return