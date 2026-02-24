from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Substrate(db.Model):
    """Substrat fermentescible (raffiné ou résiduel)."""
    __tablename__ = "substrates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(20), nullable=False)  # 'raffine' | 'residuel'
    description = db.Column(db.Text)
    # Composition indicative (% MS)
    total_solids_pct = db.Column(db.Float)       # Matière sèche %
    volatile_solids_pct = db.Column(db.Float)    # Matière volatile %
    total_carbon_pct = db.Column(db.Float)       # Carbone total %
    total_nitrogen_pct = db.Column(db.Float)     # Azote total %
    cn_ratio = db.Column(db.Float)               # Rapport C/N
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    experiments = db.relationship("Experiment", backref="substrate", lazy=True)

    @property
    def label(self):
        tag = "Raffiné" if self.category == "raffine" else "Résiduel"
        return f"{self.name} [{tag}]"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "total_solids_pct": self.total_solids_pct,
            "volatile_solids_pct": self.volatile_solids_pct,
            "total_carbon_pct": self.total_carbon_pct,
            "total_nitrogen_pct": self.total_nitrogen_pct,
            "cn_ratio": self.cn_ratio,
        }


class Experiment(db.Model):
    """Expérience de fermentation microbienne."""
    __tablename__ = "experiments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    substrate_id = db.Column(db.Integer, db.ForeignKey("substrates.id"), nullable=False)
    microorganism = db.Column(db.String(150))          # ex: Clostridium, Saccharomyces...
    fermentation_type = db.Column(db.String(50))       # anaerobie | aerobie | mixte
    temperature_c = db.Column(db.Float)                # °C
    initial_ph = db.Column(db.Float)
    inoculum_pct = db.Column(db.Float)                 # % v/v
    working_volume_l = db.Column(db.Float)             # Volume de travail (L)
    substrate_mass_g = db.Column(db.Float)             # Masse substrat (g MS)
    duration_days = db.Column(db.Integer)
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default="en_cours")  # en_cours | terminee | archivee
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    measurements = db.relationship(
        "GHGMeasurement", backref="experiment", lazy=True, cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "substrate_id": self.substrate_id,
            "substrate_name": self.substrate.name if self.substrate else None,
            "substrate_category": self.substrate.category if self.substrate else None,
            "microorganism": self.microorganism,
            "fermentation_type": self.fermentation_type,
            "temperature_c": self.temperature_c,
            "initial_ph": self.initial_ph,
            "inoculum_pct": self.inoculum_pct,
            "working_volume_l": self.working_volume_l,
            "substrate_mass_g": self.substrate_mass_g,
            "duration_days": self.duration_days,
            "status": self.status,
            "started_at": self.started_at.isoformat() if self.started_at else None,
        }


class GHGMeasurement(db.Model):
    """Mesure ponctuelle de gaz à effet de serre (CO₂, CH₄, N₂O, H₂S)."""
    __tablename__ = "ghg_measurements"

    id = db.Column(db.Integer, primary_key=True)
    experiment_id = db.Column(db.Integer, db.ForeignKey("experiments.id"), nullable=False)
    day = db.Column(db.Integer, nullable=False)          # Jour de fermentation
    measured_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Concentrations en ppm (parties par million)
    co2_ppm = db.Column(db.Float)                        # Dioxyde de carbone
    ch4_ppm = db.Column(db.Float)                        # Méthane
    n2o_ppm = db.Column(db.Float)                        # Protoxyde d'azote
    h2s_ppm = db.Column(db.Float)                        # Sulfure d'hydrogène
    h2_ppm = db.Column(db.Float)                         # Hydrogène (traceur)

    # Volumes cumulés (mL/g MV)
    cumulative_biogas_ml = db.Column(db.Float)
    cumulative_co2_ml = db.Column(db.Float)
    cumulative_ch4_ml = db.Column(db.Float)

    # Potentiel Méthane (mL CH₄ / g MV)
    bmp = db.Column(db.Float)                            # Biochemical Methane Potential

    # Paramètres physicochimiques in situ
    ph = db.Column(db.Float)
    temperature_c = db.Column(db.Float)
    redox_mv = db.Column(db.Float)                       # Potentiel redox (mV)

    notes = db.Column(db.Text)

    def gwp_co2_eq(self):
        """
        Calcul des équivalents CO₂ (GWP 100 ans, GIEC AR6).
        CO₂ = 1 | CH₄ = 29.8 | N₂O = 273
        """
        co2 = (self.co2_ppm or 0) * 1
        ch4 = (self.ch4_ppm or 0) * 29.8
        n2o = (self.n2o_ppm or 0) * 273
        return co2 + ch4 + n2o

    def to_dict(self):
        return {
            "id": self.id,
            "experiment_id": self.experiment_id,
            "day": self.day,
            "measured_at": self.measured_at.isoformat() if self.measured_at else None,
            "co2_ppm": self.co2_ppm,
            "ch4_ppm": self.ch4_ppm,
            "n2o_ppm": self.n2o_ppm,
            "h2s_ppm": self.h2s_ppm,
            "h2_ppm": self.h2_ppm,
            "cumulative_biogas_ml": self.cumulative_biogas_ml,
            "cumulative_co2_ml": self.cumulative_co2_ml,
            "cumulative_ch4_ml": self.cumulative_ch4_ml,
            "bmp": self.bmp,
            "ph": self.ph,
            "temperature_c": self.temperature_c,
            "redox_mv": self.redox_mv,
            "gwp_co2_eq": self.gwp_co2_eq(),
            "notes": self.notes,
        }
