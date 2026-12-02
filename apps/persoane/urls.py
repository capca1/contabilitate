from django.urls import path

from . import views

app_name = 'persoane'
urlpatterns = [
    path('', views.lista, name='lista'),
    path('noua/', views.persoana_form, name='noua'),
    path('<int:pk>/', views.detaliu, name='detaliu'),
    path('<int:pk>/edit/', views.persoana_form, name='edit'),
    path('<int:pk>/miscare/', views.miscare_noua, name='miscare_noua'),
    path('<int:pk>/obligatie/', views.obligatie_noua, name='obligatie_noua'),
    path('<int:pk>/propuneri/', views.confirma_propuneri, name='confirma_propuneri'),
    path('<int:pk>/export.csv', views.export_csv, name='export'),
    path('miscare/<int:pk>/sterge/', views.miscare_sterge, name='miscare_sterge'),
    path('obligatie/<int:pk>/sterge/', views.obligatie_sterge, name='obligatie_sterge'),
    path('tranzactie/<int:pk>/aloca/', views.aloca_tranzactie, name='aloca_tranzactie'),
    path('tranzactie/<int:pk>/desface/', views.desface_tranzactie, name='desface_tranzactie'),
]
