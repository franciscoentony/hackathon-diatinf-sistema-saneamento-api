import shutil
import tempfile
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from .models import Denuncia

PASTA_TESTE = tempfile.mkdtemp()


def foto_com_exif():
    imagem = Image.new('RGB', (50, 50), 'blue')
    exif = Image.Exif()
    exif[0x0110] = 'Celular do morador'  # modelo do aparelho
    arquivo = BytesIO()
    imagem.save(arquivo, format='JPEG', exif=exif)
    return SimpleUploadedFile('minha-foto.jpg', arquivo.getvalue(), content_type='image/jpeg')


@override_settings(MEDIA_ROOT=PASTA_TESTE)
class DenunciaTest(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(PASTA_TESTE, ignore_errors=True)

    def criar(self, categoria='ESGOTO', municipio='Ceará-Mirim'):
        resposta = self.client.post('/api/v1/denuncias/', {
            'foto': foto_com_exif(),
            'latitude': '-5.634512345678',
            'longitude': '-35.425612345678',
            'categoria': categoria,
            'municipio': municipio,
        }, format='multipart')
        self.assertEqual(resposta.status_code, 201, resposta.data)
        return Denuncia.objects.get(protocolo=resposta.data['protocolo'])

    def entrar(self):
        usuario = User.objects.create_user('t@exemplo.com', 't@exemplo.com', 'senha123')
        self.client.force_authenticate(usuario)

    def acao(self, denuncia, nome, dados=None):
        return self.client.post(f'/api/v1/triagem/denuncias/{denuncia.id}/{nome}/', dados or {})

    # ----- prioridade -----

    def test_prioridade_com_vizinha(self):
        self.assertEqual(self.criar().prioridade, 65)  # 40 + 25
        self.assertEqual(self.criar().prioridade, 70)  # + 1 vizinha

    def test_recorrencia_para_em_tres(self):
        for _ in range(5):
            ultima = self.criar('OUTRO', 'Lajes')
        self.assertEqual(ultima.prioridade, 27)  # 12 + 15

    # ----- privacidade -----

    def test_foto_sem_exif(self):
        denuncia = self.criar()
        self.assertEqual(len(Image.open(denuncia.foto.path).getexif()), 0)
        self.assertNotIn('minha-foto', denuncia.foto.name)

    def test_consulta_publica_nao_mostra_prioridade(self):
        denuncia = self.criar()
        resposta = self.client.get(f'/api/v1/denuncias/{denuncia.protocolo}/')
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('prioridade', resposta.data)
        self.assertNotIn('usuario', resposta.data['historico'][0])
        self.assertTrue(resposta.data['foto'].startswith('/media/'))

    def test_triagem_sem_token(self):
        self.assertEqual(self.client.get('/api/v1/triagem/denuncias/').status_code, 401)

    # ----- transições -----

    def test_encaminhar_e_resolver(self):
        denuncia = self.criar()
        self.entrar()
        self.assertEqual(self.acao(denuncia, 'encaminhar', {'orgao': 'IDEMA'}).status_code, 200)
        resposta = self.acao(denuncia, 'resolver')
        self.assertEqual(resposta.data['status'], 'RESOLVIDA')
        self.assertEqual([h['status'] for h in resposta.data['historico']],
                         ['PENDENTE', 'ENCAMINHADA', 'RESOLVIDA'])
        # RESOLVIDA é final
        self.assertEqual(self.acao(denuncia, 'descartar', {'motivo': 'x'}).status_code, 400)

    def test_pendente_nao_pode_ser_resolvida(self):
        denuncia = self.criar()
        self.entrar()
        self.assertEqual(self.acao(denuncia, 'resolver').status_code, 400)

    def test_descartar_exige_motivo_e_e_final(self):
        denuncia = self.criar()
        self.entrar()
        self.assertEqual(self.acao(denuncia, 'descartar', {'motivo': '   '}).status_code, 400)
        self.assertEqual(self.acao(denuncia, 'descartar', {'motivo': 'Duplicada'}).status_code, 200)
        self.assertEqual(self.acao(denuncia, 'encaminhar', {'orgao': 'IGARN'}).status_code, 400)

    def test_descartar_encaminhada(self):
        denuncia = self.criar()
        self.entrar()
        self.acao(denuncia, 'encaminhar', {'orgao': 'CAERN'})
        self.assertEqual(self.acao(denuncia, 'descartar', {'motivo': 'Não comprovada'}).status_code, 200)
