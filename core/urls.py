from django.urls import path

from . import views

urlpatterns = [
    path('denuncias/', views.nova_denuncia),
    path('denuncias/<str:protocolo>/', views.consultar_denuncia),
    path('fotos/<uuid:id>/', views.ver_foto),
    path('auth/login/', views.login),
    path('triagem/denuncias/', views.fila),
    path('triagem/denuncias/<int:id>/', views.detalhe),
    path('triagem/denuncias/<int:id>/encaminhar/', views.encaminhar),
    path('triagem/denuncias/<int:id>/descartar/', views.descartar),
    path('triagem/denuncias/<int:id>/resolver/', views.resolver),
]
