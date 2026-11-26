# Parte 2 - MongoDB

CRUD de `usuario`, `estudante`, `vinculo` e `curso` no MongoDB 7.0 (EC2 na AWS).
O mapeamento e as restrições estão em [docs/projeto-logico.md](docs/projeto-logico.md).

## 1. Servidor (uma vez, no terminal da EC2)

Transações exigem um conjunto de réplicas, aqui com um único nó. Com o usuário
administrador já criado no volume `mongo_dados`:

```bash
openssl rand -base64 756 | sudo tee /opt/mongo-keyfile > /dev/null
sudo chown 999:999 /opt/mongo-keyfile && sudo chmod 400 /opt/mongo-keyfile
sudo docker rm -f mongodb
sudo docker run -d --name mongodb --restart unless-stopped -p 27017:27017 -v mongo_dados:/data/db -v /opt/mongo-keyfile:/etc/mongo-keyfile:ro mongo:7.0 --replSet rs0 --keyFile /etc/mongo-keyfile --bind_ip_all
sudo docker exec -it mongodb mongosh -u admin -p --authenticationDatabase admin --eval 'rs.initiate({_id:"rs0",members:[{_id:0,host:"localhost:27017"}]})'
```

## 2. Aplicação (no computador)

1. Mantenha o `../parte1/.env` (acesso ao PostgreSQL).
2. Copie `.env.example` para `.env` e preencha o IP e a senha do MongoDB.
3. Migre os dados: `docker compose run --rm --build crud python migrar.py`
4. Inicie: `docker compose up --build`
5. Acesse http://localhost:8502

`python migrar.py --recriar` **apaga** o MongoDB (inclusive o que foi feito pelo CRUD)
e copia de novo do PostgreSQL.
