from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.efactura import views as efactura_views
from apps.firme import views as firme_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', firme_views.login_view, name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('firme/', include('apps.firme.urls')),
    path('anaf/', include('apps.efactura.urls')),
    path('dosar/', include('apps.dosar.urls')),
    path('banca/', include('apps.banca.urls')),
    path('persoane/', include('apps.persoane.urls')),
    path('contracte/', include('apps.contracte.urls')),
    path('contabilitate/', include('apps.contabilitate.urls')),
    # Callback identic cu redirect_uri înregistrat la ANAF.
    path('anaf/oauth/callback', efactura_views.callback, name='anaf_oauth_callback'),
    path('', include('apps.facturare.urls')),
]
