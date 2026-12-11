from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
import csv
from geodati.models import Provincia,Regione


class Command(BaseCommand):
    help = "Importa Provincie"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Geodati/provincie.csv')
        mappa_regioni = {obj.sigla: obj for obj in Regione.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')

            records = []
            for n,row in enumerate(reader):
                record={}
                for k, v in row.items():
                    if v == '':
                        record[k] = None
                    else:
                        record[k] = v
                del record['codice']
                regione = mappa_regioni[record['regione']]
                record['regione'] = regione
                records.append(record)
            istanzes = [Provincia(**dati) for dati in records]
            for istance in istanzes:
                Provincia.save(istance)
        return