from django import forms
from django.forms import formsets
from django.forms.models import BaseInlineFormSet
from django.core.exceptions import ValidationError
from .models import Movimento, Conto, Categoria, CategoriaMovimento
from django.db.models import OuterRef, Exists

class MovimentoForm(forms.ModelForm):

    class Meta:
        model = Movimento
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        # Estraiamo il conto_id passato dall'admin
        super().__init__(*args, **kwargs)
        print(self.fields)
        if 'conto_id' not in self.fields:
            conto_id = None
            if 'initial' in kwargs.keys():
                initial = kwargs.get('initial')
                conto_id = initial.get('conto', None)
            if conto_id:
                # Filtriamo il queryset solo per l'id valido
                # Filtriamo il queryset per mostrare solo l'istanza corretta
                self.fields['conto'].queryset = Conto.objects.filter(pk=conto_id)
                # Rendiamo il campo disabilitato (Unfold lo renderizzerà bloccato)
                self.fields['conto'].widget.attrs['readonly'] = True
                self.fields['conto'].widget.attrs['class'] = 'unfold-select'

        self.fields['soggetto'].widget.attrs.update({
            'hx-get': '/admin/get-inline-categoria/', # L'endpoint che restituirà l'HTML [1, 6]
            'hx-trigger': 'change',                    # Scatta quando cambia il soggetto [1]
            'hx-target': '#id_categorie-0-categoria', # Bersaglio: la select della prima inline [1, 5]
            'hx-swap': 'outerHTML',                    # Sostituisce l'intero tag select con quello nuovo [1, 5]
        })

    def clean(self):
        cleaned_data = super().clean()
        print ('cleaned_data',cleaned_data)
        tipo = cleaned_data.get('tipo')
        importo_movimento = cleaned_data.get('importo')
        if tipo is None and self.instance and self.instance.pk:
            tipo = self.instance.tipo
        if tipo == 'T':
            if not cleaned_data['conto_destinazione']:
                raise ValidationError({'conto_destinazione': 'Per un trasferimento serve il conto di destinazione.'})
            if cleaned_data['conto'] == cleaned_data['conto_destinazione']:
                raise ValidationError('Il conto di origine e destinazione non possono coincidere.')
        else:
            if 'conto_destinazione' in cleaned_data.keys():
                raise ValidationError({'conto_destinazione': 'Questo campo deve essere vuoto per incassi/pagamenti.'})
        if hasattr(self, 'formsets'):
            print ('nella clean', self.formsets)
            for formset in self.formsets:
                # Identifichiamo il formset dell'inline delle categorie
                if formset.model == CategoriaMovimento:
                    totale_importi_categorie = 0
                    # Cicliamo su tutte le righe inviate dall'utente nell'inline
                    for form in formset.forms:
                        # Saltiamo le righe vuote o quelle che l'utente ha segnato per l'eliminazione
                        if form.cleaned_data and not form.cleaned_data.get('DELETE'):
                            categoria = form.cleaned_data.get('categoria')
                            importo_categoria = form.cleaned_data.get('importo')  # Se hai un importo per riga
                            if importo_categoria:
                                totale_importi_categorie += importo_categoria
                    if totale_importi_categorie != importo_movimento:
                        raise ValidationError(
                            f"La somma delle categorie ({totale_importi_categorie}) non coincide con l'importo del movimento ({importo_movimento})."
                        )
        return cleaned_data

class TrasferimentoForm(forms.ModelForm):

    class Meta:
        model = Movimento
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        # Estraiamo il conto_id passato dall'admin
        super().__init__(*args, **kwargs)
        if 'conto_id' not in self.fields:
            conto_id = None
            if 'initial' in kwargs.keys():
                initial = kwargs.get('initial')
                conto_id = initial.get('conto', None)
            if conto_id:
                # Filtriamo il queryset solo per l'id valido
                # Filtriamo il queryset per mostrare solo l'istanza corretta
                self.fields['conto'].queryset = Conto.objects.filter(pk=conto_id)
                # Rendiamo il campo disabilitato (Unfold lo renderizzerà bloccato)
                self.fields['conto'].widget.attrs['readonly'] = True
                self.fields['conto'].widget.attrs['class'] = 'unfold-select'
        self.fields['conto_destinazione'].queryset = Conto.objects.filter(chiuso=False)


    def clean(self):
        cleaned_data = super().clean()
        # Ora conto sarà presente in cleaned_data!
        conto = cleaned_data.get('conto')
        if conto is None and self.instance and self.instance.pk:
            cleaned_data['conto'] = self.instance.conto
        print("Cleaned data corrente:", cleaned_data)  # Per fare debug
        return cleaned_data


class CategoriaMovimentoInlineForm(forms.ModelForm):

    class Meta:
        # IMPORTANTE: Il modello deve essere quello dell'inline, NON del movimento padre
        model = CategoriaMovimento
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'categoria' in self.fields:
            # 1. Applica l'esatta query SQL nativa (NOT EXISTS)
            subquery_figli = Categoria.objects.filter(parent_id=OuterRef('id'))
            qs = Categoria.objects.filter(~Exists(subquery_figli))

            # 2. Trasforma in lista e ordina tramite la property Python nome_completo
            categorie_ordinate = sorted(list(qs), key=lambda x: x.nome_completo)

            # 3. Assegna le scelte reali e ordinate (ID, Nome Completo)
            choices = [("", self.fields['categoria'].empty_label or "---------")]
            choices.extend([(c.id, c.nome_completo) for c in categorie_ordinate])
            self.fields['categoria'].choices = choices

            # 4. Assegna il queryset base pulito per superare la validazione al salvataggio
            self.fields['categoria'].queryset = Categoria.objects.all()





class CategoriaMovimentoInLineFormSet(forms.BaseInlineFormSet):

    def clean(self):
        # 1. Esegue prima le validazioni standard sui singoli campi di riga
        super().clean()

        # 2. ACCESSO AL RECORD PRINCIPALE (Il Movimento)
        # self.instance contiene l'oggetto Movimento con i dati inseriti nel form principale
        movimento_padre = self.instance
        importo_movimento = movimento_padre.importo
        tipo_movimento = movimento_padre.tipo

        totale_importi_categorie = 0

        # 3. CICLO SULLE RIGHE DELL'INLINE
        for form in self.forms:
            # Saltiamo i form vuoti o quelli segnati per l'eliminazione dal checkbox [DELETE]
            if form.cleaned_data and not form.cleaned_data.get('DELETE'):

                categoria = form.cleaned_data.get('categoria')
                importo_categoria = form.cleaned_data.get('importo')  # Se hai l'importo sulla riga dell'inline

                if importo_categoria:
                    totale_importi_categorie += importo_categoria

        # ESEMPIO DI CONTROLLO QUANTITATIVO: La somma delle righe deve uguagliare il totale del Movimento
        if importo_movimento and totale_importi_categorie != importo_movimento:
            raise ValidationError(
                f"La somma degli importi inseriti nelle categorie ({totale_importi_categorie}) "
                f"deve essere uguale all'importo totale del movimento ({importo_movimento})."
            )