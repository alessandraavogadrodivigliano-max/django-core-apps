from django.core.management.base import BaseCommand
from money.models import Conto,Movimento
from django.db.models.functions import Coalesce
from django.db.models import Sum
from decimal import Decimal

class Command(BaseCommand):
    help = "Verifica saldi conti"

    def handle(self, *args, **options):
        conto_id = 'bssb72xXPyyxrK1KLZYhCA'
        if conto_id:
            conto = Conto.objects.filter(id=conto_id)[0]
            totale_incassi = conto.movimenti_principali.filter(tipo='I').aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
            print ('incassi',totale_incassi)
            totale_pagamenti = conto.movimenti_principali.filter(tipo='P').aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
            print ('pagamenti',totale_pagamenti)
            totale_trasferimenti_uscite = conto.movimenti_principali.filter(tipo='T').aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
            print('trasf_uscita',totale_trasferimenti_uscite)
            totale_trasferimenti_entrate = conto.trasferimenti_ricevuti.filter(tipo='T').aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
            print('trasf_entrata',totale_trasferimenti_entrate)
            movtrasf = Movimento.objects.filter(conto_destinazione_id=conto_id)
            totale_incassitraftentrata = movtrasf.filter(tipo='T').aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
            print('trasf_entrataaltromodo',totale_incassitraftentrata)
            saldo = totale_incassi+totale_incassitraftentrata-totale_pagamenti-totale_trasferimenti_uscite
            print ('saldo',saldo)