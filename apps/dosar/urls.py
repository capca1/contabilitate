from django.urls import path

from . import views, views_documente

app_name = 'dosar'
urlpatterns = [
    path('', views.dosar, name='acasa'),
    path('recurente/', views.recurente, name='recurente'),
    path('recurente/<int:pk>/sterge/', views.sterge_recurenta, name='sterge_recurenta'),
    path('arhiva/', views.arhiva, name='arhiva'),
    path('arhiva/<int:pk>/', views.descarca_pachet, name='pachet'),
    path('documente/', views_documente.documente, name='documente'),
    path('documente/incarca/', views_documente.incarca, name='documente_incarca'),
    path('documente/<int:pk>/', views_documente.document, name='document'),
    path('documente/<int:pk>/fisier/', views_documente.fisier, name='document_fisier'),
    path('documente/<int:pk>/ocr/', views_documente.ocr_document, name='document_ocr'),
    path('documente/ocr/', views_documente.ocr_incomplete, name='documente_ocr'),
    path('documente/<int:pk>/sterge/', views_documente.sterge, name='document_sterge'),
    path('documente/<int:pk>/aloca/', views_documente.aloca, name='document_aloca'),
    path('documente/alocare/<int:pk>/desface/', views_documente.desface, name='document_desface'),
    path('document/<int:pk>/sterge/', views.sterge_document, name='sterge_document'),
    path('document/<int:pk>/descarca/', views.descarca_document, name='descarca_document'),
    path('<str:luna>/', views.dosar, name='dosar'),
    path('<str:luna>/incarca/', views.incarca, name='incarca'),
    path('<str:luna>/justifica/', views.justifica, name='justifica'),
    path('<str:luna>/anuleaza-justificare/', views.anuleaza_justificare, name='anuleaza_justificare'),
    path('<str:luna>/zip/', views.zip_luna, name='zip'),
    path('<str:luna>/trimite/', views.trimite, name='trimite'),
    path('<str:luna>/setari/', views.setari, name='setari'),
]
