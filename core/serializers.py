from rest_framework import serializers

from .models import CATEGORIAS, MUNICIPIOS, ORGAOS, Denuncia, HistoricoStatus

TAMANHO_MAXIMO = 5 * 1024 * 1024  # 5 MB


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
    foto = serializers.CharField(source='foto.url')
    historico = HistoricoSerializer(many=True)

    class Meta:
        model = Denuncia
        fields = ['protocolo', 'foto', 'categoria', 'municipio', 'status', 'orgao',
                  'motivo_descarte', 'criada_em', 'historico']


class DenunciaListaSerializer(serializers.ModelSerializer):
    foto = serializers.CharField(source='foto.url')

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
