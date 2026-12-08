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

## Comandos úteis

```bash
docker compose exec api python manage.py test      # testes
docker compose exec api python manage.py popular   # recria o que faltar dos exemplos
docker compose down                                # para
docker compose down -v                             # para e apaga o banco (as fotos ficam em media/)
```

A API usa a porta **8001** no computador (8000 dentro do container). O proxy do front aponta para `http://localhost:8001`.

Configuração de demonstração: `DEBUG` ligado e senhas simples. Não usar em produção.
