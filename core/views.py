from django.contrib.auth.models import User
from django.db import transaction
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, parser_classes, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .aviso import avisar_equipe
from .models import STATUS, Denuncia, Foto, HistoricoStatus
from .serializers import (
    DenunciaDetalheSerializer, DenunciaListaSerializer, DenunciaPublicaSerializer,
    DescartarSerializer, EncaminharSerializer, FilaSerializer, LoginSerializer,
    NovaDenunciaSerializer, ProtocoloSerializer, TokenSerializer,
)
from .servicos import criar_denuncia


def buscar(consulta, **filtro):
    denuncia = consulta.filter(**filtro).first()
    if denuncia is None:
        raise NotFound('Denúncia não encontrada.')
    return denuncia


# ---------- morador (público, sem login) ----------

@extend_schema(request={'multipart/form-data': NovaDenunciaSerializer},
               responses={201: ProtocoloSerializer})
@api_view(['POST'])
@authentication_classes([])
@parser_classes([MultiPartParser])
def nova_denuncia(request):
    dados = NovaDenunciaSerializer(data=request.data)
    dados.is_valid(raise_exception=True)
    denuncia = criar_denuncia(**dados.validated_data)
    avisar_equipe(denuncia)  # só aqui: o comando popular não envia e-mail
    return Response({'protocolo': denuncia.protocolo}, status=201)


@extend_schema(responses=DenunciaPublicaSerializer)
@api_view(['GET'])
@authentication_classes([])
def consultar_denuncia(request, protocolo):
    denuncia = buscar(Denuncia.objects, protocolo=protocolo.upper())
    return Response(DenunciaPublicaSerializer(denuncia).data)


@extend_schema(responses={(200, 'image/jpeg'): bytes})
@api_view(['GET'])
@authentication_classes([])
def ver_foto(request, id):
    foto = Foto.objects.filter(id=id).first()
    if foto is None:
        raise NotFound('Foto não encontrada.')
    resposta = HttpResponse(bytes(foto.dados), content_type='image/jpeg')
    resposta['Cache-Control'] = 'max-age=86400'  # a foto nunca muda
    return resposta


# ---------- login da triagem ----------

@extend_schema(request=LoginSerializer, responses=TokenSerializer)
@api_view(['POST'])
@authentication_classes([])
def login(request):
    dados = LoginSerializer(data=request.data)
    dados.is_valid(raise_exception=True)
    usuario = User.objects.filter(email__iexact=dados.validated_data['email'], is_active=True).first()
    if usuario is None or not usuario.check_password(dados.validated_data['senha']):
        return Response({'detail': 'E-mail ou senha incorretos'}, status=400)
    token, _ = Token.objects.get_or_create(user=usuario)
    return Response({'token': token.key})


# ---------- triagem (precisa de token) ----------

@extend_schema(operation_id='fila_triagem',
               parameters=[OpenApiParameter('status', str, enum=[s for s, _ in STATUS], default='PENDENTE')],
               responses=FilaSerializer)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def fila(request):
    status = request.query_params.get('status', 'PENDENTE')
    contagem = {}
    for codigo, _ in STATUS:
        contagem[codigo] = Denuncia.objects.filter(status=codigo).count()
    if status not in contagem:
        return Response({'status': ['Status inválido.']}, status=400)
    denuncias = Denuncia.objects.filter(status=status).order_by('-prioridade', 'criada_em')
    return Response({
        'contagem': contagem,
        'resultados': DenunciaListaSerializer(denuncias, many=True).data,
    })


@extend_schema(responses=DenunciaDetalheSerializer)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def detalhe(request, id):
    denuncia = buscar(Denuncia.objects, id=id)
    return Response(DenunciaDetalheSerializer(denuncia).data)


@transaction.atomic
def mudar_status(request, id, novo_status, permitidos, orgao=None, motivo=''):
    """Única função que muda o status. Sempre grava o histórico."""
    # select_for_update evita duas mudanças ao mesmo tempo (clique duplo)
    denuncia = buscar(Denuncia.objects.select_for_update(), id=id)
    if denuncia.status not in permitidos:
        return Response({'detail': f'Não é permitido mudar de {denuncia.status} para {novo_status}.'},
                        status=400)

    denuncia.status = novo_status
    if novo_status == 'ENCAMINHADA':
        denuncia.orgao = orgao
    if novo_status == 'DESCARTADA':
        denuncia.motivo_descarte = motivo
    denuncia.save()

    HistoricoStatus.objects.create(
        denuncia=denuncia,
        status=novo_status,
        orgao=None if novo_status == 'DESCARTADA' else denuncia.orgao,
        motivo=motivo,
        usuario=request.user,
    )
    return Response(DenunciaDetalheSerializer(denuncia).data)


@extend_schema(request=EncaminharSerializer, responses=DenunciaDetalheSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def encaminhar(request, id):
    dados = EncaminharSerializer(data=request.data)
    dados.is_valid(raise_exception=True)
    return mudar_status(request, id, 'ENCAMINHADA', ['PENDENTE'],
                        orgao=dados.validated_data['orgao'])


@extend_schema(request=DescartarSerializer, responses=DenunciaDetalheSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def descartar(request, id):
    dados = DescartarSerializer(data=request.data)
    dados.is_valid(raise_exception=True)
    return mudar_status(request, id, 'DESCARTADA', ['PENDENTE', 'ENCAMINHADA'],
                        motivo=dados.validated_data['motivo'])


@extend_schema(request=None, responses=DenunciaDetalheSerializer)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def resolver(request, id):
    return mudar_status(request, id, 'RESOLVIDA', ['ENCAMINHADA'])
