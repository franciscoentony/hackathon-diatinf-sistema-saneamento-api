from django.urls import path

from . import painel, views

urlpatterns = [
    path('denuncias/', views.nova_denuncia),
    path('denuncias/<str:protocolo>/', views.consultar_denuncia),
    path('fotos/<uuid:id>/', views.ver_foto),
    path('auth/login/', views.login),
    path('triagem/indicadores/', painel.indicadores),
    path('triagem/exportar/', painel.exportar),
    path('triagem/modelo-planilha/', painel.modelo),
    path('triagem/importar/', painel.importar),
    path('triagem/dados-oficiais/', painel.dados_oficiais),
    path('triagem/denuncias/', views.fila),
    path('triagem/denuncias/<int:id>/', views.detalhe),
    path('triagem/denuncias/<int:id>/encaminhar/', views.encaminhar),
    path('triagem/denuncias/<int:id>/descartar/', views.descartar),
    path('triagem/denuncias/<int:id>/resolver/', views.resolver),
]
