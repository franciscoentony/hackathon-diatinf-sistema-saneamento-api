import uuid

from django.contrib.auth.models import User
from django.db import models

CATEGORIAS = [
    ('ESGOTO', 'Esgoto'),
    ('LIXO', 'Lixo'),
    ('AGUA_ALTERADA', 'Água com cor ou cheiro estranho'),
    ('OUTRO', 'Outro'),
]

STATUS = [
    ('PENDENTE', 'Pendente'),
    ('ENCAMINHADA', 'Encaminhada'),
    ('RESOLVIDA', 'Resolvida'),
    ('DESCARTADA', 'Descartada'),
]

ORGAOS = [
    ('IDEMA', 'IDEMA-RN'),
    ('IGARN', 'IGARN'),
    ('PREFEITURA', 'Prefeitura do município (secretaria de meio ambiente)'),
    ('SAAE_CEARA_MIRIM', 'SAAE de Ceará-Mirim'),
    ('CAERN', 'CAERN'),
]

# TODO: faltam municípios da lista oficial dos 16 (IGARN)
MUNICIPIOS = [
    ('Lajes', 'Lajes'),
    ('Poço Branco', 'Poço Branco'),
    ('Taipu', 'Taipu'),
    ('Ceará-Mirim', 'Ceará-Mirim'),
    ('Extremoz', 'Extremoz'),
    ('Outro', 'Outro'),
]


# A foto fica no banco porque o disco do Render gratuito é apagado a cada reinício.
# Tabela separada para a fila não carregar os bytes; id aleatório para não dar para adivinhar.
class Foto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    dados = models.BinaryField()


# Denúncia anônima: nenhum campo identifica o morador
class Denuncia(models.Model):
    protocolo = models.CharField(max_length=7, unique=True)
    foto = models.ForeignKey(Foto, on_delete=models.PROTECT)
    latitude = models.FloatField()
    longitude = models.FloatField()
    categoria = models.CharField(max_length=20, choices=CATEGORIAS)
    municipio = models.CharField(max_length=50, choices=MUNICIPIOS)
    descricao = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default='PENDENTE')
    orgao = models.CharField(max_length=20, choices=ORGAOS, null=True, blank=True)
    motivo_descarte = models.TextField(blank=True)
    prioridade = models.IntegerField(default=0)
    critica = models.BooleanField(default=False)  # definida ao criar
    criada_em = models.DateTimeField(auto_now_add=True)
    atualizada_em = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.protocolo

    @property
    def foto_url(self):
        return f'/api/v1/fotos/{self.foto_id}/'


class HistoricoStatus(models.Model):
    denuncia = models.ForeignKey(Denuncia, on_delete=models.CASCADE, related_name='historico')
    status = models.CharField(max_length=20, choices=STATUS)
    orgao = models.CharField(max_length=20, choices=ORGAOS, null=True, blank=True)
    motivo = models.TextField(blank=True)
    # vazio quando foi o próprio sistema
    usuario = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['criado_em', 'id']


# Dados de órgãos oficiais, importados por planilha pela triagem
# TODO: ajustar as colunas à planilha oficial quando ela chegar
class DadoOficial(models.Model):
    municipio = models.CharField(max_length=100)
    indicador = models.CharField(max_length=200)
    valor = models.FloatField()
    ano = models.IntegerField()
    arquivo = models.CharField(max_length=200)  # de qual planilha veio

    class Meta:
        ordering = ['indicador', 'municipio', 'ano']
        constraints = [models.UniqueConstraint(fields=['municipio', 'indicador', 'ano'], name='dado_unico')]
