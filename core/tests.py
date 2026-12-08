from io import BytesIO, StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
import pandas as pd
from django.core.management import call_command
from PIL import Image
from rest_framework.test import APITestCase

from .aviso import enviar
from .models import DadoOficial, Denuncia

def foto_com_exif():
    imagem = Image.new('RGB', (50, 50), 'blue')
    exif = Image.Exif()
    exif[0x0110] = 'Celular do morador'  # modelo do aparelho
    arquivo = BytesIO()
    imagem.save(arquivo, format='JPEG', exif=exif)
    return SimpleUploadedFile('minha-foto.jpg', arquivo.getvalue(), content_type='image/jpeg')


class DenunciaTest(APITestCase):
    def setUp(self):
        # nenhum teste envia e-mail de verdade
        self.aviso = patch('core.views.avisar_equipe').start()
        self.addCleanup(patch.stopall)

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
        resposta = self.client.get(denuncia.foto_url)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta['Content-Type'], 'image/jpeg')
        self.assertEqual(len(Image.open(BytesIO(resposta.content)).getexif()), 0)

    def test_consulta_publica_nao_mostra_prioridade(self):
        denuncia = self.criar()
        resposta = self.client.get(f'/api/v1/denuncias/{denuncia.protocolo}/')
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn('prioridade', resposta.data)
        self.assertNotIn('usuario', resposta.data['historico'][0])
        self.assertTrue(resposta.data['foto'].startswith('/api/v1/fotos/'))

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

    # ----- painel -----

    def test_indicadores_vazios(self):
        self.entrar()
        dados = self.client.get('/api/v1/triagem/indicadores/').data
        self.assertEqual(dados['total'], 0)
        self.assertIsNone(dados['validadas_pct'])
        self.assertIsNone(dados['resolvidas_pct'])
        self.assertIsNone(dados['dias_uteis_primeira_resposta'])
        self.assertEqual(dados['pontos'], [])

    def test_indicadores(self):
        resolvida, descartada = self.criar(), self.criar()
        self.criar('OUTRO', 'Lajes')
        self.entrar()
        self.acao(resolvida, 'encaminhar', {'orgao': 'IDEMA'})
        self.acao(resolvida, 'resolver')
        self.acao(descartada, 'descartar', {'motivo': 'Duplicada'})
        dados = self.client.get('/api/v1/triagem/indicadores/').data
        self.assertEqual(dados['total'], 3)
        self.assertEqual(dados['validadas_pct'], 50.0)
        self.assertEqual(dados['resolvidas_pct'], 100.0)
        self.assertEqual(dados['dias_uteis_primeira_resposta'], 0.0)
        self.assertEqual(dados['municipios_com_denuncia'], 2)
        self.assertEqual(len(dados['pontos']), 2)  # sem a descartada

    def test_painel_exige_token(self):
        for rota in ['indicadores', 'exportar', 'modelo-planilha', 'dados-oficiais']:
            self.assertEqual(self.client.get(f'/api/v1/triagem/{rota}/').status_code, 401, rota)
        self.assertEqual(self.client.post('/api/v1/triagem/importar/').status_code, 401)

    def test_exportar_sem_formula(self):
        denuncia = self.criar()
        denuncia.descricao = '=1+1'
        denuncia.save()
        self.entrar()
        resposta = self.client.get('/api/v1/triagem/exportar/')
        abas = pd.read_excel(BytesIO(resposta.content), sheet_name=None)
        self.assertEqual(list(abas), ['Denúncias', 'Histórico'])
        self.assertEqual(abas['Denúncias']['descricao'][0], "'=1+1")
        self.assertNotIn('usuario', abas['Histórico'].columns)

    def importar(self, nome, conteudo):
        arquivo = SimpleUploadedFile(nome, conteudo)
        return self.client.post('/api/v1/triagem/importar/', {'arquivo': arquivo}, format='multipart')

    def test_importar_csv_atualiza_e_aponta_erros(self):
        self.entrar()
        csv = 'municipio;indicador;valor;ano\nTaipu;Teste;1,5;2024\nTaipu;Teste;abc;2025\n'
        resposta = self.importar('d.csv', csv.encode())
        self.assertEqual(resposta.data['importadas'], 1)
        self.assertEqual(resposta.data['erros'][0]['linha'], 3)
        self.importar('d.csv', 'municipio,indicador,valor,ano\nTaipu,Teste,2,2024\n'.encode())
        self.assertEqual(list(DadoOficial.objects.values_list('valor', flat=True)), [2.0])

    def test_importar_xlsx_e_arquivo_errado(self):
        self.entrar()
        planilha = BytesIO()
        pd.DataFrame([['Taipu', 'Teste', 3.5, 2024]],
                     columns=['municipio', 'indicador', 'valor', 'ano']).to_excel(planilha, index=False)
        self.assertEqual(self.importar('d.xlsx', planilha.getvalue()).data['importadas'], 1)
        self.assertEqual(self.importar('d.xlsx', b'lixo').status_code, 400)
        self.assertEqual(self.importar('d.csv', b'a,b\n1,2\n').status_code, 400)

    # ----- e-mail -----

    def test_avisa_a_equipe_so_pela_api(self):
        self.criar()
        self.assertEqual(self.aviso.call_count, 1)
        call_command('popular', stdout=StringIO())
        self.assertEqual(self.aviso.call_count, 1)

    def test_falha_no_email_nao_levanta_erro(self):
        ambiente = {'BREVO_API_KEY': 'x', 'EMAIL_REMETENTE': 'a@exemplo.com', 'EMAILS_EQUIPE': 'b@exemplo.com'}
        with patch.dict('os.environ', ambiente), patch('core.aviso.urlopen', side_effect=OSError), \
                patch('builtins.print'):
            enviar('assunto', 'texto')
