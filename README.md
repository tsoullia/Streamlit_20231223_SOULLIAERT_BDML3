# Radars fixes en France : où regarder en priorité ?

ADDA71-2627PSA01 - Data Visualization and Business Intelligence (INGE-2-APP-BDML)

Projet BDML3

**SOULLIAERT Thomas** (n° 20231223)

**Résumé de mon application** 
Un tableau de bord d’aide à la décision réalisé avec Streamlit, s’appuyant sur le jeu de données ouvert officiel *Liste des radars fixes en France* (ministère de l’Intérieur, décembre 2025, 3 309 radars de contrôle de vitesse et de franchissement de feu rouge). Chaque radar est géolocalisé dans son département et associé aux données démographiques de l’INSEE afin de calculer les densités, l’âge du parc, le rythme de déploiement et un tableau de bord de priorités pondéré par les analystes. L’utilisateur cible est un responsable de la sécurité routière (préfecture, conseil départemental, délégation nationale de la sécurité routière).

Déroulement : > Problématique → Données → Indicateurs clés de performance (KPI) → Analyse → Conclusions → Implications → Recommandations.


## 1. Problème et décideur ciblé

**Problème.** La France exploite 3 309 radars automatiques fixes. Le parc grandit, change de technologie (tourelles) et vieillit. La vraie question n'est plus « combien y a-t-il de radars ? » mais « où sont-ils déployés, de quand datent-t-ils,
et où faut-il les regarder en priorité ».

**Décideur.** Le/la responsable sécurité routière d'une préfecture, d'un conseil départemental ou de la Délégation à la sécurité routière.

**Décisions que le tableau de bord éclaire**

