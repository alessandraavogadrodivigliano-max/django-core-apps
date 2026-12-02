from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import Conto

from django.utils.copy import replace
from money.models import Conto,TipoConto
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Conto"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/conto.csv')
        mappa_tipi_conto = {obj.old_id: obj for obj in TipoConto.objects.all()}

        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            rows_appoggio = []
            for row in reader:
                if row['conto_appoggio_id']:
                    rows_appoggio.append(row)
                    continue
                record = {}
                record['codice'] = row['codice'].strip()
                record['denominazione'] = row['descrizione']
                tipo_conto = mappa_tipi_conto[row['tipo_id']]
                record['tipo'] = tipo_conto
                record['chiuso'] = True if row['chiuso']=='t' else False
                record['old_id'] = row['id']
                records.append(record)
                istanzes = [Conto(**dati) for dati in records]
            for istance in istanzes:
                Conto.save(istance)
            mappa_conti = {obj.old_id: obj for obj in Conto.objects.all()}
            records = []
            for row in rows_appoggio:
                record = {}
                record['codice'] = row['codice'].strip()
                record['denominazione'] = row['descrizione']
                tipo_conto = mappa_tipi_conto[row['tipo_id']]
                record['tipo'] = tipo_conto
                conto_appoggio = mappa_conti[row['conto_appoggio_id']]
                record['conto_appoggio'] = conto_appoggio
                record['chiuso'] = True if row['chiuso'] == 't' else False
                record['old_id'] = row['id']
                records.append(record)
            istanzes = [Conto(**dati) for dati in records]
            for istance in istanzes:
                Conto.save(istance)







