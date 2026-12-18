"""Génération du PDF à partir des résultats réels. Dépendance facultative : reportlab."""
from pathlib import Path
import json, math
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT,TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,
                                Image,PageBreak,KeepTogether)
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon
ROOT=Path(__file__).resolve().parents[1]; R=ROOT/"results"; F=R/"figures"
m=json.loads((R/"metrics.json").read_text()); stream=json.loads((R/"streaming_metrics.json").read_text())
font=Path("/usr/share/fonts/truetype/dejavu")
# Police standard disponible sous Linux ; alternative Windows/macOS à sélectionner si besoin.
if (font/"DejaVuSans.ttf").exists():
    pdfmetrics.registerFont(TTFont("Report",str(font/"DejaVuSans.ttf")));pdfmetrics.registerFont(TTFont("Report-Bold",str(font/"DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily("Report",normal="Report",bold="Report-Bold",italic="Report",boldItalic="Report-Bold")
    normal,bold="Report","Report-Bold"
else: normal,bold="Helvetica","Helvetica-Bold"
NAVY=colors.HexColor("#142c48");TEAL=colors.HexColor("#087f8c");MUTED=colors.HexColor("#567084")
PALE=colors.HexColor("#edf5f6");LIGHT=colors.HexColor("#f2f5f8");LINE=colors.HexColor("#d7e2eb");ORANGE=colors.HexColor("#b45323")
W,H=A4; CW=W-86
styles={
    "title":ParagraphStyle("title",fontName=bold,fontSize=31,leading=37,textColor=NAVY,spaceAfter=16),
    "subtitle":ParagraphStyle("subtitle",fontName=normal,fontSize=15,leading=22,textColor=TEAL,spaceAfter=13),
    "h1":ParagraphStyle("h1",fontName=bold,fontSize=21,leading=26,textColor=NAVY,spaceAfter=12),
    "h2":ParagraphStyle("h2",fontName=bold,fontSize=12.8,leading=17,textColor=TEAL,spaceBefore=12,spaceAfter=6),
    "body":ParagraphStyle("body",fontName=normal,fontSize=10,leading=14.7,textColor=NAVY,spaceAfter=8),
    "small":ParagraphStyle("small",fontName=normal,fontSize=8.4,leading=12,textColor=MUTED,spaceAfter=6),
    "cell":ParagraphStyle("cell",fontName=normal,fontSize=9,leading=12.3,textColor=NAVY),
    "thead":ParagraphStyle("thead",fontName=bold,fontSize=9,leading=12.3,textColor=colors.white),
    "callout":ParagraphStyle("callout",fontName=normal,fontSize=10,leading=14.5,textColor=NAVY),
    "big":ParagraphStyle("big",fontName=bold,fontSize=22,leading=27,textColor=TEAL,alignment=TA_CENTER),
    "label":ParagraphStyle("label",fontName=normal,fontSize=8.5,leading=12,textColor=MUTED,alignment=TA_CENTER),
    "kicker":ParagraphStyle("kicker",fontName=bold,fontSize=10,leading=14,textColor=TEAL,spaceAfter=12),
    "code":ParagraphStyle("code",fontName="Courier",fontSize=8.5,leading=12,textColor=NAVY,spaceAfter=2),
}
story=[]
def P(t,s="body"):return Paragraph(t,styles[s])
def add(t,s="body"):story.append(P(t,s))
def heading(t):add(t,"h1")
def subsection(t):add(t,"h2")
def space(n=8):story.append(Spacer(1,n))
def page():story.append(PageBreak())
def table(rows,widths=None):
    data=[[P(str(x),"thead" if i==0 else "cell") for x in row] for i,row in enumerate(rows)]
    t=Table(data,colWidths=widths or [CW/len(rows[0])]*len(rows[0]),repeatRows=1,hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),NAVY),("VALIGN",(0,0),(-1,-1),"TOP"),
                          ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,LIGHT]),
                          ("LINEBELOW",(0,0),(-1,0),.75,TEAL),("LINEBELOW",(0,-1),(-1,-1),.5,LINE),
                          ("LEFTPADDING",(0,0),(-1,-1),8),("RIGHTPADDING",(0,0),(-1,-1),8),
                          ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story.append(t);space(6)
