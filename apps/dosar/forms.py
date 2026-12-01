from django import forms

from apps.firme.models import normalize_cif

from .models import DocumentContabil, Recurenta


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class IncarcareForm(forms.Form):
    tip = forms.ChoiceField(choices=DocumentContabil.TIPURI, label='Tip document')
    partener = forms.CharField(required=False, max_length=255, label='Partener')
    descriere = forms.CharField(required=False, max_length=255, label='Descriere')
    suma = forms.DecimalField(required=False, max_digits=14, decimal_places=2, label='Sumă')
    data_document = forms.DateField(required=False, label='Data documentului',
                                    widget=forms.DateInput(attrs={'type': 'date'}))


class TrimiteForm(forms.Form):
    catre = forms.EmailField(label='E-mail contabil')
    mesaj = forms.CharField(required=False, label='Mesaj (opțional)', widget=forms.Textarea(attrs={'rows': 2}))


class RecurentaForm(forms.ModelForm):
    class Meta:
        model = Recurenta
        fields = ('partener', 'cif', 'descriere')

    def clean_cif(self):
        return normalize_cif(self.cleaned_data.get('cif'))


class SetariForm(forms.Form):
    email_contabil = forms.EmailField(required=False, label='E-mail contabil')
    dosar_trimitere_automata = forms.BooleanField(
        required=False, label='Trimite automat dosarul lunar, când luna s-a încheiat și dosarul e complet')


class DocumentForm(forms.ModelForm):
    data_document = forms.DateField(required=False, label='Data documentului',
                                    widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    class Meta:
        model = DocumentContabil
        fields = ('tip', 'directie', 'numar', 'partener', 'cui_partener', 'data_document', 'suma', 'moneda', 'descriere')

    def clean_cui_partener(self):
        return normalize_cif(self.cleaned_data.get('cui_partener'))
