
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin # NOVO
from sqlalchemy.orm import relationship # NOVO

db = SQLAlchemy()

# NOVO MODELO: User
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    # Relação com as cartas (coleção)
    cartas = relationship('Carta', backref='owner', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<User {self.username}>'

# MODELO EXISTENTE: Carta (adicionando FK e Constraint)
class Carta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(200), nullable=False, index=True) # Removido unique=True (agora é por usuário)
    quantidade = db.Column(db.Integer, nullable=False, default=0)
    
    # Chave Estrangeira para o User
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False) # NOVO
    
    # Garante que 'nome' seja único APENAS para aquele 'user_id'
    __table_args__ = (db.UniqueConstraint('nome', 'user_id', name='_nome_user_uc'),) # NOVO