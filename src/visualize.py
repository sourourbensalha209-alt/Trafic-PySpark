"""Figures reproductibles à partir des résultats calculés par Spark."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"results"; FIG=R/"figures"; FIG.mkdir(exist_ok=True)
NAVY="#142c48"; TEAL="#087f8c"; ORANGE="#d97736"; GRAY="#66788a"
plt.rcParams.update({"figure.dpi":145,"font.family":"DejaVu Sans","font.size":10,
    "axes.spines.top":False,"axes.spines.right":False,"axes.labelcolor":NAVY,
    "axes.titlecolor":NAVY,"xtick.color":GRAY,"ytick.color":GRAY,
    "axes.edgecolor":"#d3dce5","grid.color":"#dce4ec","grid.alpha":0.7,
    "figure.facecolor":"white"})
def save(fig,name):
    fig.tight_layout();fig.savefig(FIG/name,bbox_inches="tight",facecolor="white");plt.close(fig)
def main():
    m=json.loads((R/"metrics.json").read_text())
    d=pd.read_csv(R/"profil_horaire.csv")
    fig,ax=plt.subplots(figsize=(8,3.5))
    for lab,color in [("Semaine",TEAL),("Week-end",ORANGE)]:
        x=d[d.type_jour==lab]
        ax.plot(x.heure,x.volume_moyen,marker="o",ms=3,lw=2,label=lab,color=color)
    ax.set(xlabel="Heure locale",ylabel="Véhicules / heure",xticks=range(0,24,2));ax.set_ylim(bottom=0)
    ax.grid(axis="y");ax.legend(frameon=False,ncol=2);save(fig,"profil_horaire.png")
    d=pd.read_csv(R/"distribution.csv")
    fig,ax=plt.subplots(figsize=(8,3.2))
    ax.hist(d.traffic_volume,bins=32,color=TEAL,edgecolor="white",linewidth=.5)
    for q,color,l in [(m["config"]["q50"],NAVY,"P50 train"),(m["config"]["q85"],ORANGE,"P85 train")]:
        ax.axvline(q,color=color,ls="--",lw=2,label=f"{l} = {q:,.0f}".replace(","," "))
    ax.set(xlabel="Volume horaire (véhicules)",ylabel="Nombre d'heures");ax.legend(frameon=False);ax.grid(axis="y");save(fig,"distribution.png")
    d=pd.read_csv(R/"profil_mensuel.csv");d.mois=pd.to_datetime(d.mois)
    fig,ax=plt.subplots(figsize=(8,3.0))
    # Les mois absents sont affichés comme des lacunes, pas reliés graphiquement.
    d=d.set_index("mois").reindex(pd.date_range(d.mois.min(),d.mois.max(),freq="MS"))
    ax.plot(d.index,d.volume_moyen,color=TEAL,marker=".",lw=1.8)
    ax.set(ylabel="Véhicules / heure",xlabel="Mois");ax.set_ylim(bottom=0);ax.grid(axis="y");save(fig,"profil_mensuel.png")
    val=m["validation"]; names=["Référence","Régression linéaire","RF profondeur 8","RF profondeur 12"]
    fig,ax=plt.subplots(figsize=(7.7,3.0)); y=np.arange(len(val))
    vals=[v["mae"] for v in val.values()]
    ax.barh(y,vals,color=[GRAY,GRAY,TEAL,TEAL],height=.6)
    ax.set(yticks=y,yticklabels=names,xlabel="MAE (véhicules / heure)");ax.invert_yaxis();ax.set_xlim(0,max(vals)*1.20)
    for i,v in enumerate(vals):ax.text(v+max(vals)*.02,i,f"{v:.0f}",va="center",color=NAVY)
    ax.grid(axis="x");ax.set_axisbelow(True);save(fig,"validation.png")
    d=pd.read_csv(R/"predictions_test.csv");d.date_time=pd.to_datetime(d.date_time)
    # Fenêtre fixe de la première semaine observée en 2018 (et non choisie selon le score).
    start=d.date_time.min();d=d[d.date_time<start+pd.Timedelta(days=7)].set_index("date_time")
    d=d.reindex(pd.date_range(d.index.min(),d.index.max(),freq="h"))
    fig,ax=plt.subplots(figsize=(8,3.5))
    ax.plot(d.index,d.traffic_volume,color=NAVY,lw=1.5,label="Observé")
    ax.plot(d.index,d.prediction,color=ORANGE,lw=1.5,label="Prévu")
    ax.set(xlabel="Première semaine du test",ylabel="Véhicules / heure");ax.legend(frameon=False,ncol=2);ax.grid(axis="y");fig.autofmt_xdate();save(fig,"predictions.png")
    d=pd.read_csv(R/"predictions_test.csv")
    fig,axs=plt.subplots(1,2,figsize=(8,3.6))
    axs[0].scatter(d.traffic_volume,d.prediction,s=5,alpha=.18,color=TEAL)
    lim=max(d.traffic_volume.max(),d.prediction.max());axs[0].plot([0,lim],[0,lim],"--",color=ORANGE)
    axs[0].set(xlabel="Observé",ylabel="Prévu",xlim=(0,lim),ylim=(0,lim))
    axs[1].hist(d.traffic_volume-d.prediction,bins=35,color=TEAL,edgecolor="white");axs[1].axvline(0,color=ORANGE,ls="--")
    axs[1].set(xlabel="Résidu : observé - prévu",ylabel="Heures")
    save(fig,"residus.png")
    matrix=np.array(m["classification"]["matrix"]);fig,ax=plt.subplots(figsize=(5.8,4.1))
    im=ax.imshow(matrix,cmap="Blues")
    labels=["Faible","Modéré","Élevé"];ax.set(xticks=range(3),yticks=range(3),xticklabels=labels,yticklabels=labels,xlabel="Niveau prévu",ylabel="Niveau observé")
    for i in range(3):
        for j in range(3):ax.text(j,i,f"{matrix[i,j]:,}".replace(","," "),ha="center",va="center",color="white" if matrix[i,j]>matrix.max()*.55 else NAVY,fontweight="bold")
    fig.colorbar(im,ax=ax,shrink=.8,label="Heures");save(fig,"confusion.png")
    if (R/"importances.csv").exists():
        d=pd.read_csv(R/"importances.csv").head(9).iloc[::-1]
        fig,ax=plt.subplots(figsize=(7.7,3.0));ax.barh(d.variable,d.importance,color=TEAL);ax.set(xlabel="Importance relative (Random Forest)");ax.grid(axis="x");save(fig,"importances.png")
    if (R/"streaming_predictions.csv").exists():
        d=pd.read_csv(R/"streaming_predictions.csv");d.timestamp=pd.to_datetime(d.timestamp)
        d=d.set_index("timestamp").reindex(pd.date_range(d.timestamp.min(),d.timestamp.max(),freq="h"))
        fig,ax=plt.subplots(figsize=(8,3.1))
        ax.plot(d.index,d.traffic_volume,color=NAVY,label="Observé",lw=1.4);ax.plot(d.index,d.prediction,color=TEAL,label="Prévu",lw=1.8)
        a=d[d.alert==True];ax.scatter(a.index,a.prediction,color=ORANGE,s=24,label="Alerte niveau élevé",zorder=5)
        ax.axhline(m["config"]["q85"],ls="--",color=GRAY,label="Seuil P85")
        ax.set(ylabel="Véhicules / heure",xlabel="Horodatage historique rejoué");ax.legend(frameon=False,ncol=2,fontsize=8);ax.grid(axis="y");fig.autofmt_xdate();save(fig,"streaming.png")
if __name__=="__main__":main()
