from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Comune,Provincia


class Command(BaseCommand):
    help = "Importa Comuni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/comuni.csv')
        mappa_provincie = {obj.sigla: obj for obj in Provincia.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.reader(f,delimiter=';')
            records = []
            for n,rowList in enumerate(reader):
                if n == 0 or rowList[5] == '':
                    continue
                record={}

                record['codice'] = rowList[4]
                record['denominazione'] = rowList[5]
                print (record)
                record['provincia'] = mappa_provincie[rowList[14]]
                record['codice_istat'] = rowList[15]
                record['zona'] = rowList[9]
                records.append(record)
            istanzes = [Comune(**dati) for dati in records]
            for istance in istanzes:
                Comune.save(istance)
        return