def callout(text):
    t=Table([[P(text,"callout")]],colWidths=[CW],hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),PALE),("LINEBEFORE",(0,0),(0,0),3,TEAL),
                           ("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10),
                           ("LEFTPADDING",(0,0),(-1,-1),12),("RIGHTPADDING",(0,0),(-1,-1),12)]))
    story.append(t);space(8)
def kpis(items):
    rows=[[P(v,"big") for v,l in items],[P(l,"label") for v,l in items]]
    t=Table(rows,colWidths=[CW/len(items)]*len(items))
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),LIGHT),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                           ("TOPPADDING",(0,0),(-1,0),12),("BOTTOMPADDING",(0,1),(-1,1),12),
                           ("LINEBEFORE",(1,0),(-1,-1),.7,colors.white)]))
    story.append(t);space(10)
def fig(name,caption,max_h=220):
    from PIL import Image as Im
    path=F/name; a,b=Im.open(path).size; w=min(CW,max_h*a/b);h=w*b/a
    story.append(Image(str(path),width=w,height=h,hAlign="CENTER"));add(caption,"small")
def fmt(n,dec=0):return f"{n:,.{dec}f}".replace(","," ").replace(".",",")
def pct(n):return fmt(n*100,2)+" %"
def section(n,title):add(f"PARTIE {n:02}","kicker");heading(title)
def diagram(labels,sub):
    d=Drawing(CW,82);gap=10;bw=(CW-gap*(len(labels)-1))/len(labels)
    for i,(title,desc) in enumerate(zip(labels,sub)):
        x=i*(bw+gap);d.add(Rect(x,11,bw,57,rx=5,ry=5,strokeColor=LINE,fillColor=PALE if i%2==0 else LIGHT))
        d.add(String(x+bw/2,48,title,fontName=bold,fontSize=9,fillColor=NAVY,textAnchor="middle"))
        for j,line in enumerate(desc.split("|")):
            d.add(String(x+bw/2,34-j*11,line,fontName=normal,fontSize=8,fillColor=MUTED,textAnchor="middle"))
        if i<len(labels)-1:
            x2=x+bw;d.add(Line(x2+1,39,x2+gap-2,39,strokeColor=TEAL,strokeWidth=1.5))
            d.add(Polygon([x2+gap-3,42,x2+gap,39,x2+gap-3,36],fillColor=TEAL,strokeColor=TEAL))
    story.append(d)
identification = json.loads((ROOT/"rapport/identification.json").read_text(encoding="utf-8"))
best=m["config"]["selected_model"];test=m["test"][best];base=m["test"]["Reference jour-heure"]
q50=m["config"]["q50"];q85=m["config"]["q85"];cl=m["classification"]
gain=(base["mae"]-test["mae"])/base["mae"]

# 1 - couverture
space(40);add("PROJET ACADÉMIQUE  /  PYSPARK","kicker")
add("Prédiction du trafic urbain<br/>et détection de la congestion","title")
add("Analyse historique, apprentissage automatique et traitement continu","subtitle")
space(12);diagram(["UCI #492","Spark SQL","Spark ML","Streaming"],["CSV historique|48 204 lignes","Audit + EDA|par heure","Régression|+ niveaux","CSV → Parquet|+ alertes"])
space(17)
table([["Identification","Informations"],["Membres du groupe",identification["membres"]],["Module",identification["module"]],["Enseignante",identification["enseignante"]],["Année universitaire",identification["annee"]],["Dataset","Metro Interstate Traffic Volume (UCI, ID 492)"]],[145,CW-145])
space(14)
kpis([("40 575","heures consolidées"),(fmt(test["mae"]),"véhicules/h de MAE test"),(pct(cl["accuracy"]),"accuracy niveaux test")])
add("Rapport de réalisation et d'évaluation · Version du 17 décembre 2026","small")
page()

