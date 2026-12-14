from pathlib import Path

from numpy import rec

from django.core.management.base import BaseCommand
import csv

from django.utils.copy import replace
from money.models import Mese
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Mesi"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/mese.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for n, row in enumerate(reader):
                records.append(row)
        Mese.aggiornaDaLog('I', records)





