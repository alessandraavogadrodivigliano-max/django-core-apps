
from pathlib import Path
from django.conf import settings
import csv
import datetime
from django.apps import apps

def importa_log():
    cartella_aggiornamenti = Path(settings.BASE_DIR) / 'log'
    if not cartella_aggiornamenti.exists():
        print("ℹ️ Cartella aggiornamenti non trovata.")
        return
    file_trovati = [
        f for f in cartella_aggiornamenti.glob('*')
        if f.is_file() and not f.name.startswith('.')
    ]
    if not file_trovati:
        print("ℹ️ Nessun file da elaborare nella cartella.")
        return
    for file_path in sorted(file_trovati):
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f, quotechar='"', skipinitialspace=True, delimiter=',')
            for r in reader:
                aux_modello = r[0].split('.')
                app = aux_modello[0]
                archivio = aux_modello[1].replace('%s_' % app, '')
                modo = r[1]
                dati = r[2]
                dati_puliti = dati.replace(r'\ ', '"').replace(r' \ ', '"').replace('\\', '"')
                record = eval(dati_puliti, {"__builtins__": None}, {"datetime": datetime, "None": None})
                modello = apps.get_model(app, archivio)
                modello.aggiornaDaLog(modo,record)
        file_path.unlink()


