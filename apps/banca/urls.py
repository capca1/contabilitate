from django.urls import path

from . import views

app_name = 'banca'
urlpatterns = [
    path('', views.acasa, name='acasa'),
    path('conturi/nou/', views.cont_form, name='cont_nou'),
    path('conturi/<int:pk>/', views.cont_form, name='cont_edit'),
    path('tranzactii/', views.tranzactii, name='tranzactii'),
    path('tranzactii/export.csv', views.export_csv, name='export'),
    path('tranzactii/propune/', views.propune_toate, name='propune'),
    path('tranzactii/<int:pk>/', views.tranzactie, name='tranzactie'),
    path('tranzactii/<int:pk>/marcheaza/', views.marcheaza, name='marcheaza'),
    path('tranzactii/<int:pk>/aloca/', views.aloca, name='aloca'),
    path('tranzactii/<int:pk>/incarca-document/', views.incarca_document, name='incarca_document'),
    path('alocari/<int:pk>/desface/', views.desface_alocare, name='desface_alocare'),
    path('potriviri/<int:pk>/confirma/', views.confirma_potrivire, name='confirma'),
    path('reguli/', views.reguli, name='reguli'),
    path('reguli/<int:pk>/sterge/', views.sterge_regula, name='sterge_regula'),
    path('reguli/aplica/', views.aplica_reguli, name='aplica_reguli'),
    path('importa/', views.incarca, name='incarca'),
    path('import/<int:pk>/', views.mapare, name='mapare'),
    path('import/<int:pk>/anuleaza/', views.import_anuleaza, name='import_anuleaza'),
    path('extrase-pdf/', views.extrase_pdf, name='extrase_pdf'),
    path('extrase-pdf/<int:pk>/', views.extras_pdf_fisier, name='extras_pdf_fisier'),
    path('extrase-pdf/<int:pk>/sterge/', views.extras_pdf_sterge, name='extras_pdf_sterge'),
    path('importuri/', views.importuri, name='importuri'),
]
