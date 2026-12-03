import uuid
import threading
import base64
from django.db import models
from django.core.validators import MinLengthValidator
from safedelete.models import SafeDeleteModel
from django_currentuser.db.models import CurrentUserField
from django_currentuser.middleware import get_current_user
from safedelete.managers import SafeDeleteManager





class BaseModel(SafeDeleteModel):
    """Modello base comune a tutte le entità del sistema."""
    id = models.CharField(primary_key=True, max_length=22, blank=True, editable=False,
            validators=[MinLengthValidator(22, 'Il campo deve essere lungo esattamente 22 caratteri.')])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    ins_user = CurrentUserField(related_name='%(app_label)s_%(class)s_ins')
    mod_user = CurrentUserField(on_update=True,related_name='%(app_label)s_%(class)s_mod')
    del_user = CurrentUserField(on_delete=models.SET_NULL,related_name='%(app_label)s_%(class)s_del',null=True)
    objects = SafeDeleteManager()

    def newPkeyValue(self):
        uid = uuid.uuid1()
        thr = threading.get_ident()
        uidb = uuid.uuid3(uid, str(thr)).bytes
        uidb64 = base64.urlsafe_b64encode(uidb).decode()[0:22]
        return uidb64.replace('-', '_')

    def save(self, *args, **kwargs):
        # Esegue la tua routine dell'ID SOLO se è un nuovo record
        print (self._state.adding,self.id)
        if self._state.adding and not self.id:
            self.id = self.newPkeyValue()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        current_user = get_current_user()
        if current_user and not current_user.is_anonymous:
            self.del_user = current_user
        return super().delete(*args, **kwargs)

    class Meta:
        abstract = True




