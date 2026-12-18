# Prédiction du trafic urbain et détection de la congestion
Projet PySpark · Metro Interstate Traffic Volume (UCI #492)

## Démarrage rapide

**Prérequis :** Python 3.10 à 3.12, Java 17 ou 21 (JAVA_HOME si nécessaire), 4 Go de RAM disponibles au minimum ; 8 Go conseillés. PySpark 4.0.1 est utilisé. Le fonctionnement local utilise 2 cœurs et 8 partitions de shuffle.

Décompresser toute l'archive, ouvrir un terminal dans le dossier `projet_trafic`.

```bash
python -m venv .venv
# Windows PowerShell : .venv\Scripts\Activate.ps1
# Linux/macOS : source .venv/bin/activate
python -m pip install -r requirements.txt
python run_all.py
```

Le jeu de données original est inclus dans `data/` ; aucune API ni clé ne sont nécessaires. L'installation des bibliothèques nécessite Internet. Le script entraîne les modèles, rejoue 96 heures historiques dans 4 fichiers, vérifie le checkpoint, lit le Parquet, produit les figures et lance les tests. Prévoir plusieurs minutes selon le PC.

## Exécution par étape

```bash
python src/train.py
python src/streaming.py --demo --reset
python src/lecture_analytique.py
python src/visualize.py
python -m unittest discover -s tests -v
```

`--reset` efface uniquement les répertoires du flux (`runtime/input_csv`, `output_parquet`, `chk_parquet`) pour reproduire la démonstration. Les modèles et résultats batch sont conservés. Pour un redémarrage réel, ne pas utiliser --reset.

## Démonstration interactive (comme le TP)

Dans le terminal 1 :
```bash
python src/streaming.py --reset
```

Attendre la ligne « Flux actif ». Dans le terminal 2, en restant dans le même dossier :
```bash
python src/generate_csv.py --interval 5 --batch-size 24
```

Dans le premier terminal, vérifier les statuts et les micro-batches. Après la fin du producteur, attendre le traitement, puis Ctrl+C. Lire ensuite :
```bash
python src/lecture_analytique.py
```
Les CSV contiennent des mesures historiques consolidées et horodatées ; on **simule** leur arrivée, aucun trafic réel en direct n'est récupéré. Chaque fichier est déposé atomiquement. Les mesures sont écrites en Parquet append, partitionnées par date, avec checkpoint. Les alertes sont prédites, et le niveau observé permet une comparaison. Le processus interactif ne recalcule pas le rapport de la démonstration automatique.

Surveiller les stages, les plans et les micro-batches via Spark UI (adresse affichée au lancement, typiquement http://localhost:4040). Les agrégations exploratoires utilisent Spark SQL ; le plan physique est affiché avec `explain()`.

## Organisation
- `src/common.py` : schémas, préparation horaire, variables, règle de congestion.
- `src/train.py` : audit, EDA SQL, séparation temporelle, modèles Spark ML et évaluation.
- `src/streaming.py` : inférence et alertes en Structured Streaming.
- `src/generate_csv.py` : producteur de flux.
- `src/lecture_analytique.py` : requêtes analytiques sur Parquet.
- `src/visualize.py` : graphiques à partir des résultats.
- `tests/test_pipeline.py` : tests unitaires d'intégration Spark.
- `notebooks/` : parcours pédagogique Jupyter.
- `results/` : résultats réellement calculés, prédictions, graphiques et mesures de flux.
- `runtime/` : modèle et configuration déjà entraînés inclus ; les dossiers du flux et du checkpoint sont créés pendant l'exécution.
- `rapport/` : rapport détaillé.

## Notebook
Optionnel : `python -m pip install jupyterlab`, puis `jupyter lab` et ouvrir le notebook. Exécuter dans l'ordre. Le notebook appelle les scripts complets, puis visualise les résultats. Les scripts restent la référence reproductible.

## Protocole et limites

La cible est le volume de l'heure étudiée. La prévision exploite le calendrier et les variables météorologiques de cette heure (en production, une prévision météo devrait être disponible avant la période). Pas de décalage arbitraire entre heures manquantes, ni de volume réel dans les variables d'apprentissage. Les seuils P50/P85 et l'imputation sont calculés uniquement sur le jeu d'entraînement. Les modèles sont sélectionnés sur la validation, puis évalués sur le test de 2018. Les niveaux de congestion sont des **indicateurs de charge relative**, pas des mesures physiques d'embouteillage (absence de vitesse, capacité, taux d'occupation). Conditions et limites détaillées dans le rapport.

## Référence
John Hogue (2019), Metro Interstate Traffic Volume, UCI Machine Learning Repository, https://doi.org/10.24432/C5X60B, CC BY 4.0. Voir `data/SOURCE.md`.

## Personnaliser la couverture du rapport
Ouvrir `rapport/identification.json` et saisir les membres du groupe, le nom du module et de l’enseignante, puis exécuter :
```bash
python -m pip install reportlab
python rapport/generer_rapport.py
```
Le PDF est régénéré à partir des résultats livrés. Les figures et mesures n'ont pas besoin d'être recalculées.
Le dossier `results/parquet_exemple/` contient également une copie du Parquet réellement produit. Le modèle déjà entraîné dans `runtime/model/` permet de lancer directement la démonstration du streaming sans réentraîner (toujours avec la version de PySpark indiquée).
