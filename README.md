# hackathon-diatinf-sistema-saneamento-api

API das denúncias de poluição no Rio Ceará-Mirim (Django + DRF + PostgreSQL).

## Como rodar

Com o Docker Desktop aberto:

```bash
docker compose up --build
```

Na subida, as tabelas são criadas e o comando `popular` cria o login da triagem e 5 denúncias de exemplo.

- API: http://localhost:8001/api/v1/
- Documentação (Swagger): http://localhost:8001/api/docs/
- Login da triagem (só demonstração): `triagem@exemplo.com` / `triagem123`

Para usar o token no Swagger: botão **Authorize**, campo `tokenAuth`, valor `Token <token>`.

## Painel da triagem (com token)

| Rota em `/api/v1/triagem/` | Faz |
| --- | --- |
| `GET indicadores/` | métricas, contagens e pontos do mapa de calor |
| `GET exportar/` | `denuncias.xlsx` (abas "Denúncias" e "Histórico", sem fotos e sem usuário) |
| `GET modelo-planilha/` | `modelo.xlsx` só com o cabeçalho |
| `POST importar/` | planilha `.xlsx` ou `.csv` no campo `arquivo` (máx. 2 MB) |
| `GET dados-oficiais/` | dados já importados |

Colunas da planilha (modelo provisório): `municipio`, `indicador`, `valor`, `ano`. Importar de novo o mesmo município, indicador e ano atualiza o valor.

**E-mail para a equipe:** enviado pela API da Brevo quando o morador cria uma denúncia (`[CRÍTICA]` no assunto se a prioridade for 60 ou mais, ou houver 3 outras num raio de 500 m em 30 dias). Sem as variáveis, o texto só aparece em `docker compose logs api`. No Docker, as variáveis podem ir num arquivo `.env` (fora do git).

## Comandos úteis

```bash
docker compose exec api python manage.py test      # testes
docker compose exec api python manage.py popular   # recria o que faltar dos exemplos
docker compose down                                # para
docker compose down -v                             # para e apaga o banco
```

A API usa a porta **8001** no computador (8000 dentro do container). O proxy do front aponta para `http://localhost:8001`.

## Deploy no Render

O `render.yaml` cria o banco e a API; o `build.sh` instala, migra e roda o `popular`. As fotos ficam no PostgreSQL e saem por `/api/v1/fotos/<id>/`.

| Variável | Padrão local | No Render |
| --- | --- | --- |
| `DATABASE_URL` | Postgres do compose | ligada ao banco pelo `render.yaml` |
| `SECRET_KEY` | chave de desenvolvimento | gerada pelo Render |
| `DEBUG` | `True` | `False` |
| `CORS_ORIGINS` | `http://localhost:5173` | `https://franciscoentony.github.io` |
| `TRIAGEM_SENHA` | `triagem123` | definida no painel |
| `EMAILS_EQUIPE` | vazio | e-mails da equipe, separados por vírgula |
| `EMAIL_REMETENTE` | vazio | remetente verificado na Brevo |
| `BREVO_API_KEY` | vazio | chave da API da Brevo |
| `SITE_URL` | `http://localhost:5173` | endereço do front |

Localmente a configuração é de demonstração: `DEBUG` ligado e senhas simples. Não usar em produção.
