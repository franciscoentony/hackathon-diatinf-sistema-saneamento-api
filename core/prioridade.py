# Regra de docs/07-prioridade.md (regra inicial, a validar com o Comitê)
from datetime import timedelta
from math import asin, cos, radians, sin, sqrt

from django.utils import timezone

from .models import Denuncia

GRAVIDADE = {'ESGOTO': 1.0, 'AGUA_ALTERADA': 0.8, 'LIXO': 0.5, 'OUTRO': 0.3}
PONTO_CRITICO = {'Ceará-Mirim': 1.0, 'Taipu': 0.7, 'Extremoz': 0.7}


def distancia_em_metros(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * asin(sqrt(a))


def contar_vizinhas(latitude, longitude):
    """Denúncias a até 500 m nos últimos 30 dias."""
    recentes = Denuncia.objects.filter(criada_em__gte=timezone.now() - timedelta(days=30))
    total = 0
    for d in recentes:
        if distancia_em_metros(latitude, longitude, d.latitude, d.longitude) <= 500:
            total += 1
    return total


def calcular_prioridade(categoria, municipio, vizinhas):
    g = GRAVIDADE[categoria]
    p = PONTO_CRITICO.get(municipio, 0)
    v = 0  # vulnerabilidade (zona rural): fora do MVP
    r = min(vizinhas, 3) / 3
    return round(100 * (0.40 * g + 0.25 * p + 0.20 * v + 0.15 * r))


def eh_critica(prioridade, vizinhas):
    """Proposta técnica, a validar: prioridade alta ou foco repetido."""
    return prioridade >= 60 or vizinhas >= 3