# 2
section(1,"Introduction et architecture")
subsection("1.1. Contexte et problématique")
add("La circulation urbaine présente des variations liées aux heures de déplacement, aux jours ouvrés, aux jours fériés et aux conditions météorologiques. Anticiper les volumes de circulation aide à identifier les périodes où le réseau risque d'être fortement sollicité. La problématique est donc de prévoir le volume pour une heure cible et de catégoriser le niveau de charge lorsque de nouvelles observations arrivent.")
subsection("1.2. Objectifs et périmètre")
add("Le projet exploite les données historiques du trafic I-94 ouest près de Minneapolis–Saint Paul. Il réalise un audit, une analyse exploratoire, un modèle de régression, une règle de catégorisation et un flux simulé. L'évaluation est réalisée sur une période future par rapport à l'entraînement.")
callout("<b>Important :</b> le dataset mesure le nombre de véhicules par heure, mais pas la vitesse, la capacité ou l'occupation. Le terme « congestion » désigne ici un indicateur de charge relative, et non une mesure vérifiée de bouchons.")
subsection("1.3. Architecture de la solution")
diagram(["Ingestion","Préparation","Modélisation","Évaluation"],["CSV + schéma|historique","1 ligne/heure|Spark SQL","Pipeline ML|LR + RF","Validation/test|MAE + F1"])
diagram(["Producteur","readStream","Inférence","Stockage"],["CSV déposés|atomiquement","Schéma fixe|micro-batch","Modèle ML|alerte","Parquet/jour|checkpoint"])
add("Les deux branches partagent les mêmes fonctions de validation, d'imputation, de génération de variables et de catégorisation. Le modèle est conservé au format Spark PipelineModel ; la configuration contient les médianes et seuils appris. Le flux relit le stockage en batch, conformément au TP « Pipeline analytique ».")
subsection("1.4. Outils")
add("<b>PySpark 4.0.1</b> : DataFrames, Spark SQL, Spark ML, Structured Streaming. <b>Pandas et Matplotlib</b> : uniquement export de tables et visualisation. <b>Parquet</b> : stockage colonnaire compressé et partitionné par jour. Python et Java permettent une exécution locale reproductible.")
page()

# 3
section(2,"Compréhension et qualité des données")
add("Source : John Hogue (2019), UCI Machine Learning Repository [1]. Le fichier contient des observations horaires de la station de comptage ATR 301 sur I-94 ouest, du 2 octobre 2012 au 30 septembre 2018, enregistrées en heure locale.")
table([["Variable","Type et unité","Utilisation"],["date_time","Horodatage local","Clé horaire, calendrier"],["traffic_volume","Entier, véhicules/h","Cible de régression"],["holiday","Catégorie","Indicateur jour férié"],["temp","Réel, kelvins","Conversion en °C"],["rain_1h","Réel, mm/h","Pluie horaire"],["snow_1h","Réel, mm/h","Neige horaire"],["clouds_all","Entier, %","Couverture nuageuse"],["weather_main","Catégorie","Indicateurs météorologiques"],["weather_description","Texte","Audit, non retenue (redondance)"]],[135,135,CW-270])
subsection("2.1. Résultats de l'audit (Spark DataFrames)")
quality=m["quality"]
table([["Contrôle","Résultat","Décision"],["Lignes initiales",fmt(quality["raw_rows"]),"Schéma explicite ; 9 champs"],["Doublons stricts",fmt(quality["exact_duplicates"]),"Suppression exacte"],["Dates distinctes",fmt(quality["distinct_timestamps"]),"Agrégation par heure"],["Heures de volume incohérent",fmt(quality["conflicting_volume_hours"]),"Aucun conflit"],["Températures hors bornes",fmt(quality["invalid_temp"]),"Valeur nulle puis médiane train"],["Pluie hors bornes",fmt(quality["invalid_rain"]),"Valeur nulle puis médiane train"],["Horaires absents",fmt(quality["missing_hours"]),"Aucune cible artificielle"]],[173,74,CW-247])
add("Les sommes de valeurs nulles du CSV sont toutes nulles. La catégorie textuelle « None » désigne l'absence de jour férié ; elle ne doit pas être interprétée comme une valeur manquante. Les heures absentes représentent environ 22,8 % de la grille horaire théorique ; il ne faut donc pas considérer deux lignes successives comme nécessairement espacées d'une heure.","small")
page()

