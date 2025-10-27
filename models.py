from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Carta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(200), unique=True, nullable=False, index=True)
    quantidade = db.Column(db.Integer, nullable=False, default=0)
