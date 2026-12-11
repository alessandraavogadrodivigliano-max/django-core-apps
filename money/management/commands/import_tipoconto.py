from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from money.models import TipoConto

from django.utils.copy import replace
from money.models import Soggetto,Categoria
from rubrica.models import Anagrafica
from django.db import transaction

class Command(BaseCommand):
    help = "Importa Tipi conto"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/tipo_conto.csv')
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f, quotechar='"', skipinitialspace=True, delimiter=';')
            for n, row in enumerate(reader):
                TipoConto.aggiornaDaLog('I', row)







