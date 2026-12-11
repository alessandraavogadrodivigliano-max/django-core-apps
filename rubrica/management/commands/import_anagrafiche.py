from pathlib import Path
from django.core.management.base import BaseCommand
import csv
from rubrica.models import Anagrafica
from geodati.models import Comune,Nazione
import ast
import re

class Command(BaseCommand):
    help = "Importa Autori"

    def converti_mv(self,mv):
        result = {}
        stringa = mv.replace('<GenRoBag>','').replace('</GenRoBag>','')
        if stringa.strip() == '':
            return result
        stringa_corretta = re.sub(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*:", r'"\1":', stringa)

        #def correggi_valori(match):
        #    valore = match.group(1).strip()
        #    if valore.isdigit():  # Se è un numero intero
        #        return f":{valore}"
        #    elif valore == "None":  # Se è None di Python
        #        return ":None"
        #    else:  # Altrimenti è una stringa (es. Cellulare, Si, 333 3649186)
        #        return f':"{valore}"'
#
        #stringa_corretta = re.sub(r":\s*([^\{\},:]+)\s*(?=[,}])", correggi_valori, stringa_corretta)
        result = ast.literal_eval(stringa_corretta)
        return result

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Rubrica/anagrafiche.csv')
        mappa_comuni = {obj.denominazione: obj for obj in Comune.objects.all()}
        mappa_nazioni =  {obj.code: obj for obj in Nazione.objects.all()}
        with open(doc, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f,quotechar='"',skipinitialspace=True,delimiter=';')
            records = []
            for n,row in enumerate(reader):
                record = {}
                lista_telefoni = []
                lista_mail = []
                if row['societa'] == 't':
                    record['societa'] = True
                    record['ragione_sociale'] = row['ragione_sociale'].replace('\n','').replace('\t','').replace('\r','').strip()
                    record['partita_iva'] = row['partita_iva'] if row['partita_iva'] else None
                else:
                    record['societa'] = False
                    if not row['cognome']:
                        record['cognome'] = row['ragione_sociale'].replace(row['nome'],'').strip()
                    else:
                        record['cognome'] = row['cognome'].replace('\n','').replace('\t','').replace('\r','').strip()
                    record['nome'] = row['nome'].replace('\n','').replace('\t','').replace('\r','')
                    record['codice_fiscale'] = row['codice_fiscale']  if row['codice_fiscale'] else None
                    record['sesso'] = row['sesso'] if row['sesso'] else None
                    record['data_nascita'] = row['data_nascita'] if row['data_nascita'] else None
                    record['comune_nascita'] = mappa_comuni[row['luogo_nascita'].title()]if row['luogo_nascita'] else None
                old_telefono = row['telefono'] if row['telefono'] else None
                record['cellulare'] = None
                if old_telefono:
                    if old_telefono[0] == 0:
                        lista_telefoni.append(old_telefono)
                    else:
                        record['cellulare'] = row['telefono'].strip()
                telefoniDict = self.converti_mv(row['telefono_mv'])
                for k,v in telefoniDict.items():
                    numero = v['val']
                    if numero:
                        if isinstance(numero,int):  # Se è un numero intero
                            numero = str(numero)
                        if numero[0] == '0':
                            lista_telefoni.append(numero)
                        else:
                            if record['cellulare']:
                                if record['cellulare'] != numero:
                                    lista_telefoni.append(numero)
                            else:
                                record['cellulare'] = numero
                if lista_telefoni:
                    record['altri_telefoni'] = lista_telefoni
                record['email'] = row['email']
                emailDict =  self.converti_mv(row['email_mv'])
                for k, v in emailDict.items():
                    email = v['val']
                    if record['email']:
                        if record['email'] != email:
                            lista_mail.append(numero)
                        else:
                            record['email'] = email
                if lista_mail:
                    record['ltre_mail'] = lista_mail
                record['indirizzo'] = row['indirizzo'] if row['indirizzo'] else None
                record['numero_civico'] = row['numero_civico']
                record['comune_residenza'] = mappa_comuni[row['localita'].title()] if row['localita'] else None
                record['cap_residenza'] = row['cap'] if row['cap'] else None
                record['nazione'] = mappa_nazioni[row['nazione']] if row['nazione'] else None
                record['note'] = row['note'] if row['note'] else None
                record['old_id']  = row['id'] if row['id'] else None
                records.append(record)
            istanzes = [Anagrafica(**dati) for dati in records]
            for istance in istanzes:
                Anagrafica.save(istance)
        return