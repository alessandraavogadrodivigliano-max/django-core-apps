import csv
from decimal import Decimal, InvalidOperation
from django.core.management.base import BaseCommand
from django.utils.dateparse import parse_datetime
from money.models import Categoria
from pathlib import Path

class Command(BaseCommand):
    help = "Importa la gerarchia da file TSV Genropy in django-treebeard"

    def parse_bool(self, val, default=False):
        v = (val or "").strip().lower()
        if v in ("true", "t", "1", "yes"):
            return True
        if v in ("false", "f", "0", "no"):
            return False
        return default

    def parse_decimal(self, val):
        v = (val or "").strip()
        if not v:
            return None
        try:
            return Decimal(v.replace(",", "."))
        except InvalidOperation:
            return None

    def handle(self, *args, **options):
        doc = Path('/Users/ale/Desktop/DatiDaImportare/Money/categorie.csv')
        rows = []
        with open(doc, 'r', encoding='utf-8') as f:
            # Usa DictReader sfruttando l'intestazione esatta
            reader = csv.DictReader(f, delimiter=";")
            for r in reader:
                rows.append({
                    "old_id": (r.get("id") or "").strip(),
                    "parent_id": (r.get("parent_id") or "").strip(),
                    "descrizione": (r.get("child_code") or "").strip(),
                    "rendiconto": self.parse_bool(r.get("rendiconto"), default=True),
                    "gruppo_rendiconto": (r.get("gruppo_rendiconto") or "").strip() or None,
                    "old_riclass_id": (r.get("riclassificazione_id") or "").strip() or None,
                    "ordine": int(r["_row_count"]) if (r.get("_row_count") or "").strip().isdigit() else 0,
                    "level": int(r["level"]) if (r.get("level") or "").strip().isdigit() else 0,
                    "ins_ts": parse_datetime((r.get("__ins_ts") or "").strip()),
                    "mod_ts": parse_datetime((r.get("__mod_ts") or "").strip()),
                })

        # Ordina per livello (padri prima dei figli) e poi per _row_count
        rows.sort(key=lambda x: (x["level"], x["ordine"]))

        created_nodes = {}

        for item in rows:
            parent_id = item.pop("parent_id")
            item.pop("level")  # Gestito in automatico da Treebeard

            parent_node = created_nodes.get(parent_id)

            if parent_node:
                new_node = parent_node.add_child(**item)
            else:
                new_node = Categoria.add_root(**item)

            created_nodes[item["old_id"]] = new_node

        self.stdout.write(self.style.SUCCESS(f"Importati con successo {len(created_nodes)} nodi."))

