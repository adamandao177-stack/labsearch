"""
FluoroML - Application d'entraînement de modèles ML à partir de données de fluorométrie
pour remplacer les analyses usuelles de laboratoire microbiologique.
"""

import os
import json
import uuid
import pickle
import sqlite3
import numpy as np
import pandas as pd
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename

from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge, Lasso
from sklearn.svm import SVR
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from sklearn.pipeline import Pipeline
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__)
CORS(app)

# Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
MODELS_FOLDER = os.path.join(BASE_DIR, 'trained_models')
DATABASE = os.path.join(BASE_DIR, 'data', 'fluoroml.db')
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(MODELS_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

# ─────────────────────────────────────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS strains (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        description TEXT,
        category TEXT,
        created_at TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS analyses (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        unit TEXT,
        description TEXT,
        min_value REAL,
        max_value REAL,
        created_at TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS bioproducts (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        description TEXT,
        category TEXT,
        created_at TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS datasets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        strain_id TEXT,
        analysis_id TEXT,
        bioproduct_id TEXT,
        filename TEXT,
        filepath TEXT,
        n_samples INTEGER,
        n_features INTEGER,
        feature_columns TEXT,
        target_column TEXT,
        created_at TEXT,
        FOREIGN KEY (strain_id) REFERENCES strains(id),
        FOREIGN KEY (analysis_id) REFERENCES analyses(id),
        FOREIGN KEY (bioproduct_id) REFERENCES bioproducts(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS trained_models (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        dataset_id TEXT,
        strain_id TEXT,
        analysis_id TEXT,
        bioproduct_id TEXT,
        algorithm TEXT,
        params TEXT,
        r2_train REAL,
        r2_test REAL,
        rmse_train REAL,
        rmse_test REAL,
        mae_test REAL,
        cv_score_mean REAL,
        cv_score_std REAL,
        model_path TEXT,
        scaler_path TEXT,
        feature_columns TEXT,
        target_column TEXT,
        created_at TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS predictions (
        id TEXT PRIMARY KEY,
        model_id TEXT,
        input_data TEXT,
        predicted_value REAL,
        prediction_unit TEXT,
        confidence_low REAL,
        confidence_high REAL,
        created_at TEXT,
        FOREIGN KEY (model_id) REFERENCES trained_models(id)
    )''')

    # Seed default data
    _seed_defaults(c)
    conn.commit()
    conn.close()

def _seed_defaults(c):
    now = datetime.utcnow().isoformat()

    default_strains = [
        ('Escherichia coli', 'Bactérie gram-négative modèle', 'Bactérie'),
        ('Bacillus subtilis', 'Bactérie gram-positive sporulante', 'Bactérie'),
        ('Saccharomyces cerevisiae', 'Levure de boulanger / bioéthanol', 'Levure'),
        ('Lactobacillus acidophilus', 'Bactérie lactique probiotique', 'Bactérie'),
        ('Aspergillus niger', 'Champignon filamenteux producteur d\'acide citrique', 'Champignon'),
        ('Clostridium acetobutylicum', 'Producteur de butanol (fermentation ABE)', 'Bactérie'),
        ('Streptomyces coelicolor', 'Producteur d\'antibiotiques', 'Bactérie'),
        ('Pichia pastoris', 'Levure méthylotrophique pour protéines recombinantes', 'Levure'),
    ]

    for name, desc, cat in default_strains:
        sid = str(uuid.uuid4())
        c.execute('INSERT OR IGNORE INTO strains (id,name,description,category,created_at) VALUES (?,?,?,?,?)',
                  (sid, name, desc, cat, now))

    default_analyses = [
        ('Biomasse sèche', 'g/L', 'Concentration en biomasse cellulaire sèche', 0, 100),
        ('Densité optique (DO600)', 'AU', 'Absorbance à 600 nm', 0, 20),
        ('Viscosité dynamique', 'mPa·s', 'Viscosité mesurée au viscosimètre', 0, 5000),
        ('Concentration en glucose', 'g/L', 'Glucose résiduel dans le milieu', 0, 200),
        ('pH', '', 'pH du milieu de culture', 0, 14),
        ('Viabilité cellulaire', '%', 'Pourcentage de cellules vivantes', 0, 100),
        ('Concentration en éthanol', 'g/L', 'Éthanol produit par fermentation', 0, 150),
        ('Acide lactique', 'g/L', 'Concentration en acide lactique', 0, 200),
        ('Protéines totales', 'mg/mL', 'Dosage des protéines par Bradford', 0, 50),
        ('Activité enzymatique', 'U/mL', 'Activité spécifique de l\'enzyme', 0, 1000),
        ('Turbidité (NTU)', 'NTU', 'Turbidité de la solution', 0, 10000),
        ('Nombre de cellules', '10⁶ UFC/mL', 'Comptage cellulaire par cytométrie', 0, 1000),
    ]

    for name, unit, desc, mn, mx in default_analyses:
        aid = str(uuid.uuid4())
        c.execute('INSERT OR IGNORE INTO analyses (id,name,unit,description,min_value,max_value,created_at) VALUES (?,?,?,?,?,?,?)',
                  (aid, name, unit, desc, mn, mx, now))

    default_bioproducts = [
        ('Éthanol', 'Alcool produit par fermentation alcoolique', 'Alcool'),
        ('Acide lactique', 'Acide produit par fermentation lactique', 'Acide organique'),
        ('Acide citrique', 'Acide tricarboxylique produit par A. niger', 'Acide organique'),
        ('Butanol', 'Solvant biologique issu de la fermentation ABE', 'Solvant'),
        ('Acide succinique', 'Acide dicarboxylique biosourcé', 'Acide organique'),
        ('Insuline recombinante', 'Protéine thérapeutique recombinante', 'Protéine'),
        ('Pénicilline', 'Antibiotique bêta-lactamine', 'Antibiotique'),
        ('Streptomycine', 'Antibiotique aminoglycoside', 'Antibiotique'),
        ('Acide hyaluronique', 'Biopolymère pour applications médicales', 'Biopolymère'),
        ('Poly-hydroxybutyrate (PHB)', 'Bioplastique microbien', 'Bioplastique'),
        ('Cellulase', 'Enzyme de dégradation de la cellulose', 'Enzyme'),
        ('Amylase', 'Enzyme de dégradation de l\'amidon', 'Enzyme'),
        ('Lycopène', 'Pigment caroténoïde à valeur ajoutée', 'Pigment'),
        ('Bioéthanol 2G', 'Éthanol issu de biomasse lignocellulosique', 'Alcool'),
    ]

    for name, desc, cat in default_bioproducts:
        bid = str(uuid.uuid4())
        c.execute('INSERT OR IGNORE INTO bioproducts (id,name,description,category,created_at) VALUES (?,?,?,?,?)',
                  (bid, name, desc, cat, now))


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

ALGORITHMS = {
    'random_forest': {
        'label': 'Random Forest',
        'class': RandomForestRegressor,
        'default_params': {'n_estimators': 100, 'random_state': 42, 'n_jobs': -1}
    },
    'gradient_boosting': {
        'label': 'Gradient Boosting',
        'class': GradientBoostingRegressor,
        'default_params': {'n_estimators': 100, 'random_state': 42}
    },
    'linear_regression': {
        'label': 'Régression Linéaire',
        'class': LinearRegression,
        'default_params': {}
    },
    'ridge': {
        'label': 'Ridge (L2)',
        'class': Ridge,
        'default_params': {'alpha': 1.0}
    },
    'lasso': {
        'label': 'Lasso (L1)',
        'class': Lasso,
        'default_params': {'alpha': 0.1}
    },
    'svr': {
        'label': 'SVM (SVR)',
        'class': SVR,
        'default_params': {'kernel': 'rbf', 'C': 10, 'epsilon': 0.1}
    },
    'mlp': {
        'label': 'Réseau de neurones (MLP)',
        'class': MLPRegressor,
        'default_params': {'hidden_layer_sizes': (100, 50), 'max_iter': 500, 'random_state': 42}
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES — PAGES
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


# ─────────────────────────────────────────────────────────────────────────────
# API — STRAINS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/strains', methods=['GET'])
def get_strains():
    conn = get_db()
    rows = conn.execute('SELECT * FROM strains ORDER BY name').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/strains', methods=['POST'])
def create_strain():
    data = request.json
    conn = get_db()
    sid = str(uuid.uuid4())
    try:
        conn.execute(
            'INSERT INTO strains (id,name,description,category,created_at) VALUES (?,?,?,?,?)',
            (sid, data['name'], data.get('description',''), data.get('category',''), datetime.utcnow().isoformat())
        )
        conn.commit()
        row = conn.execute('SELECT * FROM strains WHERE id=?', (sid,)).fetchone()
        conn.close()
        return jsonify(dict(row)), 201
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Une souche avec ce nom existe déjà'}), 409

@app.route('/api/strains/<sid>', methods=['PUT'])
def update_strain(sid):
    data = request.json
    conn = get_db()
    conn.execute('UPDATE strains SET name=?,description=?,category=? WHERE id=?',
                 (data['name'], data.get('description',''), data.get('category',''), sid))
    conn.commit()
    row = conn.execute('SELECT * FROM strains WHERE id=?', (sid,)).fetchone()
    conn.close()
    return jsonify(dict(row))

@app.route('/api/strains/<sid>', methods=['DELETE'])
def delete_strain(sid):
    conn = get_db()
    conn.execute('DELETE FROM strains WHERE id=?', (sid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# API — ANALYSES
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/analyses', methods=['GET'])
def get_analyses():
    conn = get_db()
    rows = conn.execute('SELECT * FROM analyses ORDER BY name').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/analyses', methods=['POST'])
def create_analysis():
    data = request.json
    conn = get_db()
    aid = str(uuid.uuid4())
    try:
        conn.execute(
            'INSERT INTO analyses (id,name,unit,description,min_value,max_value,created_at) VALUES (?,?,?,?,?,?,?)',
            (aid, data['name'], data.get('unit',''), data.get('description',''),
             data.get('min_value'), data.get('max_value'), datetime.utcnow().isoformat())
        )
        conn.commit()
        row = conn.execute('SELECT * FROM analyses WHERE id=?', (aid,)).fetchone()
        conn.close()
        return jsonify(dict(row)), 201
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Une analyse avec ce nom existe déjà'}), 409

@app.route('/api/analyses/<aid>', methods=['PUT'])
def update_analysis(aid):
    data = request.json
    conn = get_db()
    conn.execute('UPDATE analyses SET name=?,unit=?,description=?,min_value=?,max_value=? WHERE id=?',
                 (data['name'], data.get('unit',''), data.get('description',''),
                  data.get('min_value'), data.get('max_value'), aid))
    conn.commit()
    row = conn.execute('SELECT * FROM analyses WHERE id=?', (aid,)).fetchone()
    conn.close()
    return jsonify(dict(row))

@app.route('/api/analyses/<aid>', methods=['DELETE'])
def delete_analysis(aid):
    conn = get_db()
    conn.execute('DELETE FROM analyses WHERE id=?', (aid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# API — BIOPRODUCTS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/bioproducts', methods=['GET'])
def get_bioproducts():
    conn = get_db()
    rows = conn.execute('SELECT * FROM bioproducts ORDER BY name').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/bioproducts', methods=['POST'])
def create_bioproduct():
    data = request.json
    conn = get_db()
    bid = str(uuid.uuid4())
    try:
        conn.execute(
            'INSERT INTO bioproducts (id,name,description,category,created_at) VALUES (?,?,?,?,?)',
            (bid, data['name'], data.get('description',''), data.get('category',''), datetime.utcnow().isoformat())
        )
        conn.commit()
        row = conn.execute('SELECT * FROM bioproducts WHERE id=?', (bid,)).fetchone()
        conn.close()
        return jsonify(dict(row)), 201
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Un bioproduit avec ce nom existe déjà'}), 409

@app.route('/api/bioproducts/<bid>', methods=['PUT'])
def update_bioproduct(bid):
    data = request.json
    conn = get_db()
    conn.execute('UPDATE bioproducts SET name=?,description=?,category=? WHERE id=?',
                 (data['name'], data.get('description',''), data.get('category',''), bid))
    conn.commit()
    row = conn.execute('SELECT * FROM bioproducts WHERE id=?', (bid,)).fetchone()
    conn.close()
    return jsonify(dict(row))

@app.route('/api/bioproducts/<bid>', methods=['DELETE'])
def delete_bioproduct(bid):
    conn = get_db()
    conn.execute('DELETE FROM bioproducts WHERE id=?', (bid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# API — DATASETS
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/datasets', methods=['GET'])
def get_datasets():
    conn = get_db()
    rows = conn.execute('''
        SELECT d.*, s.name as strain_name, a.name as analysis_name,
               a.unit as analysis_unit, b.name as bioproduct_name
        FROM datasets d
        LEFT JOIN strains s ON d.strain_id = s.id
        LEFT JOIN analyses a ON d.analysis_id = a.id
        LEFT JOIN bioproducts b ON d.bioproduct_id = b.id
        ORDER BY d.created_at DESC
    ''').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/datasets/<did>', methods=['GET'])
def get_dataset(did):
    conn = get_db()
    row = conn.execute('SELECT * FROM datasets WHERE id=?', (did,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Dataset introuvable'}), 404
    d = dict(row)
    # Load preview
    try:
        if d['filepath'].endswith('.csv'):
            df = pd.read_csv(d['filepath'], nrows=10)
        else:
            df = pd.read_excel(d['filepath'], nrows=10)
        d['preview'] = df.to_dict(orient='records')
        d['columns'] = list(df.columns)
    except Exception:
        d['preview'] = []
        d['columns'] = []
    return jsonify(d)

@app.route('/api/datasets/upload', methods=['POST'])
def upload_dataset():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier fourni'}), 400
    file = request.files['file']
    if not file or not allowed_file(file.filename):
        return jsonify({'error': 'Format de fichier non supporté (CSV, XLSX, XLS)'}), 400

    meta = request.form
    filename = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4()}_{filename}"
    filepath = os.path.join(UPLOAD_FOLDER, unique_name)
    file.save(filepath)

    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(filepath)
        else:
            df = pd.read_excel(filepath)
    except Exception as e:
        os.remove(filepath)
        return jsonify({'error': f'Erreur de lecture: {str(e)}'}), 400

    did = str(uuid.uuid4())
    conn = get_db()
    conn.execute('''INSERT INTO datasets
        (id,name,strain_id,analysis_id,bioproduct_id,filename,filepath,
         n_samples,n_features,feature_columns,target_column,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)''',
        (did, meta.get('name', filename), meta.get('strain_id'), meta.get('analysis_id'),
         meta.get('bioproduct_id'), filename, filepath, len(df),
         len(df.columns), json.dumps(list(df.columns)),
         meta.get('target_column', df.columns[-1]), datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()

    return jsonify({
        'id': did,
        'columns': list(df.columns),
        'n_samples': len(df),
        'preview': df.head(5).to_dict(orient='records')
    }), 201

@app.route('/api/datasets/<did>', methods=['DELETE'])
def delete_dataset(did):
    conn = get_db()
    row = conn.execute('SELECT * FROM datasets WHERE id=?', (did,)).fetchone()
    if row and os.path.exists(row['filepath']):
        os.remove(row['filepath'])
    conn.execute('DELETE FROM datasets WHERE id=?', (did,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# API — MODEL TRAINING
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/algorithms', methods=['GET'])
def get_algorithms():
    return jsonify([{'key': k, 'label': v['label']} for k, v in ALGORITHMS.items()])

@app.route('/api/models/train', methods=['POST'])
def train_model():
    data = request.json
    dataset_id = data.get('dataset_id')
    algorithm_key = data.get('algorithm', 'random_forest')
    feature_cols = data.get('feature_columns', [])
    target_col = data.get('target_column')
    model_name = data.get('name', f'Modèle {algorithm_key}')
    test_size = float(data.get('test_size', 0.2))
    custom_params = data.get('params', {})

    # Load dataset
    conn = get_db()
    ds = conn.execute('SELECT * FROM datasets WHERE id=?', (dataset_id,)).fetchone()
    conn.close()
    if not ds:
        return jsonify({'error': 'Dataset introuvable'}), 404

    try:
        if ds['filepath'].endswith('.csv'):
            df = pd.read_csv(ds['filepath'])
        else:
            df = pd.read_excel(ds['filepath'])
    except Exception as e:
        return jsonify({'error': f'Erreur de lecture du dataset: {str(e)}'}), 400

    if not feature_cols:
        feature_cols = [c for c in df.columns if c != target_col]
    if not target_col:
        target_col = df.columns[-1]

    missing = [c for c in feature_cols + [target_col] if c not in df.columns]
    if missing:
        return jsonify({'error': f'Colonnes introuvables: {missing}'}), 400

    df_clean = df[feature_cols + [target_col]].dropna()
    X = df_clean[feature_cols].values
    y = df_clean[target_col].values

    if len(X) < 10:
        return jsonify({'error': 'Pas assez de données (minimum 10 échantillons)'}), 400

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)

    algo_conf = ALGORITHMS.get(algorithm_key)
    if not algo_conf:
        return jsonify({'error': 'Algorithme inconnu'}), 400

    params = {**algo_conf['default_params'], **custom_params}
    model = algo_conf['class'](**params)
    scaler = StandardScaler()

    pipeline = Pipeline([('scaler', scaler), ('model', model)])
    pipeline.fit(X_train, y_train)

    y_pred_train = pipeline.predict(X_train)
    y_pred_test = pipeline.predict(X_test)

    r2_train = float(r2_score(y_train, y_pred_train))
    r2_test = float(r2_score(y_test, y_pred_test))
    rmse_train = float(np.sqrt(mean_squared_error(y_train, y_pred_train)))
    rmse_test = float(np.sqrt(mean_squared_error(y_test, y_pred_test)))
    mae_test = float(mean_absolute_error(y_test, y_pred_test))

    cv_scores = cross_val_score(pipeline, X, y, cv=min(5, len(X)//2), scoring='r2')
    cv_mean = float(cv_scores.mean())
    cv_std = float(cv_scores.std())

    # Save model
    mid = str(uuid.uuid4())
    model_path = os.path.join(MODELS_FOLDER, f'{mid}_model.pkl')
    with open(model_path, 'wb') as f:
        pickle.dump(pipeline, f)

    # Persist in DB
    conn = get_db()
    conn.execute('''INSERT INTO trained_models
        (id,name,dataset_id,strain_id,analysis_id,bioproduct_id,algorithm,params,
         r2_train,r2_test,rmse_train,rmse_test,mae_test,cv_score_mean,cv_score_std,
         model_path,scaler_path,feature_columns,target_column,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (mid, model_name, dataset_id, ds['strain_id'], ds['analysis_id'],
         ds['bioproduct_id'], algorithm_key, json.dumps(params),
         r2_train, r2_test, rmse_train, rmse_test, mae_test, cv_mean, cv_std,
         model_path, '', json.dumps(feature_cols), target_col, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()

    # Scatter data for plot
    scatter_data = {
        'y_true': y_test.tolist(),
        'y_pred': y_pred_test.tolist()
    }

    return jsonify({
        'model_id': mid,
        'r2_train': r2_train,
        'r2_test': r2_test,
        'rmse_train': rmse_train,
        'rmse_test': rmse_test,
        'mae_test': mae_test,
        'cv_score_mean': cv_mean,
        'cv_score_std': cv_std,
        'n_samples': len(X),
        'n_train': len(X_train),
        'n_test': len(X_test),
        'scatter_data': scatter_data,
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
# API — MODELS LIST / DETAIL / DELETE
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/models', methods=['GET'])
def list_models():
    conn = get_db()
    rows = conn.execute('''
        SELECT m.*, s.name as strain_name, a.name as analysis_name,
               a.unit as analysis_unit, b.name as bioproduct_name
        FROM trained_models m
        LEFT JOIN strains s ON m.strain_id = s.id
        LEFT JOIN analyses a ON m.analysis_id = a.id
        LEFT JOIN bioproducts b ON m.bioproduct_id = b.id
        ORDER BY m.created_at DESC
    ''').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/models/<mid>', methods=['GET'])
def get_model(mid):
    conn = get_db()
    row = conn.execute('''
        SELECT m.*, s.name as strain_name, a.name as analysis_name,
               a.unit as analysis_unit, b.name as bioproduct_name
        FROM trained_models m
        LEFT JOIN strains s ON m.strain_id = s.id
        LEFT JOIN analyses a ON m.analysis_id = a.id
        LEFT JOIN bioproducts b ON m.bioproduct_id = b.id
        WHERE m.id=?
    ''', (mid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({'error': 'Modèle introuvable'}), 404
    return jsonify(dict(row))

@app.route('/api/models/<mid>', methods=['DELETE'])
def delete_model(mid):
    conn = get_db()
    row = conn.execute('SELECT * FROM trained_models WHERE id=?', (mid,)).fetchone()
    if row and os.path.exists(row['model_path']):
        os.remove(row['model_path'])
    conn.execute('DELETE FROM trained_models WHERE id=?', (mid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────────────────────────────────────
# API — PREDICTION
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/predict', methods=['POST'])
def predict():
    data = request.json
    model_id = data.get('model_id')
    input_values = data.get('input_values', {})

    conn = get_db()
    m = conn.execute('''
        SELECT m.*, a.unit as analysis_unit
        FROM trained_models m
        LEFT JOIN analyses a ON m.analysis_id = a.id
        WHERE m.id=?
    ''', (model_id,)).fetchone()
    conn.close()
    if not m:
        return jsonify({'error': 'Modèle introuvable'}), 404

    feature_cols = json.loads(m['feature_columns'])
    try:
        pipeline = pickle.load(open(m['model_path'], 'rb'))
    except Exception as e:
        return jsonify({'error': f'Impossible de charger le modèle: {str(e)}'}), 500

    try:
        X = np.array([[float(input_values[c]) for c in feature_cols]])
    except (KeyError, ValueError) as e:
        return jsonify({'error': f'Valeur manquante ou invalide: {str(e)}'}), 400

    predicted = float(pipeline.predict(X)[0])

    # Rough confidence interval (±2*RMSE)
    rmse = m['rmse_test'] or 0
    pid = str(uuid.uuid4())
    conn = get_db()
    conn.execute('''INSERT INTO predictions
        (id,model_id,input_data,predicted_value,prediction_unit,confidence_low,confidence_high,created_at)
        VALUES (?,?,?,?,?,?,?,?)''',
        (pid, model_id, json.dumps(input_values), predicted,
         m['analysis_unit'], predicted - 2*rmse, predicted + 2*rmse,
         datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()

    return jsonify({
        'predicted_value': predicted,
        'unit': m['analysis_unit'],
        'confidence_low': predicted - 2*rmse,
        'confidence_high': predicted + 2*rmse,
        'feature_columns': feature_cols,
    })

@app.route('/api/predict/batch', methods=['POST'])
def predict_batch():
    if 'file' not in request.files:
        return jsonify({'error': 'Aucun fichier fourni'}), 400
    file = request.files['file']
    model_id = request.form.get('model_id')

    conn = get_db()
    m = conn.execute('''
        SELECT m.*, a.unit as analysis_unit
        FROM trained_models m LEFT JOIN analyses a ON m.analysis_id = a.id WHERE m.id=?
    ''', (model_id,)).fetchone()
    conn.close()
    if not m:
        return jsonify({'error': 'Modèle introuvable'}), 404

    feature_cols = json.loads(m['feature_columns'])
    try:
        pipeline = pickle.load(open(m['model_path'], 'rb'))
    except Exception as e:
        return jsonify({'error': f'Impossible de charger le modèle: {str(e)}'}), 500

    filename = secure_filename(file.filename)
    tmp_path = os.path.join(UPLOAD_FOLDER, f'tmp_{uuid.uuid4()}_{filename}')
    file.save(tmp_path)
    try:
        df = pd.read_csv(tmp_path) if filename.endswith('.csv') else pd.read_excel(tmp_path)
        X = df[feature_cols].values
        preds = pipeline.predict(X).tolist()
        df['prediction'] = preds
        results = df.to_dict(orient='records')
    except Exception as e:
        os.remove(tmp_path)
        return jsonify({'error': str(e)}), 400
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return jsonify({'predictions': results, 'unit': m['analysis_unit']})


# ─────────────────────────────────────────────────────────────────────────────
# API — STATS / DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────

@app.route('/api/stats', methods=['GET'])
def get_stats():
    conn = get_db()
    stats = {
        'n_strains': conn.execute('SELECT COUNT(*) FROM strains').fetchone()[0],
        'n_analyses': conn.execute('SELECT COUNT(*) FROM analyses').fetchone()[0],
        'n_bioproducts': conn.execute('SELECT COUNT(*) FROM bioproducts').fetchone()[0],
        'n_datasets': conn.execute('SELECT COUNT(*) FROM datasets').fetchone()[0],
        'n_models': conn.execute('SELECT COUNT(*) FROM trained_models').fetchone()[0],
        'n_predictions': conn.execute('SELECT COUNT(*) FROM predictions').fetchone()[0],
        'best_model': None,
    }
    best = conn.execute(
        'SELECT id, name, r2_test, algorithm FROM trained_models ORDER BY r2_test DESC LIMIT 1'
    ).fetchone()
    if best:
        stats['best_model'] = dict(best)
    conn.close()
    return jsonify(stats)


if __name__ == '__main__':
    init_db()
    print("\n" + "="*60)
    print("  FluoroML — Entraînement de modèles fluorométrie")
    print("  http://localhost:5000")
    print("="*60 + "\n")
    app.run(debug=True, host='0.0.0.0', port=5000)
