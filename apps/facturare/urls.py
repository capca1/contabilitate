from django.urls import path

from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('clienti/', views.clienti, name='clienti'),
    path('clienti/cauta/', views.client_cauta, name='client_cauta'),
    path('clienti/nou/', views.client_form, name='client_nou'),
    path('clienti/<int:pk>/', views.client_form, name='client_edit'),
    path('facturi/', views.facturi, name='facturi'),
    path('facturi/noua/', views.factura_form, name='factura_noua'),
    path('facturi/<int:pk>/', views.factura_detaliu, name='factura_detaliu'),
    path('facturi/<int:pk>/edit/', views.factura_form, name='factura_edit'),
    path('facturi/<int:pk>/sterge/', views.factura_sterge, name='factura_sterge'),
    path('facturi/<int:pk>/trimite/', views.factura_trimite, name='factura_trimite'),
    path('facturi/<int:pk>/stare/', views.factura_stare, name='factura_stare'),
    path('facturi/<int:pk>/pdf/', views.factura_pdf, name='factura_pdf'),
    path('facturi/<int:pk>/xml/', views.factura_xml, name='factura_xml'),
    path('facturi/<int:pk>/zip/', views.factura_zip, name='factura_zip'),
]
