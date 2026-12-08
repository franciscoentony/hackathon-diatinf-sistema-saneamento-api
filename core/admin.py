from django.contrib import admin

from .models import DadoOficial, Denuncia, HistoricoStatus

admin.site.register(Denuncia)
admin.site.register(HistoricoStatus)
admin.site.register(DadoOficial)
