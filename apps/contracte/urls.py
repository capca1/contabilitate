from django.urls import path

from . import views

app_name = 'contracte'
urlpatterns = [
    path('', views.lista, name='lista'),
    path('nou/', views.contract_form, name='nou'),
    path('<int:pk>/', views.detaliu, name='detaliu'),
    path('<int:pk>/edit/', views.contract_form, name='edit'),
    path('<int:pk>/fisier/', views.fisier, name='fisier'),
    path('<int:pk>/sterge/', views.sterge, name='sterge'),
    path('<int:pk>/stare/', views.schimba_stare, name='stare'),
    path('<int:pk>/genereaza-factura/', views.genereaza_factura_view, name='genereaza_factura'),
    path('<int:pk>/act-nou/', views.act_nou, name='act_nou'),
    path('act/<int:pk>/fisier/', views.act_fisier, name='act_fisier'),
    path('act/<int:pk>/sterge/', views.act_sterge, name='act_sterge'),
]
