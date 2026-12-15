import uuid
import threading
import base64
from django.db import models,transaction
from django_currentuser.db.models import CurrentUserField
from django.core.validators import MinLengthValidator
from core.models import BaseModel
from sistema.models import Contatore
from decimal import Decimal
from django.db.models.functions import Coalesce
from datetime import date, timedelta
from django.db.models import Sum, Q, Window, F, Case, When, Value, DecimalField
from django.contrib.postgres.fields import ArrayField
from django.db.models.expressions import RawSQL
from django.contrib.auth import get_user_model
from django.utils.translation.reloader import translation_file_changed
from rubrica.models import Anagrafica
from treebeard.mp_tree import MP_Node,MP_NodeManager, MP_NodeQuerySet
from datetime import date

class CategoriaQuerySet(MP_NodeQuerySet):

    def _set_attiva_cascata(self, stato: bool):
        paths = list(self.values_list("path", flat=True))
        if not paths:
            return 0
        query = models.Q()
        for p in paths:
            query |= models.Q(path__startswith=p)
        return self.model.objects.filter(query).update(attiva=stato)

    def delete(self):
        updated_count = self._set_attiva_cascata(False)
        return updated_count, {self.model._meta.label: updated_count}

    def undelete(self):
        return self._set_attiva_cascata(True)


class CategoriaManager(MP_NodeManager):
    def get_queryset(self):
        return CategoriaQuerySet(self.model, using=self._db)

class CategoriaAttivaManager(CategoriaManager):
    def get_queryset(self):
        return super().get_queryset().filter(attiva=True)

class Categoria(MP_Node):
    # Campi identificativi e gerarchia legacy
    old_id = models.CharField("ID Originale", max_length=22, unique=True, db_index=True)
    descrizione = models.CharField("Descrizione", max_length=255)
    # Campi contabili e di stato
    rendiconto = models.BooleanField("Rendiconto", default=True)
    gruppo_rendiconto = models.CharField("Gruppo Rendiconto", max_length=100, blank=True, null=True)
    riclass_id = models.CharField("ID Riclassificazione", max_length=50, blank=True, null=True)
    old_riclass_id = models.CharField("ID Riclassificazione", max_length=22, blank=True, null=True)
    attiva = models.BooleanField("Attiva", default=False)
    # Metadati
    ordine = models.IntegerField("Ordine", default=0)
    ins_user = models.CharField("Utente Inserimento", max_length=100, blank=True, null=True)
    ins_ts = models.DateTimeField("Data Inserimento", blank=True, null=True)
    mod_ts = models.DateTimeField("Data Modifica", blank=True, null=True)
    del_ts = models.DateTimeField("Data Cancellazione", blank=True, null=True)
    # Mantiene l'ordinamento originale del tuo sistema
    node_order_by = ["ordine", "descrizione"]
    objects = CategoriaManager()
    attive = CategoriaAttivaManager()

    def delete(self, using=None, keep_parents=False):
        # Disattiva il nodo corrente e tutti i suoi discendenti in un'unica query SQL
        Categoria.objects.filter(path__startswith=self.path).update(attiva=False)
        self.attiva = False

    def undelete(self, riattiva_antenati=True):
        # Riattiva il nodo corrente e tutti i suoi discendenti
        Categoria.objects.filter(path__startswith=self.path).update(attiva=True)
        # Opzionale ma consigliato: riattiva anche le cartelle padre se erano disattivate
        if riattiva_antenati:
            self.get_ancestors().update(attiva=True)
        self.attiva = True

    def percorso_completo(self, separatore="/"):
        # Prende tutti gli antenati in ordine dall'alto verso il basso + il nodo stesso
        antenati = list(self.get_ancestors().values_list("descrizione", flat=True))
        antenati.append(self.descrizione)
        return separatore.join(filter(None, antenati))

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        User = get_user_model()
        records = []
        for old_record in old_records:
            old_id = (old_record.get("id") or "").strip()
            if not old_id:
                return None
            del_ts = (old_record.get("__del_ts") or "").strip()
            parent_old_id = (old_record.get("parent_id") or "").strip()
            campi_dati = {
                "descrizione": (old_record.get("child_code") or "").strip(),
                "ordine": int(old_record["_row_count"]) if str(old_record.get("_row_count", "")).isdigit() else 0,
                "rendiconto": str(old_record.get("rendiconto", "true")).lower() in ("true", "t", "1"),
                "gruppo_rendiconto": (old_record.get("gruppo_rendiconto") or "").strip() or None,
                "riclass_id": (old_record.get("riclassificazione_id") or "").strip() or None,
                "attiva": False if del_ts else True,}
            esistente = cls.objects.filter(old_id=old_id).first()
            nuovo_padre = cls.objects.filter(old_id=parent_old_id).first()
            if esistente:
                # 1. Aggiorna i campi descrittivi/contabili
                for campo, valore in campi_dati.items():
                    setattr(esistente, campo, valore)
                esistente.save()
                padre_attuale = esistente.get_parent()
                if nuovo_padre and padre_attuale != nuovo_padre:
                    esistente.move(nuovo_padre, pos="sorted-child" if cls.node_order_by else "last-child")
                elif not nuovo_padre and padre_attuale is not None:
                    # È diventata una root
                    prima_root = cls.get_first_root_node()
                    if prima_root and prima_root != esistente:
                        esistente.move(prima_root, pos="sorted-sibling" if cls.node_order_by else "last-sibling")
                return esistente
            else:
                # Crea il nuovo nodo nell'albero
                campi_dati["old_id"] = old_id
                if nuovo_padre:
                    return nuovo_padre.add_child(**campi_dati)
                else:
                    return cls.add_root(**campi_dati)

    def __str__(self):
        return self.descrizione

    class Meta:
        managed = True
        db_table = 'money"."categoria'
        verbose_name = "Categoria"
        verbose_name_plural = "Categorie"
        # Ordina per nome di default, ma vedremo come ordinarle gerarchicamente nell'admin
        ordering = ['descrizione']