1. Prioriser un **audit de renouvellement** (quels départements et types concentrent les radars les plus anciens ?).
2. Cibler les **analyses de couverture** (quels territoires s'écartent fortement de la moyenne nationale ?).
3. Suivre le **rythme de déploiement** (le renouvellement suit-il le vieillissement du parc ?).

**Questions analytiques (BI)**
Q1. Quels départements sont le mieux / le moins équipés, et lesquels s'écartent de ce que leur population laisse prévoir ? 
=> Executive Overview, Analyse « Où ? », Comparaison C-D

Q2. Comment le déploiement a-t-il évolué dans le temps, et le rythme actuel ralentit-il ?
=> Executive Overview, Analyse « Quand ? », Comparaison B

Q3. Quels types et quels territoires ont le parc le plus ancien, donc à auditer en priorité ? 
=> Analyse « De quoi est-il fait ? », Scorecard 

Voici une version plus courte et plus naturelle, avec les mêmes informations.


## 2. Les données

Pour ce projet, j'ai utilisé la liste des radars fixes en France, datée de décembre 2025. Elle vient du ministère de l'Intérieur, elle est sous Licence Ouverte 2.0 et on la trouve sur data.gouv.fr (https://www.data.gouv.fr/datasets/liste-des-radars-fixes-en-france/). Chaque ligne représente un radar : il y en a 3 309, décrits par 6 colonnes. Le fichier brut est fourni tel quel dans data/dataset.csv.

Le problème, c'est que ce fichier ne dit ni dans quel département se trouve chaque radar, ni combien d'habitants y vivent. Sans cela, impossible de comparer les territoires. J'ai donc placé chaque radar dans son département grâce à ses coordonnées, avec les contours du projet france-geojson (issus de l'IGN). J'y ai ajouté la population légale de l'INSEE, additionnée département par département grâce au paquet @etalab/decoupage-administratif.

Ce que j'ai vérifié et nettoyé (src/prepare_data.py)

J'ai d'abord remis le fichier en ordre : bon codage des caractères et suppression des espaces parasites dans les noms de colonnes.

Je n'ai trouvé aucun doublon. Seuls deux couples de coordonnées sont partagés par deux radars voisins, et je les ai gardés.

Les 3 309 dates sont valides, du 31 octobre 2003 au 30 décembre 2025, et aucune n'est dans le futur. Je ne garde que le jour, car l'heure est presque toujours 00:00.

La vitesse maximale autorisée manque pour 678 radars, soit 20 %. C'est normal pour la plupart : les feux rouges (496) et les passages à niveau (69) n'ont pas de limite de vitesse. Pour les 113 autres (101 tourelles et 12 radars urbains), je laisse la case vide et je les classe dans « Non applicable ou non renseignée ».

Toutes les coordonnées sont bien situées en France, métropole et outre-mer. Dans 3 307 cas, le radar tombe pile dans un département. Les 2 derniers sont rattachés au département le plus proche, à moins de 0,01 km. Au final, seul Mayotte n'a aucun radar.

J'ai aussi ajouté quelques informations utiles : l'âge de chaque radar, sa tranche d'âge, s'il a 10 ans ou plus, sa classe de vitesse, s'il est de nouvelle génération (tourelles et radars urbains), sa région et sa zone. Le rapport complet est dans data/data_quality_report.json et sur la page « Données et qualité » de l'application.


## 3. Les indicateurs (KPIs)

Chaque indicateur répond à une vraie question, pas juste à une colonne du fichier.

Le nombre de radars en service donne la taille du parc.

Le nombre de radars pour 100 000 habitants dit si un territoire est plus ou moins équipé que la moyenne.

Les mises en service de l'année par rapport à l'année précédente montrent si le déploiement ralentit : 102 en 2025 contre 202 en 2024, soit 50 % de moins.

L'âge moyen du parc dit si les radars vieillissent.

La part des radars de 10 ans et plus montre ce qu'il faudrait contrôler en priorité.

Le meilleur département, le moins bon et la moyenne permettent de repérer les extrêmes.

La part de radars de nouvelle génération indique où en est le changement de technologie.


## 4. Comment l'application est organisée

L'application a sept pages.

La page Executive Overview donne l'essentiel d'un coup d'œil : les indicateurs, le meilleur et le moins bon territoire, l'évolution dans le temps et la carte. La page Données et qualité explique d'où viennent les données et comment je les ai nettoyées. La page Analyse répond aux questions « où, quand, quoi » avec des cartes et des courbes. La page Comparaison met chaque territoire face à une référence, avec l'écart et le pourcentage de variation. La page Drill-down permet de descendre du pays jusqu'au radar, avec un tableau interactif et des exports CSV. La page Scorecard calcule un score de priorité dont on peut changer les poids, et propose une simulation de renouvellement. Enfin, la page Decision Support rassemble les enseignements, les recommandations et la limite principale, en séparant bien les faits des hypothèses.

Six filtres dans la barre latérale s'appliquent à toutes les pages : la période, le type de radar, la classe de vitesse, la zone, la région et le département. Un bouton permet de tout remettre à zéro.

Les exigences du sujet sont toutes respectées : 9 indicateurs, plus de 25 graphiques interactifs, 6 filtres, un tableau interactif, une carte et une courbe dans le temps, une comparaison avec une référence, un classement, des exports CSV, le cache de Streamlit et un fichier requirements.txt aux versions fixées.


## 5. Ce qu'il faut retenir

D'abord, la couverture varie énormément d'un département à l'autre. On passe de 1,7 radar pour 100 000 habitants à Paris à 17,2 en Haute-Marne, pour une moyenne de 4,8. L'Oise se démarque : elle a 128 radars, alors que sa population en laisserait prévoir environ 36.

Ensuite, le parc vieillit. 42 % des radars ont 10 ans ou plus, dont 99 % des radars fixes classiques et tous les radars de feux rouges. L'Île-de-France a le parc le plus ancien, avec 11,6 ans en moyenne. À Paris, 94 % des radars sont anciens. Aucune tourelle n'a encore atteint 10 ans.

Enfin, le rythme des installations s'est effondré. Il a culminé en 2020 avec 508 radars, puis il est tombé à 102 en 2025. Or 999 radars installés entre 2019 et 2021 auront 10 ans entre 2029 et 2031.

Ce que je recommande : d'abord, préparer un plan de renouvellement étalé dans le temps, en commençant par les radars fixes classiques et les feux rouges de plus de 10 ans. Ensuite, avant d'ajouter ou de déplacer un radar, regarder les accidents, le trafic et la longueur des routes.


## 6. Les limites à garder en tête

Ce fichier est une photo prise à un moment précis. Il ne montre que les radars actuellement en place, pas ceux qui ont été retirés ou détruits. La courbe des installations ne raconte donc pas toute l'histoire du parc.

Il ne contient ni accidents, ni vitesses relevées, ni trafic, ni infractions, ni longueur de route. On ne peut donc pas dire si un radar est efficace, ni conclure qu'une forte densité veut dire trop de contrôles : la population n'est pas le trafic.

Certains choix sont les miens et ne sont pas des vérités : le seuil de 10 ans pour parler d'un radar ancien, les poids du score (40, 30 et 30 par défaut, que l'on peut modifier) et les réglages de la simulation. J'ai testé le score avec trois séries de poids, et la simulation est présentée comme telle. Enfin, le nombre de radars « attendu » vient d'un calcul statistique : c'est un repère, pas une règle. Les radars mobiles, embarqués et de chantier ne sont pas comptés.


## 7. Installation et lancement

Python ≥ 3.11 (testé avec 3.14).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

L'application s'ouvre sur <http://localhost:8501>. 
Tous les fichiers nécessaires sont fournis : aucune connexion Internet n'est requise pour lancer l'application.

### Reconstruire les données et lancer les tests (optionnel)

```bash
pip install -r requirements-dev.txt
python -m src.prepare_data          # régénère data/radars_clean.csv, departements_ref.csv, departements.geojson, rapport qualité
pytest -q                           # 12 tests (cohérence des données, KPIs, benchmark, scorecard, simulation)
```

`prepare_data` télécharge au besoin les sources de référence dans `data/_cache/` (contours, communes) : une connexion Internet est alors nécessaire.

### Déploiement (optionnel)
Streamlit Community Cloud : dépôt GitHub contenant ce dossier, fichier principal `app.py`.


## 8. Arborescence

```
├── app.py                        # navigation + filtres globaux
├── requirements.txt              # dépendances d'exécution (versions épinglées)
├── requirements-dev.txt          # + pipeline de données et tests
├── README.md
├── Videofile.mp4                 # démonstration de 4 minutes
├── data/
│   ├── dataset.csv               # fichier brut data.gouv.fr 
│   ├── radars_clean.csv          # radars nettoyés + enrichis (département, âge, VMA...)
│   ├── departements_ref.csv      # population, surface, région par département
│   ├── departements.geojson      # contours simplifiés
│   └── data_quality_report.json
├── pages/                        # 7 pages de l'application
├── src/                          # prepare_data (ETL), kpis, charts, ui, data (cache), config, fmt
└── tests/
```
