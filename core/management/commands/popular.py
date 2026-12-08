import os
from io import BytesIO

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw

from core.models import Denuncia
from core.servicos import criar_denuncia

# município, categoria, latitude, longitude (aproximadas, só para o exemplo), cor da imagem
EXEMPLOS = [
    ('Ceará-Mirim', 'ESGOTO', -5.6345, -35.4256, (95, 80, 60)),
    ('Extremoz', 'AGUA_ALTERADA', -5.7058, -35.3072, (70, 110, 80)),
    ('Taipu', 'LIXO', -5.6306, -35.5967, (120, 120, 120)),
    ('Poço Branco', 'OUTRO', -5.6233, -35.6636, (60, 100, 140)),
    ('Lajes', 'LIXO', -5.7001, -36.2450, (140, 110, 80)),
]


def gerar_imagem(texto, cor):
    imagem = Image.new('RGB', (800, 600), cor)
    desenho = ImageDraw.Draw(imagem)
    desenho.text((40, 260), texto, fill='white', font_size=48)
    arquivo = BytesIO()
    imagem.save(arquivo, format='JPEG')
    return arquivo


class Command(BaseCommand):
    help = 'Cria o usuário da triagem e 5 denúncias de exemplo (pode rodar várias vezes).'

    def handle(self, *args, **options):
        email = 'triagem@exemplo.com'
        usuario, _ = User.objects.get_or_create(username=email, defaults={'email': email})
        # sempre atualiza, para uma troca de TRIAGEM_SENHA valer no próximo deploy
        usuario.set_password(os.environ.get('TRIAGEM_SENHA') or 'triagem123')
        usuario.save()
        self.stdout.write(f'Usuário {email} pronto.')

        if Denuncia.objects.filter(descricao__startswith='Exemplo').exists():
            self.stdout.write('Denúncias de exemplo já existem.')
            return

        for municipio, categoria, latitude, longitude, cor in EXEMPLOS:
            criar_denuncia(
                foto=gerar_imagem(f'EXEMPLO - {municipio}', cor),
                latitude=latitude,
                longitude=longitude,
                categoria=categoria,
                municipio=municipio,
                descricao=f'Exemplo: denúncia de demonstração em {municipio}.',
            )
        self.stdout.write('5 denúncias de exemplo criadas.')
