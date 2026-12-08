from rest_framework import serializers

from .models import CATEGORIAS, MUNICIPIOS, ORGAOS, DadoOficial, Denuncia, HistoricoStatus

TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB
TAMANHO_MAXIMO_PLANILHA = 2 * 1024 * 1024  # 2 MB


# ---------- entrada ----------

class NovaDenunciaSerializer(serializers.Serializer):
    foto = serializers.ImageField()
    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    categoria = serializers.ChoiceField(choices=CATEGORIAS)
    municipio = serializers.ChoiceField(choices=MUNICIPIOS)
    descricao = serializers.CharField(required=False, allow_blank=True, max_length=2000)

    def validate_foto(self, foto):
        if foto.size > TAMANHO_MAXIMO:
            raise serializers.ValidationError('A foto deve ter no máximo 5 MB.')
        return foto


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField()
    senha = serializers.CharField()


class EncaminharSerializer(serializers.Serializer):
    orgao = serializers.ChoiceField(choices=ORGAOS)


class DescartarSerializer(serializers.Serializer):
    motivo = serializers.CharField(max_length=1000)


# ---------- saída ----------

class ProtocoloSerializer(serializers.Serializer):
    protocolo = serializers.CharField()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField()


class HistoricoSerializer(serializers.ModelSerializer):
    class Meta:
        model = HistoricoStatus
        fields = ['status', 'orgao', 'motivo', 'criado_em']


class DenunciaPublicaSerializer(serializers.ModelSerializer):
    # nunca incluir prioridade nem usuário aqui
    foto = serializers.CharField(source='foto_url')
    historico = HistoricoSerializer(many=True)

    class Meta:
        model = Denuncia
        fields = ['protocolo', 'foto', 'categoria', 'municipio', 'status', 'orgao',
                  'motivo_descarte', 'criada_em', 'historico']


class DenunciaListaSerializer(serializers.ModelSerializer):
    foto = serializers.CharField(source='foto_url')

    class Meta:
        model = Denuncia
        fields = ['id', 'protocolo', 'foto', 'categoria', 'municipio', 'status',
                  'prioridade', 'criada_em']


class DenunciaDetalheSerializer(DenunciaListaSerializer):
    historico = HistoricoSerializer(many=True)

    class Meta(DenunciaListaSerializer.Meta):
        fields = DenunciaListaSerializer.Meta.fields + [
            'latitude', 'longitude', 'descricao', 'orgao', 'motivo_descarte', 'historico']


class ContagemSerializer(serializers.Serializer):
    PENDENTE = serializers.IntegerField()
    ENCAMINHADA = serializers.IntegerField()
    RESOLVIDA = serializers.IntegerField()
    DESCARTADA = serializers.IntegerField()


class FilaSerializer(serializers.Serializer):
    contagem = ContagemSerializer()
    resultados = DenunciaListaSerializer(many=True)


class TotalSerializer(serializers.Serializer):
    nome = serializers.CharField()
    total = serializers.IntegerField()


class IndicadoresSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    validadas_pct = serializers.FloatField(allow_null=True)
    resolvidas_pct = serializers.FloatField(allow_null=True)
    dias_uteis_primeira_resposta = serializers.FloatField(allow_null=True)
    municipios_com_denuncia = serializers.IntegerField()
    criticas_abertas = serializers.IntegerField()
    por_status = TotalSerializer(many=True)
    por_categoria = TotalSerializer(many=True)
    por_municipio = TotalSerializer(many=True)
    por_dia = TotalSerializer(many=True)
    pontos = serializers.ListField(child=serializers.ListField(child=serializers.FloatField()))


class ImportarSerializer(serializers.Serializer):
    arquivo = serializers.FileField()

    def validate_arquivo(self, arquivo):
        if arquivo.size > TAMANHO_MAXIMO_PLANILHA:
            raise serializers.ValidationError('A planilha deve ter no máximo 2 MB.')
        return arquivo


class ErroLinhaSerializer(serializers.Serializer):
    linha = serializers.IntegerField()
    mensagem = serializers.CharField()


class ResultadoImportacaoSerializer(serializers.Serializer):
    importadas = serializers.IntegerField()
    erros = ErroLinhaSerializer(many=True)


class DadoOficialSerializer(serializers.ModelSerializer):
    class Meta:
        model = DadoOficial
        fields = ['id', 'municipio', 'indicador', 'valor', 'ano', 'arquivo']
