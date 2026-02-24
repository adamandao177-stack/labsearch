import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify, flash
from models import db, Substrate, Experiment, GHGMeasurement

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "fermentation-ghg-secret-2024")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///fermentation.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)


# ---------------------------------------------------------------------------
# Seed data
# ---------------------------------------------------------------------------

SEED_SUBSTRATES = [
    dict(
        name="Glucose pur",
        category="raffine",
        description="Glucose analytique (>99%), substrat de référence standard",
        total_solids_pct=100,
        volatile_solids_pct=100,
        total_carbon_pct=40,
        total_nitrogen_pct=0,
        cn_ratio=None,
    ),
    dict(
        name="Peptone de caséine",
        category="raffine",
        description="Peptone tryptique de caséine – milieu riche en azote organique",
        total_solids_pct=95,
        volatile_solids_pct=90,
        total_carbon_pct=45,
        total_nitrogen_pct=13,
        cn_ratio=3.5,
    ),
    dict(
        name="Vinasse de distillerie",
        category="residuel",
        description="Effluent résiduel de distillation alcoolique, riche en sucres fermentescibles",
        total_solids_pct=8.5,
        volatile_solids_pct=6.2,
        total_carbon_pct=3.1,
        total_nitrogen_pct=0.35,
        cn_ratio=8.9,
    ),
    dict(
        name="Lactosérum de fromagerie",
        category="residuel",
        description="Petit-lait issu de la coagulation fromagère – lactose + protéines solubles",
        total_solids_pct=6.3,
        volatile_solids_pct=5.8,
        total_carbon_pct=2.8,
        total_nitrogen_pct=0.18,
        cn_ratio=15.6,
    ),
    dict(
        name="Marc de raisin",
        category="residuel",
        description="Résidu solide de pressage du raisin – peau, pépins, rafles",
        total_solids_pct=55,
        volatile_solids_pct=48,
        total_carbon_pct=22,
        total_nitrogen_pct=1.2,
        cn_ratio=18.3,
    ),
    dict(
        name="Eau usée agro-alimentaire",
        category="residuel",
        description="Effluent de traitement en IAA, DCO élevée, facilement fermentescible",
        total_solids_pct=3.2,
        volatile_solids_pct=2.7,
        total_carbon_pct=1.1,
        total_nitrogen_pct=0.09,
        cn_ratio=12.2,
    ),
    dict(
        name="Boue d'épuration",
        category="residuel",
        description="Boue primaire/secondaire de station d'épuration municipale",
        total_solids_pct=4.0,
        volatile_solids_pct=2.5,
        total_carbon_pct=1.8,
        total_nitrogen_pct=0.22,
        cn_ratio=8.2,
    ),
    dict(
        name="Fumier bovin",
        category="residuel",
        description="Déjection bovine fraîche – riche en cellulose et hémicellulose",
        total_solids_pct=25,
        volatile_solids_pct=19,
        total_carbon_pct=11,
        total_nitrogen_pct=0.6,
        cn_ratio=18.3,
    ),
]


def seed_database():
    if Substrate.query.count() == 0:
        for s in SEED_SUBSTRATES:
            db.session.add(Substrate(**s))
        db.session.commit()


# ---------------------------------------------------------------------------
# Context helpers
# ---------------------------------------------------------------------------

FERMENTATION_TYPES = [
    ("anaerobie", "Anaérobie"),
    ("aerobie", "Aérobie"),
    ("mixte", "Mixte / Facultatif"),
]

STATUS_LABELS = {
    "en_cours": "En cours",
    "terminee": "Terminée",
    "archivee": "Archivée",
}

STATUS_COLORS = {
    "en_cours": "success",
    "terminee": "primary",
    "archivee": "secondary",
}


