from django.db import models

class GestioneAggiornamenti(models.Model):
    class Meta:
        managed = False  # Nessuna tabella creata nel DB!
        verbose_name = "Aggiornamento Batch"
        verbose_name_plural = "Gestione Aggiornamenti"

