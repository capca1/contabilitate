from django import forms
from django.utils import timezone
from django.forms import inlineformset_factory

from .models import Client, Factura, LinieFactura, SerieFactura


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        exclude = ('firma',)


class FacturaForm(forms.ModelForm):
    data_emitere = forms.DateField(initial=timezone.localdate, widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))
    data_scadenta = forms.DateField(required=False,
                                    widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'))

    class Meta:
        model = Factura
        fields = ('tip', 'client', 'serie', 'data_emitere', 'data_scadenta', 'moneda',
                  'factura_origine', 'observatii')
        widgets = {'observatii': forms.Textarea(attrs={'rows': 2})}

    def __init__(self, *args, firma, **kwargs):
        super().__init__(*args, **kwargs)
        self.firma = firma
        self.fields['client'].queryset = Client.objects.filter(firma=firma)
        self.fields['serie'].queryset = SerieFactura.objects.filter(firma=firma)
        self.fields['factura_origine'].queryset = Factura.objects.filter(
            firma=firma, emisa=True, tip='380')
        impl = SerieFactura.objects.filter(firma=firma, implicita=True).first()
        if impl and not self.instance.pk:
            self.fields['serie'].initial = impl

    def clean(self):
        d = super().clean()
        if d.get('tip') == '381' and not d.get('factura_origine'):
            self.add_error('factura_origine', 'Nota de credit trebuie să refere factura corectată.')
        if d.get('data_scadenta') and d.get('data_emitere') and d['data_scadenta'] < d['data_emitere']:
            self.add_error('data_scadenta', 'Scadența nu poate fi înaintea emiterii.')
        return d


LinieFormSet = inlineformset_factory(
    Factura, LinieFactura,
    fields=('denumire', 'um', 'cantitate', 'pret_unitar', 'cota_tva'),
    extra=3, can_delete=True, min_num=1, validate_min=True)
