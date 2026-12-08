# E-mail para a equipe (nunca para o morador, que é anônimo)
import json
import os
import threading
from urllib.request import Request, urlopen

URL_BREVO = 'https://api.brevo.com/v3/smtp/email'


def montar_email(denuncia):
    assunto = f'Nova denúncia {denuncia.protocolo}'
    if denuncia.critica:
        assunto = '[CRÍTICA] ' + assunto
    site = os.environ.get('SITE_URL') or 'http://localhost:5173'
    # sem foto, descrição ou coordenadas
    texto = (
        f'Protocolo: {denuncia.protocolo}\n'
        f'Categoria: {denuncia.get_categoria_display()}\n'
        f'Município: {denuncia.municipio}\n'
        f'Prioridade: {denuncia.prioridade}\n\n'
        f'Painel: {site.rstrip("/")}/#/triagem/painel\n'
    )
    return assunto, texto


def enviar(assunto, texto):
    chave = os.environ.get('BREVO_API_KEY')
    remetente = os.environ.get('EMAIL_REMETENTE')
    equipe = [e.strip() for e in os.environ.get('EMAILS_EQUIPE', '').split(',') if e.strip()]
    if not (chave and remetente and equipe):
        print(f'[e-mail não configurado] {assunto}\n{texto}', flush=True)
        return
    corpo = {
        'sender': {'email': remetente},
        'to': [{'email': email} for email in equipe],
        'subject': assunto,
        'textContent': texto,
    }
    pedido = Request(URL_BREVO, data=json.dumps(corpo).encode(),
                     headers={'api-key': chave, 'content-type': 'application/json'})
    try:
        urlopen(pedido, timeout=5).close()
    except Exception as erro:  # o e-mail nunca pode atrapalhar a denúncia
        print(f'Falha ao enviar o e-mail: {erro}', flush=True)


def avisar_equipe(denuncia):
    # em segundo plano, para o morador não esperar
    threading.Thread(target=enviar, args=montar_email(denuncia), daemon=True).start()