class Soggetto(BaseModel):
    denominazione = models.CharField(max_length=60)
    anagrafica = models.ForeignKey('rubrica.Anagrafica', models.PROTECT, blank=True, null=True)
    categoria_abituale = models.ForeignKey('Categoria', models.PROTECT, blank=True, null=True,limit_choices_to={"attiva": True, "numchild": 0},
                                           verbose_name="Categoria abituale")
    old_id = models.CharField(max_length=22, unique=True, null=True)

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        User = get_user_model()
        mappa_anagrafiche = {obj.old_id: obj for obj in Anagrafica.objects.all()}
        mappa_categorie = {obj.old_id: obj for obj in Categoria.objects.all()}
        records = []
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                record = {}
                record['old_id'] = old_record['id']
                record['denominazione'] = old_record['denominazione'].strip()
                if old_record['anagrafica_id']:
                    record['anagrafica'] = mappa_anagrafiche[old_record['anagrafica_id']]
                if old_record['categoria_abituale_id']:
                    record['categoria_abituale'] = mappa_categorie[old_record['categoria_abituale_id']]
                records.append(record)
            else:
                print ('Cancellazione mettendo deleted??')
        istanzes = [cls(**dati) for dati in records]
        for istance in istanzes:
            cls.save(istance)

    def __str__(self):
        return f"{self.denominazione}"

    class Meta:
        managed = True
        db_table = 'money"."soggetto'
        verbose_name = 'Soggetto'
        verbose_name_plural = 'Soggetti'
        ordering = ['denominazione']