# 4
section(3,"Préparation des données")
subsection("3.1. Nettoyage et consolidation horaire")
add("Le fichier .csv.gz est lu directement par Spark avec un StructType explicite et le mode FAILFAST. Les dates sont converties avec le format yyyy-MM-dd HH:mm:ss, les volumes négatifs ou les champs essentiels invalides sont écartés. Le fuseau UTC de la session est une convention technique pour préserver les heures locales présentes dans la source, sans prétendre convertir le fuseau réel.")
add("Plusieurs lignes décrivent parfois des phénomènes météorologiques simultanés à la même heure. Après avoir contrôlé que les volumes sont identiques pour chaque horodatage, les doublons exacts sont supprimés puis les lignes sont agrégées : maximum du volume (jamais somme), moyenne des températures et nuages, maximum des précipitations, maximum des indicateurs binaires météo et jours fériés.")
table([["Champ","Contrôle de plausibilité","Après agrégation / imputation"],["temp","200 à 330 K","10 valeurs manquantes ; médiane train 8,9 °C"],["rain_1h","0 à 100 mm","1 valeur manquante ; médiane train 0 mm"],["snow_1h","0 à 100 mm","0 manquante ; médiane train 0 mm"],["clouds_all","0 à 100 %","0 manquante ; médiane train 40 %"]],[110,152,CW-262])
add("Les bornes sont des règles de contrôle simples pour ce jeu de données, non des seuils physiques universels. Les médianes sont ajustées sur les observations antérieures à 2017 ; elles sont ensuite figées pour la validation, le test et le flux.")
subsection("3.2. Variables dérivées")
table([["Famille","Variables et justification"],["Calendrier","hour, dow, weekend, is_holiday : comportements horaires et hebdomadaires."],["Cyclicité","Sinus/cosinus de l'heure, jour de semaine et mois : continuité des cycles."],["Météo","temp_c, rain_mm, snow_mm, cloud_pct, rainy, snowy, low_visibility : conditions environnementales."]],[112,CW-112])
add("Les 17 variables numériques sont assemblées dans un vecteur par VectorAssembler. Le volume réel est la cible (labelCol), jamais une variable explicative. Aucune moyenne de volume calculée à partir de la période test n'entre dans la prédiction.")
callout("<b>Sortie préparée :</b> 40 575 observations horaires uniques ; aucun remplissage des heures sans mesure. Le jeu d'apprentissage conserve les heures observées et l'indicateur de congé.")
page()

# 5
section(4,"Analyse exploratoire")
kpis([(fmt(m["summary"]["moyenne"],0),"volume moyen / h"),(fmt(m["summary"]["ecart_type"],0),"écart-type / h"),(fmt(m["summary"]["maximum"]),"maximum / h")])
fig("profil_horaire.png","Figure 1. Volume moyen par heure locale et type de jour (ensemble consolidé). Calcul Spark SQL, représentation Matplotlib.",210)
add("En semaine, les maxima moyens se situent vers 7 h (6 061 véhicules/h) et 16 h (6 241 véhicules/h). La nuit est beaucoup moins chargée : à 2 h, la moyenne en semaine est d'environ 303 véhicules/h. Le week-end suit un profil plus progressif. Ces variations justifient l'utilisation de l'heure et du jour de semaine.")
fig("distribution.png","Figure 2. Distribution du volume horaire ; les seuils affichés sont estimés sur l'entraînement uniquement.",170)
add("La distribution couvre des niveaux très faibles et très élevés (de 0 à 7 280 véhicules/h). Les seuils quantiles permettent de représenter cette hétérogénéité sans inventer une capacité de l'autoroute.")
page()

# 6
section(4,"Tendances temporelles et météorologie (suite)")
fig("profil_mensuel.png","Figure 3. Moyenne des heures disponibles par mois. Les mois absents ne sont pas reliés artificiellement.",210)
add("La série présente des lacunes, notamment au milieu de l'historique : les moyennes mensuelles sont calculées uniquement sur les heures disponibles. Une variation mensuelle peut résulter d'un changement du trafic, mais aussi du nombre et du profil des heures disponibles.")
subsection("4.1. Comparaison selon la pluie")
weather=pd.read_csv(R/"meteo.csv")
table([["Condition","Heures disponibles","Volume moyen (véh./h)"]]+[["Pluie / bruine / orage" if r.rainy else "Autres conditions",fmt(r.observations),fmt(r.volume_moyen,2)] for r in weather.itertuples()],[199,130,CW-329])
add("La moyenne brute avec l'indicateur de pluie est légèrement supérieure à la moyenne hors pluie. Elle ne constitue pas une preuve d'effet causal : les heures, jours et saisons peuvent être distribués différemment entre catégories. Le modèle combine les variables plutôt que de déduire une règle de congestion uniquement de la météo.")
subsection("4.2. Requête Spark SQL illustrative")
for line in ["SELECT hour(to_timestamp(date_time)) AS heure,","       round(avg(traffic_volume),2) AS volume_moyen,","       count(*) AS observations","FROM trafic GROUP BY 1 ORDER BY 1;"]:
    add(line.replace(" ","&nbsp;"),"code")
