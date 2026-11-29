// Usuário do MongoDB usado pelos pipelines: somente leitura no banco "universidade".
const senha = process.env.SENHA_INTEGRACAO;
if (!senha) { throw new Error('Defina a variavel SENHA_INTEGRACAO'); }
const admin = db.getSiblingDB('admin');
const papeis = [{ role: 'read', db: 'universidade' }];
if (admin.getUser('integracao')) {
  admin.updateUser('integracao', { pwd: senha, roles: papeis });
} else {
  admin.createUser({ user: 'integracao', pwd: senha, roles: papeis });
}
print('Usuario "integracao" pronto no MongoDB.');
