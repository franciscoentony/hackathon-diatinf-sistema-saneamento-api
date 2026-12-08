# Criação da denúncia, usada pela API e pelo comando "popular"
import random
from io import BytesIO

from django.db import transaction
from PIL import Image, ImageOps

from .models import Denuncia, Foto, HistoricoStatus
from .prioridade import calcular_prioridade, contar_vizinhas, eh_critica


def limpar_foto(arquivo):
    """Regrava a foto como JPEG novo, sem EXIF (GPS, modelo do aparelho)."""
    arquivo.seek(0)
    imagem = Image.open(arquivo)
    imagem = ImageOps.exif_transpose(imagem)  # gira antes de apagar os dados
    imagem = imagem.convert('RGB')
    imagem.info.clear()
    saida = BytesIO()
    imagem.save(saida, format='JPEG', quality=85)
    return saida.getvalue()  # o nome original do arquivo não é guardado


def gerar_protocolo():
    while True:
        protocolo = f'CM-{random.randint(0, 9999):04d}'
        if not Denuncia.objects.filter(protocolo=protocolo).exists():
            return protocolo


@transaction.atomic
def criar_denuncia(foto, latitude, longitude, categoria, municipio, descricao=''):
    latitude = round(latitude, 6)
    longitude = round(longitude, 6)
    # conta antes de salvar, para a denúncia não contar a si mesma
    vizinhas = contar_vizinhas(latitude, longitude)
    prioridade = calcular_prioridade(categoria, municipio, vizinhas)
    denuncia = Denuncia.objects.create(
        protocolo=gerar_protocolo(),
        foto=Foto.objects.create(dados=limpar_foto(foto)),
        latitude=latitude,
        longitude=longitude,
        categoria=categoria,
        municipio=municipio,
        descricao=descricao,
        prioridade=prioridade,
        critica=eh_critica(prioridade, vizinhas),
    )
    HistoricoStatus.objects.create(denuncia=denuncia, status='PENDENTE')
    return denuncia
