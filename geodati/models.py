from django.db import models
from core.models import BaseModel
from safedelete.models import SafeDeleteModel

# Create your models here.
class Nazione(BaseModel):
    code = models.CharField(unique=True, max_length=2)
    name = models.CharField(max_length=60,blank=True, null=True)
    nmbr = models.CharField(max_length=3, blank=True, null=True)
    code3 = models.CharField(max_length=3, blank=True, null=True)

    def __str__(self):
        return f"{self.name} {self.code}"

    class Meta:
        managed = True
        db_table = '"geodati"."nazione"'
        verbose_name = 'Stato'
        verbose_name_plural = 'Stati'

class Regione(BaseModel):
    zona = models.CharField(max_length=20,blank=True, null=True)
    codice = models.IntegerField(blank=True, null=True)
    nome = models.CharField(max_length=30,blank=True, null=True)
    nuts = models.CharField(max_length=128, blank=True, null=True)
    nome_locale = models.CharField(max_length=128, blank=True, null=True)
    zona_numero = models.IntegerField(blank=True, null=True)
    codice_istat = models.CharField(max_length=2, blank=True, null=True)
    ordine = models.CharField(max_length=6, blank=True, null=True)
    sigla = models.CharField(max_length=3)

    def __str__(self):
        return f"{self.nome} ({self.sigla})"

    class Meta:
        managed = True
        db_table = 'geodati"."regione'
        verbose_name = 'Regione'
        verbose_name_plural = 'Regioni'

class Comune(BaseModel):
    codice = models.CharField(max_length=50,blank=True, null=True)
    denominazione = models.CharField(max_length=60, blank=True, null=True)
    provincia = models.ForeignKey('Provincia', models.PROTECT, db_column='sigla_provincia', blank=True, null=True)
    codice_istat = models.CharField(max_length=4, blank=True, null=True)
    zona = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.denominazione} ({self.provincia.sigla})"

    class Meta:
        managed = True
        db_table = 'geodati"."comune'
        verbose_name = 'Comune'
        verbose_name_plural = 'Comuni'



class Provincia(BaseModel):
    codice = models.IntegerField(blank=True, null=True)
    regione = models.ForeignKey('Regione', models.PROTECT, db_column='regione', blank=True, null=True)
    nome = models.CharField(max_length=128, blank=True, null=True)
    nome_locale = models.CharField(max_length=128, blank=True, null=True)
    nuts = models.CharField(max_length=128, blank=True, null=True)
    codice_istat = models.CharField(max_length=3, blank=True, null=True)
    dimensione = models.TextField(blank=True, null=True)
    cap_valido = models.CharField(max_length=2, blank=True, null=True)
    sigla = models.CharField(unique=True,max_length=2)
    ordine = models.BigIntegerField(blank=True, null=True)
    auxdata = models.TextField(blank=True, null=True)
    ordine_tot = models.CharField(max_length=6, blank=True, null=True)

    def __str__(self):
        return f"{self.sigla} {self.nome}"

    class Meta:
        managed = True
        db_table = 'geodati"."provincia'
        verbose_name = 'Provincia'
        verbose_name_plural = 'Provincie'


