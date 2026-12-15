from pathlib import Path
from django.core.management.base import BaseCommand
import csv

from django.utils.copy import replace
from money.models import Soggetto
from rubrica.models import Anagrafica
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Soggetti"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/soggetto.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for n, row in enumerate(reader):
                records.append(row)
        Soggetto.aggiornaDaLog('I', records)







