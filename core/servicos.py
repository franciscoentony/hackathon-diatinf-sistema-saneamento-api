# Criação da denúncia, usada pela API e pelo comando "popular"
import random
import uuid
from io import BytesIO

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps

from .models import Denuncia, HistoricoStatus
from .prioridade import calcular_prioridade


def limpar_foto(arquivo):
    """Regrava a foto como JPEG novo, sem EXIF (GPS, modelo do aparelho)."""
    arquivo.seek(0)
    imagem = Image.open(arquivo)
    imagem = ImageOps.exif_transpose(imagem)  # gira antes de apagar os dados
    imagem = imagem.convert('RGB')
    imagem.info.clear()
    saida = BytesIO()
    imagem.save(saida, format='JPEG', quality=85)
    # nome aleatório: o nome original do arquivo também pode identificar alguém
    return ContentFile(saida.getvalue(), name=f'{uuid.uuid4().hex}.jpg')


def gerar_protocolo():
    while True:
        protocolo = f'CM-{random.randint(0, 9999):04d}'
        if not Denuncia.objects.filter(protocolo=protocolo).exists():
            return protocolo


@transaction.atomic
def criar_denuncia(foto, latitude, longitude, categoria, municipio, descricao=''):
    latitude = round(latitude, 6)
    longitude = round(longitude, 6)
    denuncia = Denuncia.objects.create(
        protocolo=gerar_protocolo(),
        foto=limpar_foto(foto),
        latitude=latitude,
        longitude=longitude,
        categoria=categoria,
        municipio=municipio,
        descricao=descricao,
        prioridade=calcular_prioridade(categoria, municipio, latitude, longitude),
    )
    HistoricoStatus.objects.create(denuncia=denuncia, status='PENDENTE')
    return denuncia