#class ContoQuerySet(models.QuerySet):
#    def con_saldo(self):
#        """
#        Calcola il saldo totale usando SQL nativo per evitare conflitti di JOIN.
#        Garantisce compatibilità totale, nessun errore di compilazione e ordinamento perfetto.
#        """
#        sql_singolo_conto = """
#            COALESCE((SELECT SUM(importo) FROM money.movimento
#                    WHERE money.movimento.conto_id = money.conto.id AND tipo = 'I'), 0.00) +
#            COALESCE((SELECT SUM(importo) FROM money.movimento
#                    WHERE money.movimento.conto_destinazione_id = money.conto.id), 0.00) -
#            COALESCE((SELECT SUM(importo) FROM money.movimento
#                    WHERE money.movimento.conto_id = money.conto.id AND tipo = 'P'), 0.00) -
#            COALESCE((SELECT SUM(importo) FROM money.movimento
#                    WHERE money.movimento.conto_id = money.conto.id AND tipo = 'T'), 0.00) """
#
#
#        sql_conto_piu_appoggiati = """
#            COALESCE((
#                SELECT SUM(importo) FROM money.movimento
#                WHERE (money.movimento.conto_id = money.conto.id OR money.movimento.conto_id IN (SELECT c_app.id FROM money.conto c_app WHERE c_app.conto_appoggio_id = conto.id))
#                AND tipo = 'I'
#            ), 0.00) +
#            COALESCE((
#                SELECT SUM(importo) FROM money.movimento
#                WHERE (money.movimento.conto_destinazione_id = money.conto.id OR money.movimento.conto_destinazione_id IN (SELECT c_app.id FROM money.conto c_app WHERE c_app.conto_appoggio_id = conto.id))
#            ), 0.00) -
#            COALESCE((
#                SELECT SUM(importo) FROM money.movimento
#                WHERE (money.movimento.conto_id = money.conto.id OR money.movimento.conto_id IN (SELECT c_app.id FROM money.conto c_app WHERE c_app.conto_appoggio_id = conto.id))
#                AND (tipo = 'P' OR tipo = 'T')
#            ), 0.00)
#        """
#        return self.annotate(_saldo_calcolato=RawSQL(sql_singolo_conto, []),
#                _saldo_reale_complessivo=RawSQL(sql_conto_piu_appoggiati, []))
#
class Conto(BaseModel):
    codice = models.CharField(max_length=15)
    conto_appoggio = models.ForeignKey('self', models.DO_NOTHING, blank=True, null=True)
    denominazione = models.CharField(max_length=50)
    chiuso = models.BooleanField(blank=True, null=True, default=False)
    tipo = models.ForeignKey('TipoConto', models.DO_NOTHING, blank=True, null=True)
    old_id = models.CharField(max_length=22, blank=True,null=True)
    #objects = ContoQuerySet.as_manager()

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        User = get_user_model()
        mappa_tipi_conto = {obj.old_id: obj for obj in TipoConto.objects.all()}
        mappa_conti = {obj.old_id: obj for obj in cls.objects.all()}
        records = []
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                record = {}
                record['old_id'] = old_record['id']
                record['created_at'] = old_record['__ins_ts']
                record['updated_at'] = old_record['__mod_ts']
                record['deleted'] = old_record['__del_ts']
                record['codice'] = old_record['codice'].strip()
                if old_record['conto_appoggio_id']:
                    record['conto_appoggio'] = mappa_conti[old_record['conto_appoggio_id']]
                record['denominazione'] = old_record['descrizione'].strip()
                record['chiuso'] = True if old_record['chiuso'] == 't' else False
                record['tipo'] = mappa_tipi_conto[old_record['tipo_id']]
                records.append(record)
            else:
                print ('Cancellazione mettendo deleted??')
        istanzes = [cls(**dati) for dati in records]
        for istance in istanzes:
            cls.save(istance)





    def __str__(self):
        # Se il nome è presente (caso normale), mostra il nome reale nel breadcrumb e ovunque
        if self.denominazione:
            return str(self.denominazione)

        # Fallback di sicurezza solo se l'oggetto è completamente vuoto o in creazione
        return f"Nuovo Conto ({self.pk})" if self.pk else "Nuovo Conto"



    def calcola_saldo(self) -> Decimal:
        if hasattr(self, '_saldo_calcolato'):
            return self._saldo_calcolato

    def calcola_saldo_reale(self) -> Decimal:
        if hasattr(self, '_saldo_reale_complessivo'):
            return self._saldo_reale_complessivo


    @property
    def saldo(self) -> Decimal:
        """Consente di accedere al saldo come se fosse un normale attributo: conto.saldo"""
        return self.calcola_saldo()

    @property
    def saldo_reale(self) -> Decimal:
        """Consente di accedere al saldo come se fosse un normale attributo: conto.saldo"""
        return self.calcola_saldo_reale()

    def get_date_settimana_corrente(self):
        """Restituisce la data di inizio (Lunedì) e fine (Domenica) della settimana attuale"""
        oggi = date.today()
        lunedi = oggi - timedelta(days=oggi.weekday())
        domenica = lunedi + timedelta(days=6)
        return lunedi, domenica

    def ottieni_estratto_conto(self, data_inizio=None, data_fine=None):
        """
        Restituisce i movimenti legati a questo conto, calcolando il saldo progressivo.
        Se non vengono passate le date, usa quelle della settimana corrente.
        """
        if not data_inizio or not data_fine:
            data_inizio, data_fine = self.get_date_settimana_corrente()

        # Filtriamo i movimenti nell'intervallo di date che coinvolgono questo conto
        movimenti = Movimento.objects.filter(
            Q(conto=self) | Q(conto_destinazione=self)
        ).filter(data__range=[data_inizio, data_fine])

        valore_impatto = Case(
            When(tipo='I', conto=self, then=F('importo')),
            When(tipo='T', conto_destinazione=self, then=F('importo')),
            When(tipo='P', conto=self, then=-F('importo')),
            When(tipo='T', conto=self, then=-F('importo')),
            default=Value(Decimal('0.00')),
            output_field=DecimalField(max_digits=10, decimal_places=2)
        )

        return movimenti.annotate(
            impatto=valore_impatto,
            saldo_progressivo=Window(
                expression=Sum('impatto'),
                order_by=[F('data').asc(), F('id').asc()])).order_by('data', 'id')

    class Meta:
        managed = True
        db_table = '"money"."conto"'
        verbose_name = 'Conto'
        verbose_name_plural = 'Conti'

