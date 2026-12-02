from django.db import models
from django.core.validators import MinLengthValidator, MaxValueValidator, MinValueValidator
from core.models import BaseModel
from safedelete.models import SafeDeleteModel
from geodati.models import Comune,Nazione
from .services.codice_fiscale import CodiceFiscaleService
from django.core.exceptions import ValidationError  # NOQA
from django.contrib.postgres.fields import ArrayField

class Anagrafica(BaseModel):
    societa =  models.BooleanField(blank=True, null=True)
    ragione_sociale = models.CharField(max_length=200,blank=True,null=True)
    codice_fiscale = models.CharField(max_length=16, unique=True,blank=True,null=True)
    partita_iva = models.CharField(max_length=13, unique=True,blank=True,null=True)
    cognome = models.CharField(max_length=100)
    nome = models.CharField(max_length=100)
    denominazione = models.CharField(max_length=200,null=True)
    denominazione_cortesia = models.CharField(max_length=200)
    sesso = models.CharField(max_length=1,choices=[("M", "Maschio"),("F", "Femmina"),],blank=True,
                             null=True,)
    data_nascita = models.DateField(null=True,blank=True,)
    comune_nascita = models.ForeignKey(Comune,null=True,blank=True,
        on_delete=models.PROTECT,related_name='nati')
    cellulare = models.CharField(max_length=30,blank=True,null=True)
    email = models.EmailField(blank=True,null=True)
    indirizzo = models.CharField(max_length=200,blank=True,null=True)
    numero_civico = models.CharField(max_length=20,blank=True,null=True)
    comune_residenza = models.ForeignKey(Comune,null=True,blank=True,
                            on_delete=models.PROTECT,related_name="residenti",)
    cap_residenza = models.CharField(max_length=5, blank=True, null=True,
                        validators=[MinLengthValidator(2, 'Il campo deve essere lungo esattamente 2 caratteri.')])
    nazione = models.ForeignKey(Nazione,null=True,blank=True,
                            on_delete=models.PROTECT,related_name="stato_residenti",)
    altri_telefoni = ArrayField(models.CharField(max_length=20, blank=True),
        default=list,blank=True,help_text="Fai clic su 'Aggiungi' per inserire più numeri di telefono.")
    altre_mail = ArrayField(models.CharField(max_length=20, blank=True),
        default=list,blank=True,help_text="Fai clic su 'Aggiungi' per inserire più email.")
    note = models.TextField(blank=True,null=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)

    def save(self, *args, **kwargs):
        if self.societa:
            self.denominazione = (f"{self.ragione_sociale}")
            self.denominazione_cortesia = (f"{self.ragione_sociale}")
        else:
            self.denominazione =  (f"{self.cognome} {self.nome}")
            self.denominazione_cortesia = (f"{self.nome} {self.cognome}")
        super().save(*args, **kwargs)

    def clean(self):
        # Esegui i controlli ereditando la logica base
        super().clean()
        codice_fiscale = self.codice_fiscale
        # inserire i controlli
        result = CodiceFiscaleService().valida(codice_fiscale)
        if result:
            raise ValidationError(result)
        # Controllo 2: Errore mirato associato a un campo specifico

    def __str__(self):
        return self.denominazione

    class Meta:
        db_table = 'rubrica"."anagrafica'
        ordering = ['denominazione']
        verbose_name = 'Anagrafica'
        verbose_name_plural = 'Anagrafiche'

class Persona(Anagrafica):
    class Meta:
        proxy = True
        verbose_name = "Persona"
        verbose_name_plural = "Persone"

    def __str__(self):
        return self.denominazione

class Societa(Anagrafica):
    class Meta:
        proxy = True
        verbose_name = "Società"
        verbose_name_plural = "Società"

    def __str__(self):
        return self.denominazione

