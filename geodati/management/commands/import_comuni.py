from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Comune,Provincia


class Command(BaseCommand):
    help = "Importa Comuni"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/ISTAT-Elencoaggiornato-comuni-italiani.csv')
        mappa_provincie = {obj.sigla: obj for obj in Provincia.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')
            records = []
            for n,row in enumerate(reader):
                record={}
                if not row['Sigla automobilistica']:
                    continue
                record['codice'] = row['Codice Comune formato alfanumerico']
                record['denominazione'] = row['Denominazione in italiano']
                record['provincia'] = mappa_provincie[row['Sigla automobilistica']]
                record['codice_istat'] = row['Codice Catastale del comune']
                record['zona'] = row['Ripartizione geografica']
                records.append(record)
            istanzes = [Comune(**dati) for dati in records]
            for istance in istanzes:
                Comune.save(istance)
        return