class Mese(BaseModel):
    anno = models.CharField(max_length=4,validators=[MinLengthValidator(4, 'Il campo deve essere lungo esattamente 4 caratteri.')])
    mese = models.CharField(max_length=2, blank=True, null=True,validators=[MinLengthValidator(2, 'Il campo deve essere lungo esattamente 2 caratteri.')])
    chiave = models.CharField(max_length=7, blank=True, null=True)
    da_elaborare = models.BooleanField(blank=True, null=True)
    chiuso = models.BooleanField(blank=True, null=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)

    def __str__(self):
        return f"{self.anno} {self.mese}"

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        records = []
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                record ={}
                record['anno'] = old_record['anno'].strip()
                record['mese'] = old_record['mese'].strip()
                record['da_elaborare'] = old_record['da_elaborare']
                record['chiuso'] = old_record['chiuso']
                record['old_id'] = old_record['id']
                records.append(record)
            else:
                print ('Cancellazione mettendo deleted??')
        istanzes = [cls(**dati) for dati in records]
        for istance in istanzes:
            cls.save(istance)


    class Meta:
        managed = True
        db_table = '"money"."mese"'
        verbose_name = 'Mese'
        verbose_name_plural = 'Mesi'

    def save(self, *args, **kwargs):
        if not self.chiave:
            self.chiave ='%s-%s'%(self.anno,self.mese)
        super().save(*args, **kwargs)


    @classmethod
    def getMese(cls, data):
        try:
            # Usiamo cls.objects e non self.objects
            anno = str(data.year)
            mese = '%02d' % data.month
            chiave = '%s%s'%(anno,mese)
            mese_info = cls.objects.select_for_update().get(chiave=chiave)
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo
            mese_info, created = cls.objects.get_or_create(chiave=chiave, defaults={'anno': anno, 'mese': mese,'da_elaborare':True,'chiuso':False})
            # Applichiamo il lock subito dopo la creazione
            mese_info = cls.objects.select_for_update().get(pk=mese_info.pk)
        mese_info.da_elaborare = True
        mese_info.save()
        return mese_info

    @classmethod
    def aggiornaStato(cls, data, numero):
        try:
            giorno_info = cls.objects.select_for_update().get(data=data)
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo (get_or_create senza lock)
            giorno_info, created = cls.objects.get_or_create(data=data, contatore=0)
            # Lo riprendiamo subito dopo applicando il lock di sicurezza
            giorno_info = cls.objects.select_for_update().get(pk=giorno_info.pk)
            # 2. Gestione del recupero del numero eliminato
        if numero == giorno_info.contatore:
            # Se eliminiamo proprio l'ultimo numero generato, basta scalare il contatore
            giorno_info.contatore -= 1
        else:
            # Se eliminiamo un numero intermedio, lo inseriamo nell'ArrayField se non è già presente
            if numero not in giorno_info.numeri_liberi:
                giorno_info.numeri_liberi.append(numero)
        giorno_info.save()

