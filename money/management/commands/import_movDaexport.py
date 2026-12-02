from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import Conto,Soggetto,Mese,DistintaAccorpamento,Movimento
from datetime import date



class Command(BaseCommand):
    help = "Importa Conto"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/uncredadottobre.csv')
        mappa_Soggetti = {obj.old_id: obj for obj in Soggetto.objects.all()}
        mappa_Conti = {obj.old_id: obj for obj in Conto.objects.all()}
        mappa_Mesi = {obj.old_id: obj for obj in Mese.objects.all()}
        mappa_accorpamenti = {obj.old_id: obj for obj in DistintaAccorpamento.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            rows_trasferimenti = {}

            for n,row in enumerate(reader):
                if row['tipo'] == 'T' and row['conto_trasferimento_id'] and int(row['segno']) == 1:
                    continue
                print (row)
                record = {}
                record['contatore'] = row['contatore'].strip()
                record['tipo'] = row['tipo'].strip()
                data_mov = row['data'].strip().split('-')
                record['data'] = date(int(data_mov[0]), int(data_mov[1]), int(data_mov[2]))
                record['conto'] = mappa_Conti[row['conto_id']]
                record['soggetto'] = mappa_Soggetti[row['soggetto_id']] if row['soggetto_id'] else None
                record['mese'] = mappa_Mesi[row['mese_id']]
                record['segno'] = row['segno']
                record['importo'] = row['valore']
                record['accorpamento'] = mappa_accorpamenti[row['riconciliazione_id']] if row['riconciliazione_id'] else None
                if row['conto_trasferimento_id']:
                    record['conto_destinazione'] = mappa_Conti[row['conto_trasferimento_id']]
                record['note'] = row['note']
                record['old_conto_id'] = row['conto_id']
                record['old_soggetto_id'] = row['soggetto_id']
                record['old_mese_id'] = row['mese_id']

                record['old_riconciliazione_id'] = row['riconciliazione_id'] if row['riconciliazione_id'] else None
                records.append(record)



            #istanzes = [Movimento(**dati) for dati in records]
            #for istance in istanzes:
            #    Movimento.save(istance)