space(9)
add("Les analyses reposent sur des DataFrames mis en cache pour éviter de recalculer plusieurs fois les mêmes transformations. La vue temporaire facilite les agrégations SQL. Le plan physique est affiché avec explain() ; il permet d'observer notamment les échanges de partitions liés aux agrégations. Le cache est libéré en fin d'étape.")
page()

# 7
section(5,"Prédiction : protocole expérimental")
subsection("5.1. Séparation chronologique")
add("Le découpage aléatoire serait inadapté à une série temporelle : il pourrait placer des exemples très voisins dans l'entraînement et le test. Les frontières calendaires choisies créent trois ensembles disjoints. Tous les calculs d'imputation, de seuils et de référence sont ajustés exclusivement sur le train.")
table([["Ensemble","Période","Heures","Part"]]+[[name, v["debut"][:10]+" au "+v["fin"][:10],fmt(v["n"]),pct(v["n"]/quality["hourly_rows"])] for name,v in zip(["Apprentissage","Validation","Test"],m["splits"].values())],[112,206,85,CW-403])
subsection("5.2. Approches comparées")
table([["Approche","Principe et paramètres"],["Référence jour-heure","Moyenne des volumes train pour chaque couple (jour de semaine, heure). Repli : moyenne train."],["Régression linéaire","Relation linéaire entre variables et volume. regParam=0,1 ; maxIter=50."],["Random Forest P8","40 arbres, profondeur max. 8, maxBins=32, seed=42."],["Random Forest P12","40 arbres, profondeur max. 12, maxBins=32, seed=42."]],[152,CW-152])
add("Les estimateurs sont implémentés avec Spark ML : LinearRegression et RandomForestRegressor au sein d'un Pipeline (VectorAssembler → estimateur). Les prévisions négatives éventuelles sont ramenées à 0. Le moindre MAE en validation désigne le modèle retenu ; le test n'est consulté qu'une fois pour la comparaison finale.")
subsection("5.3. Mesures d'évaluation")
add("<b>MAE</b> = moyenne de |y - ŷ|, erreur absolue en véhicules/h. <b>RMSE</b> = racine de la moyenne de (y - ŷ)², sensible aux erreurs importantes. <b>R²</b> = 1 - somme des erreurs au carré / somme des écarts au carré à la moyenne de y. Une MAE ou RMSE plus faible et un R² plus proche de 1 correspondent à de meilleures prévisions.")
callout("La cible est le volume de l'heure étudiée. Les données météo de cette heure sont observées dans le dataset historique ; une vraie prévision à l'avance nécessite des prévisions météorologiques disponibles au moment de la décision. Ce protocole mesure une prévision conditionnelle, pas une performance opérationnelle à horizon garanti.")
page()

# 8
section(5,"Résultats de la prédiction (suite)")
table([["Modèle (validation 2017)","MAE","RMSE","R²"]]+[[name,fmt(v["mae"],2),fmt(v["rmse"],2),fmt(v["r2"],4)] for name,v in m["validation"].items()],[237,88,88,CW-413])
fig("validation.png","Figure 4. Comparaison de la MAE sur les heures de validation (véhicules/h).",155)
add(f"La forêt de profondeur 12 obtient la MAE minimale ({fmt(m['validation'][best]['mae'],2)}). Elle capte des relations non linéaires, notamment entre l'heure et le type de jour. La régression linéaire présente une erreur nettement supérieure.")
table([["Modèle (test 2018)","MAE","RMSE","R²"]]+[[name,fmt(v["mae"],2),fmt(v["rmse"],2),fmt(v["r2"],4)] for name,v in m["test"].items()],[237,88,88,CW-413])
kpis([(fmt(test["mae"],2),"MAE test (véh./h)"),(fmt(test["r2"],4),"R² test"),(pct(gain),"baisse MAE vs référence")])
add(f"La forêt retenue améliore la référence de {fmt(gain*100,1)} % sur la MAE et d'environ {fmt((base['rmse']-test['rmse'])/base['rmse']*100,1)} % sur la RMSE. La référence jour-heure est déjà performante : les rythmes de mobilité expliquent une grande partie du trafic. L'amélioration reste mesurée, mais réelle sur ce jeu de test.")
page()