class Riconciliazione(models.Model):
    contatore = models.CharField(max_length=150)
    data = models.DateField(verbose_name="Dal", blank=True, null=True)
    descrizione =  models.CharField(max_length=40, blank=True, null=True)
    dal = models.DateField(verbose_name="Dal", blank=True, null=True)
    al = models.DateField(verbose_name="al", blank=True, null=True)
    conto = models.ForeignKey(Conto, on_delete=models.PROTECT, verbose_name="Conto di Regolazione Finanziaria",
                                       help_text="Il conto su cui passerà l'estratto conto complessivo")
    note = models.TextField(blank=True, null=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        mappa_Conti = {obj.old_id: obj for obj in Conto.objects.all()}
        records = []
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                record = {}
                record['data'] = date.fromisoformat(old_record['al'])
                record['dal'] = date.fromisoformat(old_record['dal'])
                record['al'] = date.fromisoformat(old_record['al'])
                record['descrizione'] = old_record['descrizione']
                record['conto'] =  mappa_Conti[old_record['conto_id']]
                record['old_id'] = old_record['id']
                records.append(record)
            else:
                print('Cancellazione mettendo deleted??')
        istanzes = [cls(**dati) for dati in records]
        for istance in istanzes:
            cls.save(istance)

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if not self.contatore:
                print (self.data)
                contatore = Contatore.getNumero('RC',self.data)
                self.contatore = '%s.%s' % (self.data.year, str(contatore).zfill(5))
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            if self.contatore:
                numero = self.contatore[-6:]
                Contatore.rilasciaNumero('RC',self.data,self.contatore)
            super().delete(*args, **kwargs)

    class Meta:
        managed = True
        db_table = 'money"."riconciliazione' #ex riconciliazione
        verbose_name = "Riconciliazione"
        verbose_name_plural = "Riconciliazioni"

#class DistintaAccorpamento(models.Model):
#    nome = models.CharField(max_length=150)
#    data = models.DateField(verbose_name="Data Addebito/Accredito")
#    conto_addebito = models.ForeignKey(Conto, on_delete=models.PROTECT, verbose_name="Conto di Regolazione Finanziaria",
#        help_text="Il conto su cui passerà l'estratto conto complessivo")
#    old_id = models.CharField(max_length=22, unique=True, null=True)
#
#    class Meta:
#        managed = True
#        db_table = 'money"."distinta_accorpamento' #ex riconciliazione
#        verbose_name = "Accorpamento Movimenti"
#        verbose_name_plural = "Accorpamenti Movimenti"
#
#    def __str__(self):
#        return f"{self.nome} del {self.data} ({self.conto_addebito.denominazione})"
#
#    @property
#    def totale_accorpato(self) -> Decimal:
#        """Calcola in tempo reale la somma dei micro-movimenti inclusi"""
#
#        return self.movimenti_inclusi.aggregate(
#            tot=Coalesce(Sum('importo'), Decimal('0.00')))['tot']

class Movimento(models.Model):
    TIPO_CHOICES = [('I', 'INCASSO'), ('P', 'PAGAMEMTO'), ('T', 'TRASFERIMENTO'), ]
    contatore = models.CharField(max_length=14, blank=True, null=True)
    data = models.DateField()
    tipo = models.CharField(max_length=1, choices=TIPO_CHOICES)
    conto = models.ForeignKey('Conto',models.PROTECT,related_name='movimenti_principali',verbose_name="Conto",db_index=True)
    conto_trasferimento = models.ForeignKey(Conto,on_delete=models.PROTECT,related_name='trasferimenti_ricevuti',null=True,blank=True,
        verbose_name="Conto di Destinazione (Ricevente)",db_index=True)
    soggetto = models.ForeignKey('Soggetto', models.PROTECT, blank=True, null=True)
    mese = models.ForeignKey('Mese', models.PROTECT, blank=True, null=True)
    segno = models.BigIntegerField(blank=True, null=True)
    importo = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    riconciliazione = models.ForeignKey(Riconciliazione,on_delete=models.SET_NULL,null=True,blank=True,related_name='movimenti_riconciliati',
        verbose_name="Riconciliato in") #ex riconciliazione

    note = models.TextField(blank=True, null=True)
    old_conto_id = models.CharField(max_length=22, blank=True, null=True)
    old_conto_destinazione_id = models.CharField(max_length=22, blank=True, null=True)
    old_soggetto_id = models.CharField(max_length=22, blank=True, null=True)
    old_mese_id = models.CharField(max_length=22, blank=True, null=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)
    old_riconciliazione_id = models.CharField(max_length=22,  blank=True, null=True)

    def __str__(self):
        return ""

    class Meta:
        managed = True
        db_table = '"money"."movimento"'
        verbose_name = 'Movimenti'
        verbose_name_plural = 'Movimento'

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        records = []
        mappa_Soggetti = {obj.old_id: obj for obj in Soggetto.objects.all()}
        mappa_Conti = {obj.old_id: obj for obj in Conto.objects.all()}
        mappa_Mesi = {obj.old_id: obj for obj in Mese.objects.all()}
        mappa_riconciliazioni = {obj.old_id: obj for obj in Riconciliazione.objects.all()}
        trasferimenti = {}
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                if old_record['trasferimento_id']:
                    if old_record['trasferimento_id'] not in trasferimenti.keys():
                        trasferimenti[old_record['trasferimento_id']] = []
                    trasferimenti[old_record['trasferimento_id']].append(old_record)

                record ={}
                record['contatore'] = old_record['contatore'].strip()
                record['tipo'] = old_record['tipo'].strip()
                data_mov = old_record['data'].strip().split('-')
                record['data'] = date(int(data_mov[0]), int(data_mov[1]), int(data_mov[2]))
                record['conto'] = mappa_Conti[old_record['conto_id']]
                record['soggetto'] = mappa_Soggetti[old_record['soggetto_id']] if old_record['soggetto_id'] else None
                record['mese'] = mappa_Mesi[old_record['mese_id']]
                record['segno'] = old_record['segno']
                record['importo'] = old_record['valore']
                if old_record['riconciliazione_id']:
                    record['accorpamento'] = mappa_riconciliazioni[old_record['riconciliazione_id']] if old_record[
                        'riconciliazione_id'] else None
                if old_record['conto_trasferimento_id']:
                    record['conto_destinazione'] = mappa_Conti[old_record['conto_trasferimento_id']]
                record['note'] = old_record['note']
                record['old_conto_id'] = old_record['conto_id']
                record['old_soggetto_id'] = old_record['soggetto_id']
                record['old_mese_id'] = old_record['mese_id']
                record['old_riconciliazione_id'] = old_record['riconciliazione_id'] if old_record['riconciliazione_id'] else None
                records.append(record)
            else:
                print ('Cancellazione mettendo deleted??')
        print (trasferimenti)
        #istanzes = [cls(**dati) for dati in records]
        #for istance in istanzes:
        #    cls.save(istance)


    def calcola_saldoalmovimento(self) -> Decimal:
        """
        Mantiene la compatibilità con il tuo vecchio codice se chiami il metodo
        su una singola istanza (es. conto.calcola_saldo()), ma usa il valore
        ottimizzato se è già stato calcolato dal database.
        """

        # Fallback (il tuo codice originale) per sicurezza se chiami il metodo su un singolo oggetto isolato
        incassi = Movimento.objects.filter(tipo='I',contatore__lte=self.contatore,conto_id=self.conto_id).aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
        pagamenti = Movimento.objects.filter(tipo='P',contatore__lte=self.contatore,conto_id=self.conto_id).aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
        tr_inviati = Movimento.objects.filter(tipo='T',contatore__lte=self.contatore,conto_id=self.conto_id).aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
        tr_ricevuti = Movimento.objects.filter(tipo='T',contatore__lte=self.contatore,conto_destinazione_id=self.conto_id).aggregate(totale=Coalesce(Sum('importo'), Decimal('0.00')))['totale']
        return (incassi + tr_ricevuti) - (pagamenti + tr_inviati)

    @property
    def saldoalmovimento(self) -> Decimal:
        """Consente di accedere al saldo come se fosse un normale attributo: conto.saldo"""
        return self.calcola_saldoalmovimento()

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk is None or self.contatore is None:
                prossimo_numero = Giorno.getNumero(self.data)
                self.contatore = '%04i%02i%02i' % (self.data.year, self.data.month, self.data.day) + str(prossimo_numero).zfill(6)
                self.segno = 1 if self.tipo == 'I' else -1
                if not self.mese:
                    self.mese = Mese.getMese(self.data)
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        with transaction.atomic():
            if self.contatore:
                numero = self.contatore[-6:]
                Giorno.rilasciaNumero(data=self.data,numero=numero)
            super().delete(*args, **kwargs)



#lass MovimentoInlineProxy(Movimento):

#   """Proxy model utilizzato esclusivamente per l'estratto conto unificato nell'inline"""
#   class Meta:
#       proxy = True

#lass EstrattoContoProxy(Movimento):
#   _safedelete_policy = HARD_DELETE
#   class Meta:
#       proxy = True
#       verbose_name = "Movimento"
#       verbose_name_plural = "Movimenti"




class CategoriaMovimento(models.Model):
    movimento = models.ForeignKey('Movimento', models.CASCADE)
    categoria = models.ForeignKey(Categoria, models.PROTECT,limit_choices_to={"attiva": True},)
    importo = models.DecimalField()
    note = models.TextField(blank=True, null=True)

    class Meta:
        managed = True
        db_table = '"money"."categoria_movimento"'

    def __str__(self):
        # Forza il ritorno a stringa vuota: questo eliminerà per sempre il testo "I - 10" dalla tabella!
        return ""

class Trasferimento(BaseModel):
    contatore = models.CharField(max_length=14, blank=True, null=True)
    data = models.DateField()
    conto_da = models.ForeignKey('Conto',models.PROTECT,related_name='trasferimenti_negativi',verbose_name="Conto",db_index=True)
    conto_a = models.ForeignKey(Conto,on_delete=models.PROTECT,related_name='trasferimenti_positivi',null=True,blank=True,
        verbose_name="Conto di Destinazione (Ricevente)",db_index=True)
    mese = models.ForeignKey('Mese', models.PROTECT, blank=True, null=True)
    importo = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    note = models.TextField(blank=True, null=True)
    old_conto_da_id = models.CharField(max_length=22, blank=True, null=True)
    old_conto_a_id = models.CharField(max_length=22, blank=True, null=True)
    old_mese_id = models.CharField(max_length=22, blank=True, null=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)
    old_riconciliazione_id = models.CharField(max_length=22,  blank=True, null=True)
    class Meta:
        managed = True
        db_table = '"money"."trasferimento"'
        verbose_name = "Trasferimento"
        verbose_name_plural = "Trasferimenti"

class TipoConto(BaseModel):
    codice = models.CharField(max_length=15,unique=True)
    descrizione = models.CharField(max_length=40,unique=True)
    old_id = models.CharField(max_length=22, unique=True, null=True)
    disponibilita = models.BooleanField()
    is_tabellina = True

    @classmethod
    def aggiornaDaLog(cls, modo, record):
        User = get_user_model()
        if modo == 'I' or modo == 'M':
            record['old_id'] = record['id']
            del record['id']
            del record['giorni_visualizzati']
            del record['riconciliazione']
            dati_puliti = {}
            for k, v in record.items():
                if k == '__ins_ts':
                    dati_puliti['created_at'] = v
                elif k == '__mod_ts':
                    dati_puliti['updated_at'] = v
                elif k == '__del_ts':
                    dati_puliti['deleted'] = v
                elif k == '__ins_user':
                    if not v:
                        dati_puliti['ins_user'] = User.objects.get(username='ale')
                elif k == 'mod_user_id':
                    dati_puliti['mod_user'] = User.objects.get(username='ale')
                elif k == 'del_user_id':
                    dati_puliti['del_user'] = User.objects.get(username='ale')
                elif k == 'codice':
                    dati_puliti['codice'] = v.strip()
                elif k == 'disponibilita':
                    record['disponibilita'] = True if v == 't' else False
                else:
                    dati_puliti[k] = v
            record_id = None
            if modo == 'M':
                record = cls.objects.get(old_id=dati_puliti['old_id'])
                record_id =record.id
            istanza, creato = cls.objects.update_or_create(id=record_id, defaults=dati_puliti)
        else:
            record = cls.objects.get(old_id=record['old_id'])
            eliminati, dettagli = cls.objects.filter(id=record.id).delete()

    def __str__(self):
        return f"{self.descrizione}"

    class Meta:
        managed = True
        db_table = 'money"."tipo_conto'
        verbose_name = 'Tipo Conto'
        verbose_name_plural = 'Tipi Conto'

class TabellinaMoney(models.Model):
    nome_tabella = models.CharField(max_length=255)
    slug_modello = models.CharField(max_length=255)
    class Meta:
        managed = False  # Dice a Django di NON creare questa tabella nel DB reale
        verbose_name = "Tabella di Servizio Money"
        verbose_name_plural = "Tabelle di Servizio Money"


class Giorno(models.Model):
    data = models.DateField(blank=True, null=True)
    numeri_liberi = ArrayField(models.BigIntegerField(blank=True,null=True),default=list,blank=True)
    contatore = models.BigIntegerField(blank=True, null=True)

    class Meta:
        managed = True
        db_table = '"money"."giorno"'
        verbose_name = 'Giorno movimento'
        verbose_name_plural = 'Giorni movimento'

    @classmethod
    def aggiornaDaLog(cls, modo, old_records):
        records = []
        for old_record in old_records:
            if modo == 'I' or modo == 'M':
                record = {}
                record['data'] = old_record['data']
                record['contatore'] = old_record['contatore']
                if old_record['numeri_liberi']:
                    record['numeri_liberi'] = old_record['numeri_liberi'].split(',')
                records.append(record)
            else:
                print('Cancellazione mettendo deleted??')
        istanzes = [cls(**dati) for dati in records]
        for istance in istanzes:
            cls.save(istance)

    @classmethod
    def getNumero(cls, data):
        # Utilizziamo transaction.atomic per garantire che il select_for_update funzioni
        try:
            # Usiamo cls.objects e non self.objects
            giorno_info = cls.objects.select_for_update().get(data=data)
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo
            giorno_info, created = cls.objects.get_or_create(data=data, defaults={'contatore': 0})
            # Applichiamo il lock subito dopo la creazione
            giorno_info = cls.objects.select_for_update().get(pk=giorno_info.pk)
        if giorno_info.numeri_liberi:
            # Ordiniamo la lista (convertendo in interi se sono stringhe numeriche, per evitare che '10' venga prima di '2')
            giorno_info.numeri_liberi.sort(key=int)
            print ('giorno_info.numeri_liberi',giorno_info.numeri_liberi.sort(key=int))
            prossimo_numero = giorno_info.numeri_liberi.pop(0)  # Rimuove e restituisce il primo elemento
            print ('prossimo_numero', prossimo_numero)
        else:
            # Se non ci sono buchi, incrementiamo il contatore principale
            giorno_info.contatore += 1
            prossimo_numero = giorno_info.contatore
        giorno_info.save()
        return prossimo_numero

    @classmethod
    def rilasciaNumero(cls, data, numero):
        try:
            giorno_info = cls.objects.select_for_update().get(data=data)
        except cls.DoesNotExist:
            # Se non esiste, lo creiamo (get_or_create senza lock)
            giorno_info, created = cls.objects.get_or_create(data=data, contatore=0)
            # Lo riprendiamo subito dopo applicando il lock di sicurezza
            giorno_info = cls.objects.select_for_update().get(pk=giorno_info.pk)
        print ('giorno_info', giorno_info)
        print ('numero', numero)
        print ('giorno_info',giorno_info.contatore)
            # 2. Gestione del recupero del numero eliminato
        if numero == giorno_info.contatore:
            # Se eliminiamo proprio l'ultimo numero generato, basta scalare il contatore
            giorno_info.contatore -= 1
        else:
            # Se eliminiamo un numero intermedio, lo inseriamo nell'ArrayField se non è già presente
            if numero not in giorno_info.numeri_liberi:
                giorno_info.numeri_liberi.append(numero)
        giorno_info.save()






