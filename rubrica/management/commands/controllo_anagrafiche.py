from pathlib import Path

from pandas.core.sorting import compress_group_index

from django.core.management.base import BaseCommand
from rubrica.models import Anagrafica
from geodati.models import Comune,Nazione
import csv

class Command(BaseCommand):
    help = "Controlla anagrafiche"

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/controllo_anagrafiche.csv')

        with open(doc, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')
            correzioni = {}
            for r in reader:
                for k,v in r.items():
                    if v=='':
                        r[k] = None
                    if k == 'Societa':
                        r[k] = (v == 'True')
                correzioni[int(r['id'])] = r
        queryset = Anagrafica.objects.all()
        result = {}
        for ana in queryset:
            aux ={}
            auxdb = {}
            anacsv = correzioni[ana.id]
            if ana.cognome != anacsv['Cognome']:
                aux['cognome']= ana.cognome
                auxdb['cognome']=anacsv['Cognome']
            if ana.nome != anacsv['Nome']:
                aux['nome']= ana.nome
                auxdb['nome']=anacsv['Nome']
            if ana.ragione_sociale != anacsv['Ragione sociale']:
                aux['ragsocmome']= ana.ragione_sociale
                auxdb['ragsoc']=anacsv['Ragione sociale']
            if ana.societa != anacsv['Societa']:
                aux['societa']= ana.societa
                auxdb['societa']=anacsv['Societa']
            if aux:
                result[ana.id] = [aux,auxdb]
        for id,val  in result.items():
            valoridb = val[0]
            valoriaux = val[1]
            chiavi = list(valoridb.keys())
            anagrafica = Anagrafica.objects.get(id=id)
            if len(chiavi)==1 and 'societa' in chiavi:
                anagrafica.societa = valoriaux['societa']
            elif len(chiavi)==1 and 'cognome' in chiavi:
                anagrafica.cognome = valoriaux['cognome']
            elif len(chiavi) == 2 and 'cognome' in chiavi and 'nome' in chiavi:
                anagrafica.cognome = valoriaux['cognome']
                anagrafica.nome = valoriaux['nome']
            else:
                if valoriaux['societa'] is True and valoridb['societa'] is False:
                    anagrafica.societa = valoriaux['societa']
                    if 'cognome' in chiavi:
                        anagrafica.cognome = valoriaux['cognome']
                    if 'nome' in chiavi:
                        anagrafica.nome = valoriaux['nome']
                    if 'ragsocmome' in chiavi:
                        anagrafica.ragione_sociale = valoriaux['ragsoc']

            anagrafica.save()













