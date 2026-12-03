from django.urls import path

from . import views, views_documente, views_spv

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

    path('spv/', views_spv.spv_fiscal, name='spv_fiscal'),
    path('spv/token/', views_spv.spv_genereaza_token, name='spv_token'),
    path('spv/agent.zip', views_spv.spv_descarca_agent_zip, name='spv_agent_zip'),
    path('spv/solicita/', views_spv.spv_solicita, name='spv_solicita'),
    path('spv/cerere/<int:pk>/sterge/', views_spv.spv_cerere_sterge, name='spv_cerere_sterge'),
    path('spv/<int:pk>/fisier/', views_spv.spv_fisier, name='spv_fisier'),
    path('spv/<int:pk>/in-dosar/', views_spv.spv_in_dosar, name='spv_in_dosar'),

    path('spv/agent/comenzi/', views_spv.agent_comenzi, name='agent_comenzi'),
    path('spv/agent/raport-cerere/', views_spv.agent_raport_cerere, name='agent_raport_cerere'),
    path('spv/agent/mesaje/', views_spv.agent_mesaje, name='agent_mesaje'),
    path('spv/agent/incarca/', views_spv.agent_incarca, name='agent_incarca'),

    path('authorize/', views.authorize, name='authorize'),
    path('verifica/<int:pk>/', views.verifica, name='verifica'),
    path('refresh/<int:pk>/', views.reimprospateaza, name='refresh'),
    path('deconecteaza/<int:pk>/', views.deconecteaza, name='deconecteaza'),
]
