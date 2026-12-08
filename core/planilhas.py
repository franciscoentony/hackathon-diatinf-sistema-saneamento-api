# Exportar e importar planilhas (docs/15-painel.md)
import math
from io import BytesIO, StringIO

import pandas as pd
from django.utils import timezone
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from .models import DadoOficial, Denuncia, HistoricoStatus

COLUNAS = ['municipio', 'indicador', 'valor', 'ano']
COLUNAS_DENUNCIAS = ['protocolo', 'categoria', 'municipio', 'status', 'orgao', 'prioridade', 'critica',
                     'latitude', 'longitude', 'descricao', 'motivo_descarte', 'criada_em']
COLUNAS_HISTORICO = ['protocolo', 'status', 'orgao', 'motivo', 'criado_em']


class ArquivoInvalido(Exception):
    pass


# ---------- exportar ----------

def texto_seguro(valor):
    """Impede que um texto digitado por alguém vire fórmula no Excel."""
    if not isinstance(valor, str):
        return valor
    valor = ILLEGAL_CHARACTERS_RE.sub('', valor)  # caracteres que o .xlsx não aceita
    if valor.startswith(('=', '+', '-', '@', '\t', '\r')):
        valor = "'" + valor
    return valor


def data_local(data):
    # o Excel não aceita data com fuso
    return timezone.localtime(data).replace(tzinfo=None)


def gerar_xlsx(abas):
    """abas = {nome: (colunas, linhas)}. Devolve os bytes do arquivo."""
    saida = BytesIO()
    with pd.ExcelWriter(saida, engine='openpyxl') as arquivo:
        for nome, (colunas, linhas) in abas.items():
            linhas = [[texto_seguro(valor) for valor in linha] for linha in linhas]
            pd.DataFrame(linhas, columns=colunas).to_excel(arquivo, sheet_name=nome, index=False)
    return saida.getvalue()


def exportar_denuncias():
    # sem fotos e sem usuário
    denuncias = [[
        d.protocolo, d.get_categoria_display(), d.municipio, d.get_status_display(),
        d.get_orgao_display() or '', d.prioridade, 'Sim' if d.critica else 'Não',
        d.latitude, d.longitude, d.descricao, d.motivo_descarte, data_local(d.criada_em),
    ] for d in Denuncia.objects.order_by('criada_em')]
    historico = [[
        h.denuncia.protocolo, h.get_status_display(), h.get_orgao_display() or '',
        h.motivo, data_local(h.criado_em),
    ] for h in HistoricoStatus.objects.select_related('denuncia').order_by('denuncia__criada_em', 'criado_em', 'id')]
    return gerar_xlsx({
        'Denúncias': (COLUNAS_DENUNCIAS, denuncias),
        'Histórico': (COLUNAS_HISTORICO, historico),
    })


def modelo_planilha():
    return gerar_xlsx({'Dados': (COLUNAS, [])})


# ---------- importar ----------

def ler_planilha(arquivo):
    nome = arquivo.name.lower()
    if not nome.endswith(('.xlsx', '.csv')):
        raise ArquivoInvalido('Envie um arquivo .xlsx ou .csv.')
    try:
        if nome.endswith('.xlsx'):
            df = pd.read_excel(BytesIO(arquivo.read()), dtype=object)
        else:
            conteudo = arquivo.read()
            try:
                texto = conteudo.decode('utf-8-sig')
            except UnicodeDecodeError:
                texto = conteudo.decode('latin-1')  # CSV salvo pelo Excel
            separador = ';' if ';' in texto.split('\n')[0] else ','
            df = pd.read_csv(StringIO(texto), sep=separador, dtype=str, skip_blank_lines=False,
                             index_col=False)
    except Exception:
        raise ArquivoInvalido('Não foi possível ler o arquivo.')

    df.columns = [str(coluna).strip().lower() for coluna in df.columns]
    faltando = [coluna for coluna in COLUNAS if coluna not in df.columns]
    if faltando:
        raise ArquivoInvalido('Faltam as colunas: ' + ', '.join(faltando) + '.')
    return df[COLUNAS].astype(object).fillna('')


def ler_numero(valor):
    texto = str(valor).strip()
    if ',' in texto:  # formato brasileiro: 1.234,5
        texto = texto.replace('.', '').replace(',', '.')
    numero = float(texto)
    if not math.isfinite(numero):
        raise ValueError
    return numero


def ler_linha(linha):
    """Devolve (dados, mensagem de erro)."""
    municipio = str(linha.municipio).strip()
    indicador = str(linha.indicador).strip()
    if not municipio or len(municipio) > 100:
        return None, 'Município vazio ou longo demais.'
    if not indicador or len(indicador) > 200:
        return None, 'Indicador vazio ou longo demais.'
    try:
        valor = ler_numero(linha.valor)
    except ValueError:
        return None, 'Valor não é um número.'
    try:
        ano = ler_numero(linha.ano)
    except ValueError:
        return None, 'Ano inválido.'
    if not ano.is_integer() or not 1900 <= ano <= 2100:
        return None, 'Ano inválido.'
    return {'municipio': municipio, 'indicador': indicador, 'valor': valor, 'ano': int(ano)}, None


def importar_dados(arquivo):
    df = ler_planilha(arquivo)
    importadas = 0
    erros = []
    for posicao, linha in enumerate(df.itertuples(index=False)):
        numero = posicao + 2  # a linha 1 é o cabeçalho
        if all(str(valor).strip() == '' for valor in linha):
            continue
        dados, erro = ler_linha(linha)
        if erro:
            erros.append({'linha': numero, 'mensagem': erro})
            continue
        DadoOficial.objects.update_or_create(
            municipio=dados['municipio'], indicador=dados['indicador'], ano=dados['ano'],
            defaults={'valor': dados['valor'], 'arquivo': arquivo.name[:200]},
        )
        importadas += 1
    return {'importadas': importadas, 'erros': erros}
