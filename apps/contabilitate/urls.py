from django.urls import path

from . import views

app_name = 'contabilitate'
urlpatterns = [
    path('plan/', views.plan_conturi, name='plan'),
    path('plan/analitic/', views.analitic_nou, name='analitic_nou'),
    path('plan/<int:pk>/sterge/', views.analitic_sterge, name='analitic_sterge'),

    path('solduri-initiale/', views.solduri_initiale, name='solduri_initiale'),
    path('solduri-initiale/model.xlsx', views.solduri_model_xlsx, name='solduri_model_xlsx'),
    path('solduri-initiale/import-csv/', views.solduri_import_csv, name='solduri_import_csv'),

    path('note/', views.note_lista, name='note'),
    path('note/noua/', views.nota_form, name='nota_noua'),
    path('note/preia-luna/', views.preia_luna_view, name='preia_luna'),
    path('note/<int:pk>/sterge/', views.nota_sterge, name='nota_sterge'),

    path('fisa/', views.fisa_cont_view, name='fisa_default'),
    path('fisa/<str:cod>/', views.fisa_cont_view, name='fisa'),

    path('inchidere/', views.inchidere_luna, name='inchidere'),
    path('inchidere/tva/', views.inchidere_tva_view, name='inchidere_tva'),
    path('inchidere/rezultat/', views.inchidere_rezultat_view, name='inchidere_rezultat'),
    path('inchidere/impozit/', views.inchidere_impozit_view, name='inchidere_impozit'),
    path('inchidere/perioada/', views.inchidere_stare_view, name='inchidere_stare'),

    path('balanta/', views.balanta_view, name='balanta'),
    path('balanta/export.csv', views.balanta_export_csv, name='balanta_csv'),
]
