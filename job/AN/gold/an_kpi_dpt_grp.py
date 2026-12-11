# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/gold/an_kpi_dpt_grp.ipynb

# %%
import pandas as pd
import numpy as np
import logging
import sys

# %%
from popolitics_lib.config import AN_SILVER, AN_GOLD

# %%
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début du calcul des KPI Députés et Groupes")

try:
    logging.info("Chargement des tables Silver")
    
    # Chargement des tables Silver
    df_dep = pd.read_parquet(AN_SILVER / "an_liste_deputes.parquet")
    df_scrutins = pd.read_parquet(AN_SILVER / "scrutins.parquet")
    df_votes = pd.read_parquet(AN_SILVER / "votes_individuels.parquet")
    df_interventions = pd.read_parquet(AN_SILVER / "interventions.parquet")

    logging.info("Chargement des tables Silver terminée avec succès !")

except Exception as e:
    logging.exception(f"Échec du chargement des tables Silver : {e}")
    raise RuntimeError("Échec du traitement KPI Députés et Groupes") from e

# %%
logging.info("Calcul des KPI Députés et Groupes")

try:
    logging.info("Début du calcul des KPIs de la couche Gold")
    
    # 1. KPI VOTES & FIDÉLITÉ
    nombre_total_scrutins = df_scrutins["uid"].nunique()
    
    # Alignement du format des IDs de votes
    df_votes["depute_id_clean"] = df_votes["acteur_ref"].astype("string").str.strip()
    df_votes["position"] = df_votes["position"].astype("string").str.strip().str.lower()
    
    # Détermination de la position majoritaire du groupe
    group_majority = (
        df_votes[df_votes["position"].isin(["pour", "contre", "abstention"])]
        .groupby(["uid_scrutin", "organe_groupe", "position"])
        .size()
        .reset_index(name="count")
        .sort_values(["uid_scrutin", "organe_groupe", "count"], ascending=[True, True, False])
        .drop_duplicates(subset=["uid_scrutin", "organe_groupe"])
        .rename(columns={"position": "group_majority_position"})
    )
    
    df_votes_with_majority = df_votes.merge(
        group_majority[["uid_scrutin", "organe_groupe", "group_majority_position"]],
        on=["uid_scrutin", "organe_groupe"],
        how="left",
        validate="many_to_one"
    )
    
    df_votes_with_majority["is_loyal"] = df_votes_with_majority["position"] == df_votes_with_majority["group_majority_position"]
    df_votes_with_majority["is_divergent"] = (df_votes_with_majority["position"] != df_votes_with_majority["group_majority_position"]) & df_votes_with_majority["position"].isin(["pour", "contre", "abstention"])
    
    deputy_votes_kpi = df_votes_with_majority.groupby("depute_id_clean").agg(
        total_votes_possible=("uid_scrutin", "count"),
        votes_pour=("position", lambda x: (x == "pour").sum()),
        votes_contre=("position", lambda x: (x == "contre").sum()),
        abstentions=("position", lambda x: (x == "abstention").sum()),
        votes_exprimes=("position", lambda x: x.isin(["pour", "contre", "abstention"]).sum()),
        votes_loyaux=("is_loyal", "sum"),
        votes_divergents=("is_divergent", "sum")
    ).reset_index().rename(columns={"depute_id_clean": "depute_id"})
    
    # Calcul des taux
    deputy_votes_kpi["taux_participation"] = (deputy_votes_kpi["votes_exprimes"] / nombre_total_scrutins) * 100.0
    deputy_votes_kpi["taux_fidelite"] = (deputy_votes_kpi["votes_loyaux"] / deputy_votes_kpi["votes_exprimes"]).fillna(0.0)
    
    # 2. KPI INTERVENTIONS (on garde pour verifier que le traitement PA s'est bien passé en silver au cas ou)
    def formater_id_orateur(val):
        val_str = str(val).strip()
        if val_str in ["", "None", "nan"]:
            return ""
        if ";" in val_str:
            parts = [p.strip() for p in val_str.split(";")]
            return "; ".join([f"PA{p}" if not p.startswith("PA") else p for p in parts])
        return f"PA{val_str}" if not val_str.startswith("PA") else val_str

    df_interventions["id_orateur_clean"] = df_interventions["id_orateur"].apply(formater_id_orateur).astype("string")
    deputy_interventions_kpi = df_interventions.groupby("id_orateur_clean").agg(
        interventions_count=("texte", "count"),
        seances_interventions=("date_seance", "nunique")
    ).reset_index().rename(columns={"id_orateur_clean": "depute_id"})
    
    # 3. FUSION GOLD DEPUTY pour obtenir les KPIs finaux sous forme d'une table unique
    df_deputy_kpis = df_dep.merge(deputy_votes_kpi, left_on="identifiant", right_on="depute_id", how="left", validate="one_to_one")
    df_deputy_kpis = df_deputy_kpis.merge(deputy_interventions_kpi, on="depute_id", how="left", validate="one_to_one")
    
    for col in ["total_votes_possible", "votes_pour", "votes_contre", "abstentions", "votes_exprimes", "votes_loyaux", "votes_divergents", "interventions_count", "seances_interventions"]:
        df_deputy_kpis[col] = df_deputy_kpis[col].fillna(0).astype(int)
    
    df_deputy_kpis["taux_participation"] = df_deputy_kpis["taux_participation"].fillna(0.0)
    df_deputy_kpis["taux_fidelite"] = df_deputy_kpis["taux_fidelite"].fillna(0.0)
    
    # 4. KPI GROUPES (GOLD)
    total_seats = len(df_dep)
    group_size = df_dep.groupby("groupe_code").size().reset_index(name="nb_deputes")
    group_size["part_sieges"] = group_size["nb_deputes"] / total_seats
    
    group_votes_kpi = df_votes_with_majority.groupby("organe_groupe").agg(
        total_votes_cast=("position", lambda x: x.isin(["pour", "contre", "abstention", "non_votant"]).sum()),
        votes_pour=("position", lambda x: (x == "pour").sum()),
        votes_contre=("position", lambda x: (x == "contre").sum()),
        abstentions=("position", lambda x: (x == "abstention").sum()),
        votes_loyaux=("is_loyal", "sum"),
        votes_exprimes=("position", lambda x: x.isin(["pour", "contre", "abstention"]).sum())
    ).reset_index()
    group_votes_kpi["cohesion_score"] = (group_votes_kpi["votes_loyaux"] / group_votes_kpi["votes_exprimes"]).fillna(0.0)
    
    df_group_kpis = group_size.merge(group_votes_kpi, left_on="groupe_code", right_on="organe_groupe", how="left", validate="one_to_one")

    logging.info(f"Calcul des KPI Députés ({len(df_deputy_kpis)}) et Groupes ({len(df_group_kpis)}) terminé avec succès !")

except Exception as e:
    logging.exception(f"Échec du calcul des KPI Députés et Groupes : {e}")
    raise RuntimeError("Échec du traitement KPI Députés et Groupes") from e

# %%
logging.info("Enregistrement des fichiers Gold Députés et Groupes")
try:
    logging.info("Enregistrement du fichier Gold Députés")

    AN_GOLD.mkdir(parents=True, exist_ok=True)
    df_deputy_kpis.to_parquet(AN_GOLD / "df_deputy_kpis.parquet", index=False)
    df_group_kpis.to_parquet(AN_GOLD / "df_group_kpis.parquet", index=False)

    logging.info("Enregistrement des fichiers Gold Députés et Groupes terminé avec succès !")

except Exception as e:
    logging.exception(f"Échec de l'enregistrement des fichiers Gold Députés et Groupes : {e}")
    raise RuntimeError("Échec de l'enregistrement des fichiers Gold Députés et Groupes") from e

# %%

