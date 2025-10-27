from flask import Flask, request, render_template, redirect, url_for, flash
from models import db, Carta, User # Adicionado User
import os
# NOVAS IMPORTAÇÕES PARA AUTENTICAÇÃO:
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd # Necessário para importar_csv

app = Flask(__name__)
app.secret_key = "dev"  # troque em prod

# ✅ Caminho ABSOLUTO para evitar problemas no Windows
BASEDIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.join(BASEDIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "colecao.db")
# Importante: trocar '\' por '/' no URI do SQLite no Windows
DB_URI = f"sqlite:///{DB_PATH.replace('\\', '/')}"

app.config["SQLALCHEMY_DATABASE_URI"] = DB_URI
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db.init_app(app)

# NOVO: Inicialização e Configuração do Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Rota para redirecionar se não estiver logado
login_manager.login_message = "Por favor, faça login para acessar esta página."

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ✅ Cria o banco ao iniciar o app (Flask 3.x)
with app.app_context():
    db.create_all()

# NOVO: Rota de Cadastro
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Preencha todos os campos.", "danger")
            return redirect(url_for("register"))
        
        if User.query.filter_by(username=username).first():
            flash("Nome de usuário já existe.", "danger")
            return redirect(url_for("register"))
            
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash("Conta criada com sucesso! Faça login.", "success")
        return redirect(url_for("login"))
        
    return render_template("register.html") # Você deve criar este template

# NOVO: Rota de Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))
    
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f"Bem-vindo(a), {user.username}!", "success")
            next_page = request.args.get('next')
            return redirect(next_page or url_for("index"))
        else:
            flash("Nome de usuário ou senha inválidos.", "danger")
            
    return render_template("login.html") # Você deve criar este template

# NOVO: Rota de Logout
@app.route("/logout")
@login_required 
def logout():
    logout_user()
    flash("Você foi desconectado(a).")
    return redirect(url_for("index"))


@app.route("/", methods=["GET"])
@login_required # Protegendo a rota
def index():
    q = request.args.get("q", "").strip()
    cartas = []
    resultado = None
    
    # ⚠️ Modificando consultas para filtrar apenas as cartas do usuário logado
    base_query = Carta.query.filter_by(user_id=current_user.id)
    
    if q:
        resultado = base_query.filter(Carta.nome.ilike(f"%{q}%")).all()
    cartas = base_query.order_by(Carta.nome.asc()).limit(50).all()
    return render_template("index.html", cartas=cartas, q=q, resultado=resultado)

@app.route("/adicionar", methods=["POST"])
@login_required # Protegendo a rota
def adicionar():
    nome = request.form.get("nome","").strip()
    qtd = int(request.form.get("quantidade","0") or 0)
    if not nome:
        flash("Informe o nome da carta.")
        return redirect(url_for("index"))
        
    # ⚠️ Modificando consulta para buscar apenas a carta do usuário logado
    carta = Carta.query.filter_by(nome=nome, user_id=current_user.id).first()
    
    if carta:
        carta.quantidade += qtd
    else:
        # ⚠️ Adicionando user_id ao criar nova carta
        carta = Carta(nome=nome, quantidade=qtd, user_id=current_user.id)
        db.session.add(carta)
        
    db.session.commit()
    flash("Carta salva!")
    return redirect(url_for("index"))

@app.route("/importar_csv", methods=["POST"])
@login_required # Protegendo a rota
def importar_csv():
    file = request.files.get("arquivo")
    if not file or file.filename == "":
        flash("Selecione um CSV.")
        return redirect(url_for("index"))

    # Funções auxiliares (manter)
    import pandas as pd
    
    def ler_csv_flex(file_storage):
        # tenta detectar separador e remover BOM, lidando com vírgula/semicolons e Excel
        file_storage.stream.seek(0)
        try:
            df = pd.read_csv(file_storage, encoding="utf-8-sig", sep=None, engine="python")
            return df
        except Exception:
            pass
        # tenta com ';'
        file_storage.stream.seek(0)
        try:
            df = pd.read_csv(file_storage, encoding="utf-8-sig", sep=";")
            return df
        except Exception:
            pass
        # tenta com ','
        file_storage.stream.seek(0)
        df = pd.read_csv(file_storage, encoding="utf-8-sig", sep=",")
        return df

    # lê o CSV
    df = ler_csv_flex(file)

    # normaliza cabeçalhos: minúsculo + strip
    df.columns = [str(c).strip().lower() for c in df.columns]

    # mapeia variações comuns -> padroniza para 'nome' e 'quantidade'
    aliases = {
        "nome": ["nome", "card", "carde", "carta", "cardname", "card_name", "name", "título", "titulo"],
        "quantidade": ["quantidade", "qtd", "qty", "quant", "count", "amount", "numero", "número"]
    }

    def achar_col(alvos):
        for a in alvos:
            if a in df.columns:
                return a
        return None

    col_nome = achar_col(aliases["nome"])
    col_qtd = achar_col(aliases["quantidade"])

    # caso CSV sem header (duas colunas): assume colunas 0 e 1
    if col_nome is None or col_qtd is None:
        if df.shape[1] >= 2 and col_nome is None and col_qtd is None and set(df.columns) == {0, 1}:
            df.columns = ["nome", "quantidade"]
            col_nome, col_qtd = "nome", "quantidade"

    if col_nome is None or col_qtd is None:
        flash(f"CSV inválido. Cabeçalhos aceitos: nome/quantidade (variações como Nome, name, card_name, qtd, qty). Detectado: {list(df.columns)}")
        return redirect(url_for("index"))

    # garante tipos
    df["_nome_norm"] = df[col_nome].astype(str).str.strip()
    df["_qtd_norm"] = pd.to_numeric(df[col_qtd], errors="coerce").fillna(0).astype(int)

    # ignora linhas vazias
    df = df[df["_nome_norm"] != ""]

    # aplica no banco (substitui a quantidade da carta se já existir)
    import math
    alteradas = 0
    inseridas = 0
    for _, row in df.iterrows():
        nome = row["_nome_norm"]
        qtd = int(row["_qtd_norm"])
        if math.isnan(qtd) if isinstance(qtd, float) else False:
            qtd = 0
            
        # ⚠️ Modificando consulta para buscar apenas a carta do usuário logado
        carta = Carta.query.filter_by(nome=nome, user_id=current_user.id).first()
        
        if carta:
            carta.quantidade = qtd
            alteradas += 1
        else:
            # ⚠️ Adicionando user_id ao criar nova carta
            db.session.add(Carta(nome=nome, quantidade=qtd, user_id=current_user.id))
            inseridas += 1

    db.session.commit()
    flash(f"Importação concluída! Inseridas: {inseridas}, Atualizadas: {alteradas}.")
    return redirect(url_for("index"))

    
if __name__ == "__main__":
    app.run(debug=True)