# 9
section(5,"Lecture des erreurs et interprétabilité (suite)")
fig("predictions.png","Figure 5. Prévisions et volumes observés sur la première semaine disponible du test (fenêtre fixée à l'avance).",220)
add("Le modèle reproduit les cycles horaires dominants. Les écarts restants résultent notamment de comportements inhabituels, de jours fériés, de conditions locales non observées ou d'une variabilité normale du trafic.")
fig("residus.png","Figure 6. À gauche : observé contre prédit ; diagonale = prédiction parfaite. À droite : histogramme des résidus (observé - prévu).",195)
d=pd.read_csv(R/"predictions_test.csv");res=d.traffic_volume-d.prediction
add(f"Le résidu moyen vaut {fmt(res.mean(),2)} véhicules/h : le modèle sous-estime légèrement le volume en moyenne. Le percentile 90 des erreurs absolues vaut {fmt(abs(res).quantile(.9),2)} véhicules/h : environ 90 % des écarts absolus sont inférieurs ou égaux à cette valeur. La RMSE supérieure à la MAE confirme la présence d'erreurs plus importantes.")
page()

# 10
section(6,"Détection et niveaux de congestion")
add("En l'absence de vitesse et de capacité, on définit trois classes de charge à partir des quantiles du volume sur le train. Les seuils sont identiques pour les observations et les prévisions, et ne sont pas recalculés sur le test.")
table([["Niveau","Règle (volume v, véhicules/h)","Action indicative"],["Faible",f"v &lt; {fmt(q50)}","Surveillance courante"],["Modéré",f"{fmt(q50)} ≤ v &lt; {fmt(q85)}","Vigilance accrue"],["Élevé",f"v ≥ {fmt(q85)}","Alerte de charge prévue"]],[106,210,CW-316])
fig("confusion.png","Figure 7. Matrice de confusion des 6 533 heures test ; lignes observées, colonnes prévues.",205)
table([["Niveau","Précision","Rappel","F1","Support"]]+[[r["niveau"].replace("Modere","Modéré").replace("Eleve","Élevé"),pct(r["precision"]),pct(r["rappel"]),pct(r["f1"]),fmt(r["support"])] for r in cl["classes"]],[CW-4*92,92,92,92,92])
kpis([(pct(cl["accuracy"]),"accuracy"),(pct(cl["macro_f1"]),"F1 macro"),(pct(cl["classes"][2]["rappel"]),"rappel élevé")])
add("Pour la classe élevée, 835 heures sont correctement identifiées sur 970 ; 135 sont manquées et 113 heures sont faussement signalées comme élevées. La précision mesure la fiabilité des alertes ; le rappel mesure la capacité à détecter les heures élevées. Le F1 harmonise les deux. Le F1 macro donne un poids égal aux trois classes.")
page()

