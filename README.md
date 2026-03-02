# FluoroML <img width="1800" height="1100" alt="figure_viscosite_interaction_6rpm" src="https://github.com/user-attachments/assets/7e2b65af-6f78-410e-a7f7-751311305923" />

## Application d'entraînement de modèles ML par fluorométrie

FluoroML permet d'entraîner des modèles de machine learning à partir de données de **fluorométrie à matrice d'excitation-émission (EEM)** pour remplacer les analyses microbiologiques usuelles de laboratoire.

### Fonctionnalités

- **Configuration extensible** : souches microbiennes, analyses labo, bioproduits
- **Import de données** : CSV / Excel (spectres fluorométriques + valeurs labo)
- **7 algorithmes ML** : Random Forest, Gradient Boosting, Régression Linéaire, Ridge, Lasso, SVR, Réseau de neurones
- **Évaluation des modèles** : R², RMSE, MAE, validation croisée, graphe prédictions vs réel
- **Prédiction** : saisie manuelle ou lot (fichier CSV/Excel)
- **Interface moderne** : blanc/bleu, police Inter, design responsive

### Installation

```bash
pip install -r requirements.txt
python app.py
```

Ouvrir `http://localhost:5000` dans le navigateur.

### Format des données

| Colonne fluorométrie (ex370em450) | Colonne fluorométrie (ex280em340) | … | Valeur labo (biomasse g/L) |
|---|---|---|---|
| 125.4 | 89.2 | … | 3.45 |
| 201.7 | 145.6 | … | 5.12 |

### Flux de travail

1. **Configurer** les souches, analyses et bioproduits dans l'onglet Configuration
2. **Importer** un fichier CSV/Excel avec les données fluorométriques et les valeurs labo
3. **Entraîner** un modèle en choisissant l'algorithme
4. **Prédire** de nouvelles valeurs à partir de données fluorométriques seules
