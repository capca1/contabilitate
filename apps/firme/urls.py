from django.urls import path

from . import views

app_name = 'firme'
urlpatterns = [
    path('alege/', views.alege, name='alege'),
    path('comuta/<int:pk>/', views.comuta, name='comuta'),
]
