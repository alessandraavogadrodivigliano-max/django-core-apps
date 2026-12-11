import uuid
import threading
import base64
from django.db import models
from django.core.validators import MinLengthValidator
from safedelete.models import SafeDeleteModel
from django_currentuser.db.models import CurrentUserField
from django_currentuser.middleware import get_current_user
from safedelete.managers import SafeDeleteManager
from django.apps import apps





class BaseModel(SafeDeleteModel):
    """Modello base comune a tutte le entità del sistema."""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    ins_user = CurrentUserField(related_name='%(app_label)s_%(class)s_ins')
    mod_user = CurrentUserField(on_update=True,related_name='%(app_label)s_%(class)s_mod')
    del_user = CurrentUserField(on_delete=models.SET_NULL,related_name='%(app_label)s_%(class)s_del',null=True)
    objects = SafeDeleteManager()

    def save(self, *args, **kwargs):
        # Esegue la tua routine dell'ID SOLO se è un nuovo record
        current_user = get_current_user()
        if self._state.adding and not self.id:
            self.ins_user = current_user
        else:
            self.mod_user = current_user
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        current_user = get_current_user()
        if current_user and not current_user.is_anonymous:
            self.del_user = current_user
        return super().delete(*args, **kwargs)

    class Meta:
        abstract = True