# 11
section(7,"Structured Streaming : conception")
add("Cette partie reprend directement la démarche du TP de l'enseignante : fichiers CSV déposés progressivement, schéma explicite, transformations, Parquet partitionné, checkpoint et lecture analytique. Le rejeu accéléré utilise les 96 dernières heures disponibles du test (27 au 30 septembre 2018).")
diagram(["CSV","readStream","Pipeline ML","Parquet"],["4 × 24 lignes|dépôt atomique","1 fichier|par trigger","Prédiction|+ alerte","append|partition jour"])
subsection("7.1. Production et ingestion")
add("Le producteur generate_csv.py écrit d'abord un fichier temporaire situé hors du dossier surveillé, puis le renomme atomiquement. readStream surveille runtime/input_csv avec le schéma HOURLY et maxFilesPerTrigger=1. Un trigger de 3 secondes permet le traitement en micro-batches. Le champ date_time est converti en TimestampType ; le calendrier et les variables météo sont traités comme en batch.")
subsection("7.2. Inférence et alerte")
add("Le PipelineModel et le fichier config.json sauvegardés lors de l'entraînement sont chargés une seule fois au démarrage. Le volume prédit est borné à 0, puis la règle P50/P85 produit niveau_prevu ; alert vaut vrai lorsque le niveau prévu est élevé. Le volume observé du rejeu sert seulement à calculer niveau_observe pour la comparaison.")
subsection("7.3. Stockage et reprise")
add("La requête écrit en mode append au format Parquet et partitionne par jour, afin de faciliter les lectures filtrées. Le checkpoint runtime/chk_parquet contient les informations d'avancement du flux. Lors d'un redémarrage, il doit être conservé avec les fichiers d'entrée et de sortie. Le test automatique redémarre la requête sans nouveau fichier afin de vérifier l'absence de retraitement.")
callout("/runtime/input_csv/ → traitements → /runtime/output_parquet/jour=2018-09-27/ …<br/><b>Checkpoint :</b> /runtime/chk_parquet/")
add("La lecture analytique (lecture_analytique.py) charge les fichiers Parquet et effectue des requêtes Spark SQL : nombre total de lignes, moyennes observées/prévues par niveau, nombre d'alertes par jour et liste des alertes. Un flux en production demanderait une stratégie de déduplication des événements, de gestion des retards et des sources de données fiabilisées.")
page()

# 12
section(7,"Structured Streaming : validation (suite)")
kpis([(fmt(stream["rows_emitted"]),"observations émises"),(fmt(stream["rows_written"]),"observations Parquet"),(fmt(stream["alerts"]),"alertes prévues")])
table([["Micro-batch","Lignes lues","Débit traité (lignes/s)"]]+[[str(x["batchId"]),fmt(x["numInputRows"]),fmt(x["processedRowsPerSecond"],2)] for x in stream["batches"]],[135,155,CW-290])
add("Les quatre micro-batches ont traité 24 lignes chacun. Le débit mesuré dépend de la machine et du démarrage de Spark ; il ne représente pas une garantie de capacité en production. Les 96 horodatages en sortie sont distincts. La reprise depuis le checkpoint a conservé exactement 96 lignes, sans doublon.")
fig("streaming.png","Figure 8. Rejeu des 96 observations historiques ; points orange = alertes de charge élevée prédites.",205)
table([["Niveau prévu","Nombre","Volume prévu moyen"]]+[[r["niveau_prevu"].replace("Eleve","Élevé").replace("Modere","Modéré"),fmt(r["n"]),fmt(r["volume_moyen"],2)] for r in stream["levels"]],[160,110,CW-270])
add(f"Le modèle déclenche {stream['alerts']} alertes prévues sur cette fenêtre de rejeu, tandis que {stream['observed_elevated']} heures sont élevées selon le volume observé. Ces données sont historiques ; le temps réel porte uniquement sur le rythme du traitement.")
page()

# 13
section(8,"Discussion, limites et améliorations")
if (F/"importances.png").exists():
    fig("importances.png","Figure 9. Importance relative des principales variables du modèle Random Forest (importance par impureté).",140)
    add("L'heure et ses encodages cycliques dominent l'importance, ce qui concorde avec l'analyse horaire. L'importance d'une variable n'est pas une preuve causale ; les variables corrélées peuvent se partager cette importance.")
table([["Limite constatée","Perspective d'amélioration"],["Volume ≠ embouteillage","Intégrer vitesse, temps de parcours, occupation, capacité et incidents ; valider avec des labels de congestion."],["Météo observée à l'heure cible","Utiliser la météo prévisionnelle réellement disponible pour un horizon t+1 h, t+24 h ; tester calendrier seul."],["Heures manquantes et historique 2012-2018","Réindexer avec une grille horaire ; utiliser des lags exacts t-1, t-24, t-168 uniquement si disponibles ; recalibrer sur données récentes."],["Un seul axe de circulation","Ajouter plusieurs capteurs, coordonnées et caractéristiques du réseau ; validation géographique."],["Seuils statistiques fixes","Calibrer sur la capacité ou les coûts d'alerte ; suivre dérive et précision-rappel des niveaux."],["Rejeu local de CSV","Source Kafka/capteurs, watermark, déduplication par identifiant, supervision, tests de charge et reprise après panne."]],[181,CW-181])
subsection("Conclusion")
add(f"Le projet répond aux étapes demandées : traitement PySpark, exploration, régression Spark ML, catégorisation des niveaux, évaluation temporelle et flux simulé avec Parquet. Le modèle retenu atteint une MAE de {fmt(test['mae'],2)} véhicules/h et une exactitude de {pct(cl['accuracy'])} sur les niveaux de charge du test. Les résultats sont encourageants pour un indicateur de surveillance, sous réserve des limites explicitées.")
page()

