from django.urls import path

from . import views, views_documente

app_name = 'efactura'
urlpatterns = [
    path('', views.conectare, name='conectare'),
    path('documente/', views_documente.documente, name='documente'),
    path('documente/sincronizeaza/', views_documente.sincronizeaza, name='sincronizeaza'),
    path('documente/<int:pk>/', views_documente.document_detaliu, name='document_detaliu'),
    path('documente/<int:pk>/plata/', views_documente.document_plata, name='document_plata'),
    path('documente/<int:pk>/zip/', views_documente.document_zip, name='document_zip'),
    path('documente/<int:pk>/xml/', views_documente.document_xml, name='document_xml'),
    path('documente/<int:pk>/pdf/', views_documente.document_pdf, name='document_pdf'),
    path('authorize/', views.authorize, name='authorize'),
    path('verifica/<int:pk>/', views.verifica, name='verifica'),
    path('refresh/<int:pk>/', views.reimprospateaza, name='refresh'),
    path('deconecteaza/<int:pk>/', views.deconecteaza, name='deconecteaza'),
]
