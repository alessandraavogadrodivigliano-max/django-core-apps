from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import Conto,TipoConto

class Command(BaseCommand):
    help = "Importa Conto"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/conto.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')
            row_normali = []
            rows_appoggio = []
            for n, row in enumerate(reader):
                if row['conto_appoggio_id']:
                    rows_appoggio.append(row)
                else:
                    row_normali.append(row)
            Conto.aggiornaDaLog('I', row_normali)
            Conto.aggiornaDaLog('I', rows_appoggio)
        print ('IMPORTATI')