# 14
section(9,"Reproductibilité et références")
subsection("9.1. Lancement")
add("L'archive contient le dataset original, les scripts Python, le notebook Jupyter, les résultats calculés et le présent rapport. Prérequis : Python 3.10 à 3.12, Java 17/21, PySpark 4.0.1. Depuis le dossier projet_trafic :")
for line in ["python -m pip install -r requirements.txt","python run_all.py"]:
    add(line,"code")
space(5)
add("L'exécution globale enchaîne les scripts suivants. On peut aussi exécuter chaque commande séparément ou utiliser le notebook pédagogique. Le script streaming --demo --reset recrée les dossiers du flux pour une démonstration neuve, sans supprimer le modèle batch.")
table([["Étape","Commande / fichier"],["Audit, préparation, entraînement","python src/train.py"],["Démonstration streaming","python src/streaming.py --demo --reset"],["Lecture du Parquet","python src/lecture_analytique.py"],["Production des figures","python src/visualize.py"],["Tests de transformation","python -m unittest discover -s tests -v"]],[190,CW-190])
subsection("9.2. Correspondance avec le sujet")
add("Analyse et préparation : parties 2 à 4. Prédiction et évaluation : partie 5. Détection de congestion : partie 6. Traitement continu : partie 7. Discussion et perspectives : partie 8. Les mesures et graphiques sont exportés dans results/ (metrics.json, predictions_test.csv, streaming_metrics.json, figures/).")
subsection("9.3. Références")
add("[1] Hogue, J. (2019). <b>Metro Interstate Traffic Volume</b> [Dataset]. UCI Machine Learning Repository. DOI : <link href='https://doi.org/10.24432/C5X60B' color='#087f8c'>10.24432/C5X60B</link>. Licence CC BY 4.0. Données de trafic : Minnesota Department of Transportation ; météo : OpenWeatherMap.","small")
add("[2] Sujet fourni : Projet - Prédiction du trafic urbain et détection de la congestion en temps réel (consignes de l'enseignante).","small")
add("[3] Supports fournis : Exercices PySpark (DataFrames, Spark SQL), Lab Structured Streaming FR et notebooks streaming_pipeline / Lecture_analytique, TP Spark monitoring.","small")
add("[4] Apache Spark : API PySpark, documentation Spark ML et Structured Streaming. <link href='https://spark.apache.org/docs/4.0.1/' color='#087f8c'>https://spark.apache.org/docs/4.0.1/</link>.","small")
def decorate(canvas,doc):
    canvas.saveState()
    canvas.setFillColor(TEAL);canvas.rect(0,H-6,W,6,fill=1,stroke=0)
    if doc.page>1:
        canvas.setFont(normal,8);canvas.setFillColor(MUTED)
        canvas.drawString(43,H-31,"PROJET PYSPARK  /  TRAFIC URBAIN")
        canvas.drawRightString(W-43,H-31,"UCI ID 492")
        canvas.setStrokeColor(LINE);canvas.line(43,H-39,W-43,H-39)
    canvas.setStrokeColor(LINE);canvas.line(43,42,W-43,42)
    canvas.setFont(normal,8);canvas.setFillColor(MUTED);canvas.drawString(43,28,"Rapport de projet  •  Décembre 2026")
    canvas.drawRightString(W-43,28,f"{doc.page:02d}")
    canvas.restoreState()
out=ROOT/"rapport"/"Rapport_Projet_Trafic_PySpark.pdf"
doc=SimpleDocTemplate(str(out),pagesize=A4,rightMargin=43,leftMargin=43,topMargin=54,bottomMargin=54,
                      title="Prédiction du trafic urbain et détection de la congestion",author="Groupe projet PySpark")
doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
print(out)