@app.context_processor
def inject_globals():
    return dict(
        fermentation_types=FERMENTATION_TYPES,
        status_labels=STATUS_LABELS,
        status_colors=STATUS_COLORS,
        now=datetime.utcnow(),
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    total_exp = Experiment.query.count()
    running = Experiment.query.filter_by(status="en_cours").count()
    total_measures = GHGMeasurement.query.count()
    substrates = Substrate.query.all()
    recent_experiments = (
        Experiment.query.order_by(Experiment.created_at.desc()).limit(5).all()
    )

    # Statistiques GES globales (dernières mesures)
    latest_measures = GHGMeasurement.query.order_by(
        GHGMeasurement.measured_at.desc()
    ).limit(20).all()
    avg_co2 = (
        sum(m.co2_ppm for m in latest_measures if m.co2_ppm) / len(latest_measures)
        if latest_measures
        else 0
    )
    avg_ch4 = (
        sum(m.ch4_ppm for m in latest_measures if m.ch4_ppm) / len(latest_measures)
        if latest_measures
        else 0
    )

    return render_template(
        "index.html",
        total_exp=total_exp,
        running=running,
        total_measures=total_measures,
        substrates=substrates,
        recent_experiments=recent_experiments,
        avg_co2=round(avg_co2, 1),
        avg_ch4=round(avg_ch4, 1),
    )


# ---------------------------------------------------------------------------
# Substrats
# ---------------------------------------------------------------------------

@app.route("/substrats")
def substrats():
    raffinés = Substrate.query.filter_by(category="raffine").all()
    résiduels = Substrate.query.filter_by(category="residuel").all()
    return render_template("substrats.html", raffines=raffinés, residuels=résiduels)


@app.route("/substrats/nouveau", methods=["GET", "POST"])
def nouveau_substrat():
    if request.method == "POST":
        cn = request.form.get("cn_ratio") or None
        sub = Substrate(
            name=request.form["name"],
            category=request.form["category"],
            description=request.form.get("description"),
            total_solids_pct=float(request.form.get("total_solids_pct") or 0) or None,
            volatile_solids_pct=float(request.form.get("volatile_solids_pct") or 0) or None,
            total_carbon_pct=float(request.form.get("total_carbon_pct") or 0) or None,
            total_nitrogen_pct=float(request.form.get("total_nitrogen_pct") or 0) or None,
            cn_ratio=float(cn) if cn else None,
        )
        db.session.add(sub)
        db.session.commit()
        flash(f"Substrat « {sub.name} » créé avec succès.", "success")
        return redirect(url_for("substrats"))
    return render_template("nouveau_substrat.html")


# ---------------------------------------------------------------------------
# Expériences
# ---------------------------------------------------------------------------

@app.route("/experiences")
def experiences():
    status_filter = request.args.get("status", "")
    query = Experiment.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    exps = query.order_by(Experiment.created_at.desc()).all()
    substrates = Substrate.query.order_by(Substrate.name).all()
    return render_template(
        "experiences.html", experiences=exps, substrates=substrates, status_filter=status_filter
    )


@app.route("/experiences/nouvelle", methods=["GET", "POST"])
def nouvelle_experience():
    substrates = Substrate.query.order_by(Substrate.name).all()
    if request.method == "POST":
        exp = Experiment(
            name=request.form["name"],
            substrate_id=int(request.form["substrate_id"]),
            microorganism=request.form.get("microorganism"),
            fermentation_type=request.form.get("fermentation_type", "anaerobie"),
            temperature_c=float(request.form.get("temperature_c") or 37),
            initial_ph=float(request.form.get("initial_ph") or 7.0),
            inoculum_pct=float(request.form.get("inoculum_pct") or 10),
            working_volume_l=float(request.form.get("working_volume_l") or 1),
            substrate_mass_g=float(request.form.get("substrate_mass_g") or 0) or None,
            duration_days=int(request.form.get("duration_days") or 30),
            notes=request.form.get("notes"),
            status="en_cours",
            started_at=datetime.utcnow(),
        )
        db.session.add(exp)
        db.session.commit()
        flash(f"Expérience « {exp.name} » créée.", "success")
        return redirect(url_for("experience_detail", exp_id=exp.id))
    return render_template("nouvelle_experience.html", substrates=substrates)


@app.route("/experiences/<int:exp_id>")
def experience_detail(exp_id):
    exp = Experiment.query.get_or_404(exp_id)
    measures = (
        GHGMeasurement.query.filter_by(experiment_id=exp_id)
        .order_by(GHGMeasurement.day)
        .all()
    )
    return render_template("experience_detail.html", exp=exp, measures=measures)


@app.route("/experiences/<int:exp_id>/statut", methods=["POST"])
def update_statut(exp_id):
    exp = Experiment.query.get_or_404(exp_id)
    exp.status = request.form.get("status", exp.status)
    db.session.commit()
    flash("Statut mis à jour.", "info")
    return redirect(url_for("experience_detail", exp_id=exp_id))


@app.route("/experiences/<int:exp_id>/supprimer", methods=["POST"])
def supprimer_experience(exp_id):
    exp = Experiment.query.get_or_404(exp_id)
    db.session.delete(exp)
    db.session.commit()
    flash("Expérience supprimée.", "warning")
    return redirect(url_for("experiences"))


# ---------------------------------------------------------------------------
# Mesures GES
# ---------------------------------------------------------------------------

@app.route("/experiences/<int:exp_id>/mesures/nouvelle", methods=["GET", "POST"])
def nouvelle_mesure(exp_id):
    exp = Experiment.query.get_or_404(exp_id)
    if request.method == "POST":

        def _f(key):
            v = request.form.get(key, "").strip()
            return float(v) if v else None

        m = GHGMeasurement(
            experiment_id=exp_id,
            day=int(request.form.get("day", 0)),
            co2_ppm=_f("co2_ppm"),
            ch4_ppm=_f("ch4_ppm"),
            n2o_ppm=_f("n2o_ppm"),
            h2s_ppm=_f("h2s_ppm"),
            h2_ppm=_f("h2_ppm"),
            cumulative_biogas_ml=_f("cumulative_biogas_ml"),
            cumulative_co2_ml=_f("cumulative_co2_ml"),
            cumulative_ch4_ml=_f("cumulative_ch4_ml"),
            bmp=_f("bmp"),
            ph=_f("ph"),
            temperature_c=_f("temperature_c"),
            redox_mv=_f("redox_mv"),
            notes=request.form.get("notes"),
            measured_at=datetime.utcnow(),
        )
        db.session.add(m)
        db.session.commit()
        flash(f"Mesure J{m.day} enregistrée.", "success")
        return redirect(url_for("experience_detail", exp_id=exp_id))
    return render_template("nouvelle_mesure.html", exp=exp)


@app.route("/mesures/<int:m_id>/supprimer", methods=["POST"])
def supprimer_mesure(m_id):
    m = GHGMeasurement.query.get_or_404(m_id)
    exp_id = m.experiment_id
    db.session.delete(m)
    db.session.commit()
    flash("Mesure supprimée.", "warning")
    return redirect(url_for("experience_detail", exp_id=exp_id))


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@app.route("/analytics")
def analytics():
    experiments = Experiment.query.order_by(Experiment.name).all()
    substrates = Substrate.query.all()
    return render_template("analytics.html", experiments=experiments, substrates=substrates)


# ---------------------------------------------------------------------------
# API JSON (pour les graphiques Plotly)
# ---------------------------------------------------------------------------

@app.route("/api/experience/<int:exp_id>/ghg")
def api_ghg(exp_id):
    measures = (
        GHGMeasurement.query.filter_by(experiment_id=exp_id)
        .order_by(GHGMeasurement.day)
        .all()
    )
    return jsonify([m.to_dict() for m in measures])


@app.route("/api/comparaison")
def api_comparaison():
    """Retourne le BMP moyen et les émissions par substrat (raffiné vs résiduel)."""
    substrates = Substrate.query.all()
    result = []
    for sub in substrates:
        exps = sub.experiments
        all_measures = [m for e in exps for m in e.measurements]
        if not all_measures:
            continue
        result.append({
            "substrate": sub.name,
            "category": sub.category,
            "avg_co2_ppm": round(
                sum(m.co2_ppm for m in all_measures if m.co2_ppm) /
                max(1, len([m for m in all_measures if m.co2_ppm])), 2
            ),
            "avg_ch4_ppm": round(
                sum(m.ch4_ppm for m in all_measures if m.ch4_ppm) /
                max(1, len([m for m in all_measures if m.ch4_ppm])), 2
            ),
            "avg_bmp": round(
                sum(m.bmp for m in all_measures if m.bmp) /
                max(1, len([m for m in all_measures if m.bmp])), 2
            ),
            "avg_gwp": round(
                sum(m.gwp_co2_eq() for m in all_measures) / max(1, len(all_measures)), 2
            ),
            "n_experiments": len(exps),
            "n_measures": len(all_measures),
        })
    return jsonify(result)


@app.route("/api/experience/<int:exp_id>/bilan")
def api_bilan(exp_id):
    exp = Experiment.query.get_or_404(exp_id)
    measures = GHGMeasurement.query.filter_by(experiment_id=exp_id).all()
    if not measures:
        return jsonify({"error": "Aucune mesure"})
    total_gwp = sum(m.gwp_co2_eq() for m in measures)
    max_bmp = max((m.bmp for m in measures if m.bmp), default=0)
    return jsonify({
        "experiment": exp.name,
        "substrate": exp.substrate.name,
        "category": exp.substrate.category,
        "total_gwp_co2eq": round(total_gwp, 2),
        "max_bmp_ml_g": round(max_bmp, 2),
        "n_measures": len(measures),
        "fermentation_type": exp.fermentation_type,
    })


# ---------------------------------------------------------------------------
# Init & run
# ---------------------------------------------------------------------------

with app.app_context():
    db.create_all()
    seed_database()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
