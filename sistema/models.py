from django.db import models

class GestioneAggiornamenti(models.Model):
    class Meta:
        managed = False  # Nessuna tabella creata nel DB!
        verbose_name = "Aggiornamento Batch"
        verbose_name_plural = "Gestione Aggiornamenti"

from django.db import models
from django.contrib.postgres.fields import ArrayField


class Contatore(models.Model):
    chiave = models.CharField("Chiave", max_length=6, unique=True, db_index=True)
    data = models.DateField(blank=True, null=True)
    numeri_liberi = ArrayField(models.BigIntegerField(blank=True,null=True),default=list,blank=True)
    contatore = models.BigIntegerField(blank=True, null=True)

    @classmethod
    def getNumero(cls, prefisso,data):
        anno = data.year
        # Utilizziamo transaction.atomic per garantire che il select_for_update funzioni
        print ('%s%s'%(prefisso,anno))
        try:
            # Usiamo cls.objects e non self.objects
            contatore_info = cls.objects.select_for_update().get(chiave='%s%s'%(prefisso,anno))
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo
            contatore_info, created = cls.objects.get_or_create(data=data, chiave='%s%s'%(prefisso,anno),defaults={'contatore': 0})
            # Applichiamo il lock subito dopo la creazione
            contatore_info = cls.objects.select_for_update().get(pk=contatore_info.pk)
        if contatore_info.numeri_liberi:
            # Ordiniamo la lista (convertendo in interi se sono stringhe numeriche, per evitare che '10' venga prima di '2')
            contatore_info.numeri_liberi.sort(key=int)
            print ('contatore_info.numeri_liberi',contatore_info.numeri_liberi.sort(key=int))
            prossimo_numero = contatore_info.numeri_liberi.pop(0)  # Rimuove e restituisce il primo elemento
            print ('prossimo_numero', prossimo_numero)
        else:
            # Se non ci sono buchi, incrementiamo il contatore principale
            contatore_info.contatore += 1
            prossimo_numero = contatore_info.contatore
        contatore_info.save()
        return prossimo_numero

    @classmethod
    def rilasciaNumero(cls, prefisso, data, numero):
        try:
            contatore_info = cls.objects.select_for_update().get(chiave='%s%s'%(prefisso,data.year))
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo (get_or_create senza lock)
            contatore_info, created = cls.objects.get_or_create(chiave='%s%s'%(prefisso,data.year),contatore=0)
            # Lo riprendiamo subito dopo applicando il lock di sicurezza
            contatore_info = cls.objects.select_for_update().get(pk=contatore_info.pk)

        # 2. Gestione del recupero del numero eliminato
        if numero == contatore_info.contatore:
            # Se eliminiamo proprio l'ultimo numero generato, basta scalare il contatore
            contatore_info.contatore -= 1
        else:
            # Se eliminiamo un numero intermedio, lo inseriamo nell'ArrayField se non è già presente
            if numero not in contatore_info.numeri_liberi:
                contatore_info.numeri_liberi.append(numero)
        contatore_info.save()


    class Meta:
        managed = True
        db_table = 'sistema"."contatore'
        verbose_name = 'Contatore'
        verbose_name_plural = 'Contatori'

