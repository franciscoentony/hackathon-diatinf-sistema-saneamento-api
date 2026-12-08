# Rotas do painel da triagem (docs/15-painel.md)
import numpy as np
import pandas as pd
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import CATEGORIAS, STATUS, DadoOficial, Denuncia, HistoricoStatus
from .planilhas import ArquivoInvalido, exportar_denuncias, importar_dados, modelo_planilha
from .serializers import (
    DadoOficialSerializer, ImportarSerializer, IndicadoresSerializer, ResultadoImportacaoSerializer,
)

TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def porcentagem(parte, todo):
    if todo == 0:
        return None
    return round(100 * parte / todo, 1)


def contar(coluna, nomes=None):
    """Vira [{nome, total}]. Com "nomes", mantém a ordem e inclui os zerados."""
    contagem = coluna.value_counts()
    if nomes is None:
        nomes = contagem.index
    return [{'nome': nome, 'total': int(contagem.get(nome, 0))} for nome in nomes]


def media_dias_uteis():
    """Do envio até a primeira ação da triagem. Não desconta feriados."""
    primeiras = {}
    for h in HistoricoStatus.objects.exclude(status='PENDENTE').select_related('denuncia'):
        primeiras.setdefault(h.denuncia_id, h)  # o histórico já vem em ordem de data
    if not primeiras:
        return None
    dias = []
    for h in primeiras.values():
        inicio = timezone.localdate(h.denuncia.criada_em)
        fim = timezone.localdate(h.criado_em)
        dias.append(np.busday_count(inicio, fim))
    return round(float(np.mean(dias)), 1)


@extend_schema(responses=IndicadoresSerializer)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def indicadores(request):
    campos = ['status', 'categoria', 'municipio', 'latitude', 'longitude',
              'prioridade', 'critica', 'criada_em']
    df = pd.DataFrame(list(Denuncia.objects.values(*campos)), columns=campos)
    dias = df['criada_em'].map(lambda data: timezone.localdate(data).isoformat())

    resolvidas = int((df['status'] == 'RESOLVIDA').sum())
    validadas = int(df['status'].isin(['ENCAMINHADA', 'RESOLVIDA']).sum())
    conferidas = int((df['status'] != 'PENDENTE').sum())
    abertas = df['status'].isin(['PENDENTE', 'ENCAMINHADA'])
    mapa = df[df['status'] != 'DESCARTADA']

    return Response({
        'total': len(df),
        'validadas_pct': porcentagem(validadas, conferidas),
        'resolvidas_pct': porcentagem(resolvidas, validadas),
        'dias_uteis_primeira_resposta': media_dias_uteis(),
        'municipios_com_denuncia': int(df[df['municipio'] != 'Outro']['municipio'].nunique()),
        'criticas_abertas': int((abertas & df['critica'].astype(bool)).sum()),
        'por_status': contar(df['status'], [codigo for codigo, _ in STATUS]),
        'por_categoria': contar(df['categoria'], [codigo for codigo, _ in CATEGORIAS]),
        'por_municipio': contar(df['municipio']),
        'por_dia': contar(dias, sorted(dias.unique())),
        'pontos': [[p.latitude, p.longitude, p.prioridade / 100] for p in mapa.itertuples()],
    })


def baixar(nome, conteudo):
    resposta = HttpResponse(conteudo, content_type=TIPO_XLSX)
    resposta['Content-Disposition'] = f'attachment; filename="{nome}"'
    return resposta


@extend_schema(responses={(200, TIPO_XLSX): bytes})
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def exportar(request):
    return baixar('denuncias.xlsx', exportar_denuncias())


@extend_schema(responses={(200, TIPO_XLSX): bytes})
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def modelo(request):
    return baixar('modelo.xlsx', modelo_planilha())


@extend_schema(request={'multipart/form-data': ImportarSerializer},
               responses=ResultadoImportacaoSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser])
def importar(request):
    dados = ImportarSerializer(data=request.data)
    dados.is_valid(raise_exception=True)
    try:
        resultado = importar_dados(dados.validated_data['arquivo'])
    except ArquivoInvalido as erro:
        return Response({'arquivo': [str(erro)]}, status=400)
    return Response(resultado)


@extend_schema(responses=DadoOficialSerializer(many=True))
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dados_oficiais(request):
    return Response(DadoOficialSerializer(DadoOficial.objects.all(), many=True).data)
