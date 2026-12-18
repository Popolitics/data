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
    df_mandats = pd.read_parquet(AN_SILVER / "mandats.parquet")
    df_interventions = pd.read_parquet(AN_SILVER / "interventions.parquet")

    logging.info("Chargement des tables Silver terminée avec succès !")

except Exception as e:
    logging.exception(f"Échec du chargement des tables Silver : {e}")
    raise RuntimeError("Échec du traitement KPI Députés et Groupes") from e

# %%
logging.info("Calcul des KPI Députés et Groupes")

try:
    logging.info("Début du calcul des KPIs de la couche Gold")

    # Chargement des tables Silver
    df_dep = pd.read_parquet(AN_SILVER / "an_liste_deputes.parquet")
    df_scrutins = pd.read_parquet(AN_SILVER / "scrutins.parquet")
    df_votes = pd.read_parquet(AN_SILVER / "votes_individuels.parquet")
    df_mandats = pd.read_parquet(AN_SILVER / "mandats.parquet")
    df_interventions = pd.read_parquet(AN_SILVER / "interventions.parquet")

    # 1. KPI VOTES & FIDÉLITÉ
    if df_scrutins["uid"].duplicated().any():
        raise ValueError("Des UID de scrutins sont dupliqués.")
    df_scrutins["date_scrutin"] = pd.to_datetime(
        df_scrutins["date_scrutin"],
        format="%Y-%m-%d",
        errors="raise"
    )
    if df_scrutins.empty:
        raise ValueError("Aucun scrutin n'est disponible pour calculer les KPI.")

    nombre_total_scrutins = df_scrutins["uid"].nunique()
    dates_scrutins = np.sort(
        df_scrutins["date_scrutin"].to_numpy(dtype="datetime64[ns]")
    )

    # Alignement du format des IDs de votes
    df_votes["depute_id_clean"] = df_votes["acteur_ref"].astype("string").str.strip()
    df_votes["mandat_ref_clean"] = df_votes["mandat_ref"].astype("string").str.strip()
    df_votes["position"] = df_votes["position"].astype("string").str.strip().str.lower()
    df_votes["organe_groupe"] = df_votes["organe_groupe"].astype("string").str.strip()

    mandats_assemblee = df_mandats.loc[
        df_mandats["type_organe"].astype("string").str.strip().eq("ASSEMBLEE"),
        ["acteur_id", "mandat_id", "date_debut", "date_fin"]
    ].copy()
    for column in ["acteur_id", "mandat_id"]:
        mandats_assemblee[column] = mandats_assemblee[column].astype("string").str.strip()
    for column in ["date_debut", "date_fin"]:
        mandats_assemblee[column] = pd.to_datetime(mandats_assemblee[column], errors="raise")

    if mandats_assemblee[["acteur_id", "mandat_id", "date_debut"]].isna().any().any():
        raise ValueError("Un mandat de l'Assemblée a une référence ou une date de début manquante.")
    dates_mandats_incoherentes = (
        mandats_assemblee["date_fin"].notna()
        & (mandats_assemblee["date_fin"] < mandats_assemblee["date_debut"])
    )
    if dates_mandats_incoherentes.any():
        raise ValueError("Un mandat de l'Assemblée se termine avant sa date de début.")

    mandats_votes = df_votes[["depute_id_clean", "mandat_ref_clean"]].drop_duplicates()
    mandats_votes_verifies = mandats_votes.merge(
        mandats_assemblee[["acteur_id", "mandat_id"]],
        left_on=["depute_id_clean", "mandat_ref_clean"],
        right_on=["acteur_id", "mandat_id"],
        how="left",
        validate="many_to_one",
        indicator=True
    )
    if mandats_votes_verifies["_merge"].ne("both").any():
        raise ValueError("Des votes ne correspondent pas à un mandat de l'Assemblée.")

    date_max_scrutin = dates_scrutins[-1]
    date_min_scrutin = dates_scrutins[0]
    mandats_assemblee["date_fin_effective"] = mandats_assemblee["date_fin"].fillna(
        pd.Timestamp(date_max_scrutin)
    )
    mandats_assemblee = mandats_assemblee.loc[
        (mandats_assemblee["date_debut"] <= date_max_scrutin)
        & (mandats_assemblee["date_fin_effective"] >= date_min_scrutin)
    ]

    eligibilite_deputes = []
    for acteur_id, mandats_acteur in mandats_assemblee.groupby("acteur_id", sort=False):
        total_scrutins_eligibles = 0
        debut_periode = None
        fin_periode = None
        periodes = mandats_acteur.sort_values(
            ["date_debut", "date_fin_effective"]
        )[["date_debut", "date_fin_effective"]]

        for debut, fin in periodes.itertuples(index=False, name=None):
            if debut_periode is None:
                debut_periode, fin_periode = debut, fin
            elif debut <= fin_periode:
                fin_periode = max(fin_periode, fin)
            else:
                debut_index = np.searchsorted(
                    dates_scrutins, np.datetime64(debut_periode), side="left"
                )
                fin_index = np.searchsorted(
                    dates_scrutins, np.datetime64(fin_periode), side="right"
                )
                total_scrutins_eligibles += fin_index - debut_index
                debut_periode, fin_periode = debut, fin

        if debut_periode is not None:
            debut_index = np.searchsorted(
                dates_scrutins, np.datetime64(debut_periode), side="left"
            )
            fin_index = np.searchsorted(
                dates_scrutins, np.datetime64(fin_periode), side="right"
            )
            total_scrutins_eligibles += fin_index - debut_index

        eligibilite_deputes.append({
            "identifiant": acteur_id,
            "scrutins_eligibles": total_scrutins_eligibles
        })

    eligibilite_deputes = pd.DataFrame(eligibilite_deputes)

    # Détermination de la position majoritaire au sein du groupe indiqué pour le vote
    group_majority = (
        df_votes[
            df_votes["position"].isin(["pour", "contre", "abstention"])
            & df_votes["organe_groupe"].notna()
        ]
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
        total_votes_possible=("uid_scrutin", "nunique"),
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

    # 2. KPI INTERVENTIONS
    def formater_id_orateur(val):
        val_str = str(val).strip()
        if val_str in ["", "None", "nan"]:
            return ""
        return val_str if val_str.startswith("PA") else f"PA{val_str}"

    # Les champs multi-orateurs sont séparés avant l'agrégation.
    df_interventions["id_orateur_clean"] = df_interventions["id_orateur"].astype("string").str.split(";")
    df_interventions = df_interventions.explode("id_orateur_clean")
    df_interventions["id_orateur_clean"] = df_interventions["id_orateur_clean"].apply(formater_id_orateur).astype("string")
    df_interventions = df_interventions[df_interventions["id_orateur_clean"] != ""]
    deputy_interventions_kpi = df_interventions.groupby("id_orateur_clean").agg(
        interventions_count=("texte", "count"),
        seances_interventions=("date_seance", "nunique")
    ).reset_index().rename(columns={"id_orateur_clean": "depute_id"})

    # 3. FUSION GOLD DEPUTY
    df_deputy_kpis = df_dep.merge(deputy_votes_kpi, left_on="identifiant", right_on="depute_id", how="left", validate="one_to_one")
    df_deputy_kpis = df_deputy_kpis.merge(
        eligibilite_deputes,
        on="identifiant",
        how="left",
        validate="one_to_one",
        suffixes=("", "_mandat")
    )
    if df_deputy_kpis["scrutins_eligibles"].isna().any() or df_deputy_kpis["scrutins_eligibles"].eq(0).any():
        raise ValueError("Un député courant n'a aucun scrutin éligible sur la période chargée.")
    
    # Jointure des interventions
    df_deputy_kpis = df_deputy_kpis.merge(deputy_interventions_kpi, left_on="identifiant", right_on="depute_id", how="left", suffixes=("", "_interv"))

    # Nettoyage des IDs redondants
    if "depute_id_interv" in df_deputy_kpis.columns:
        df_deputy_kpis = df_deputy_kpis.drop(columns=["depute_id_interv"])
    if "depute_id" in df_deputy_kpis.columns:
        df_deputy_kpis["depute_id"] = df_deputy_kpis["depute_id"].fillna(df_deputy_kpis["identifiant"])

    for col in ["total_votes_possible", "scrutins_eligibles", "votes_pour", "votes_contre", "abstentions", "votes_exprimes", "votes_loyaux", "votes_divergents", "interventions_count", "seances_interventions"]:
        df_deputy_kpis[col] = df_deputy_kpis[col].fillna(0).astype(int)

    df_deputy_kpis["taux_participation"] = df_deputy_kpis["taux_participation"].fillna(0.0)
    df_deputy_kpis["taux_participation_eligible"] = (df_deputy_kpis["votes_exprimes"] / df_deputy_kpis["scrutins_eligibles"]) * 100.0
    df_deputy_kpis["taux_fidelite"] = df_deputy_kpis["taux_fidelite"].fillna(0.0)

    # 4. KPI GROUPES ACTUELS ET KPI DE VOTE PAR RÉFÉRENCE SOURCE
    total_seats = len(df_dep)
    group_size = df_dep.groupby("groupe_code").size().reset_index(name="nb_deputes")
    group_size["part_sieges"] = group_size["nb_deputes"] / total_seats
    df_group_current_kpis = group_size

    mandats_groupes = df_mandats.loc[
        df_mandats["type_organe"].astype("string").str.strip().eq("GP"),
        ["acteur_id", "organe_ref", "date_debut", "date_fin"]
    ].copy()
    for column in ["acteur_id", "organe_ref"]:
        mandats_groupes[column] = mandats_groupes[column].astype("string").str.strip()
    for column in ["date_debut", "date_fin"]:
        mandats_groupes[column] = pd.to_datetime(mandats_groupes[column], errors="raise")

    if mandats_groupes[["acteur_id", "organe_ref", "date_debut"]].isna().any().any():
        raise ValueError("Un mandat de groupe a une référence ou une date de début manquante.")
    dates_groupes_incoherentes = (
        mandats_groupes["date_fin"].notna()
        & (mandats_groupes["date_fin"] < mandats_groupes["date_debut"])
    )
    if dates_groupes_incoherentes.any():
        raise ValueError("Un mandat de groupe se termine avant sa date de début.")

    mandats_groupes["date_fin_effective"] = mandats_groupes["date_fin"].fillna(
        pd.Timestamp(date_max_scrutin)
    )
    mandats_groupes = mandats_groupes.loc[
        (mandats_groupes["date_debut"] <= date_max_scrutin)
        & (mandats_groupes["date_fin_effective"] >= date_min_scrutin)
    ]

    periodes_groupe_eligibles = mandats_assemblee[
        ["acteur_id", "date_debut", "date_fin_effective"]
    ].merge(
        mandats_groupes[
            ["acteur_id", "organe_ref", "date_debut", "date_fin_effective"]
        ],
        on="acteur_id",
        suffixes=("_assemblee", "_groupe")
    )
    periodes_groupe_eligibles["date_debut_eligible"] = periodes_groupe_eligibles[
        ["date_debut_assemblee", "date_debut_groupe"]
    ].max(axis=1)
    periodes_groupe_eligibles["date_fin_eligible"] = periodes_groupe_eligibles[
        ["date_fin_effective_assemblee", "date_fin_effective_groupe"]
    ].min(axis=1)
    periodes_groupe_eligibles = periodes_groupe_eligibles.loc[
        periodes_groupe_eligibles["date_debut_eligible"]
        <= periodes_groupe_eligibles["date_fin_eligible"],
        ["acteur_id", "organe_ref", "date_debut_eligible", "date_fin_eligible"]
    ].sort_values(["acteur_id", "organe_ref", "date_debut_eligible", "date_fin_eligible"])

    periodes_groupe_fusionnees = []
    for (acteur_id, organe_ref), periodes in periodes_groupe_eligibles.groupby(
        ["acteur_id", "organe_ref"], sort=False
    ):
        debut_periode = None
        fin_periode = None
        for debut, fin in periodes[
            ["date_debut_eligible", "date_fin_eligible"]
        ].itertuples(index=False, name=None):
            if debut_periode is None:
                debut_periode, fin_periode = debut, fin
            elif debut <= fin_periode:
                fin_periode = max(fin_periode, fin)
            else:
                periodes_groupe_fusionnees.append(
                    (acteur_id, organe_ref, debut_periode, fin_periode)
                )
                debut_periode, fin_periode = debut, fin
        if debut_periode is not None:
            periodes_groupe_fusionnees.append(
                (acteur_id, organe_ref, debut_periode, fin_periode)
            )

    periodes_groupe_eligibles = pd.DataFrame(
        periodes_groupe_fusionnees,
        columns=[
            "acteur_id",
            "organe_ref",
            "date_debut_eligible",
            "date_fin_eligible"
        ]
    )
    if periodes_groupe_eligibles.empty:
        raise ValueError("Aucun mandat de groupe ne recouvre les scrutins chargés.")

    dates_scrutins_array = dates_scrutins
    periodes_groupe_eligibles["scrutins_eligibles"] = [
        int(
            np.searchsorted(dates_scrutins_array, np.datetime64(fin), side="right")
            - np.searchsorted(dates_scrutins_array, np.datetime64(debut), side="left")
        )
        for debut, fin in periodes_groupe_eligibles[
            ["date_debut_eligible", "date_fin_eligible"]
        ].itertuples(index=False, name=None)
    ]
    periodes_groupe_eligibles = periodes_groupe_eligibles.loc[
        periodes_groupe_eligibles["scrutins_eligibles"] > 0
    ]

    group_eligible_kpi = (
        periodes_groupe_eligibles.groupby("organe_ref", as_index=False)
        ["scrutins_eligibles"].sum()
    )

    votes_groupe_participation = df_votes[
        ["depute_id_clean", "uid_scrutin", "position", "organe_groupe"]
    ].copy()
    votes_groupe_participation["vote_row_id"] = np.arange(len(votes_groupe_participation))
    votes_groupe_participation = votes_groupe_participation.merge(
        df_scrutins[["uid", "date_scrutin"]],
        left_on="uid_scrutin",
        right_on="uid",
        how="left",
        validate="many_to_one"
    ).merge(
        periodes_groupe_eligibles[
            ["acteur_id", "organe_ref", "date_debut_eligible", "date_fin_eligible"]
        ],
        left_on="depute_id_clean",
        right_on="acteur_id",
        how="left"
    )
    votes_groupe_participation = votes_groupe_participation.loc[
        votes_groupe_participation["date_scrutin"].ge(
            votes_groupe_participation["date_debut_eligible"]
        )
        & votes_groupe_participation["date_scrutin"].le(
            votes_groupe_participation["date_fin_eligible"]
        )
    ]
    if votes_groupe_participation["vote_row_id"].duplicated().any():
        raise ValueError("Un vote est rattaché à plusieurs groupes pendant le même scrutin.")
    if len(votes_groupe_participation) != len(df_votes):
        raise ValueError("Des votes ne correspondent pas à un mandat de groupe valide.")
    votes_groupe_participation["organe_groupe_participation"] = (
        votes_groupe_participation["organe_groupe"].where(
            votes_groupe_participation["organe_groupe"].ne("PO0"),
            votes_groupe_participation["organe_ref"]
        )
    )
    group_participation_kpi = (
        votes_groupe_participation.loc[
            votes_groupe_participation["position"].isin(["pour", "contre", "abstention"])
        ]
        .groupby("organe_groupe_participation")
        .size()
        .rename("scrutins_participes")
        .reset_index()
        .rename(columns={"organe_groupe_participation": "organe_ref"})
        .merge(group_eligible_kpi, on="organe_ref", how="outer", validate="one_to_one")
    )
    group_participation_kpi["scrutins_participes"] = (
        group_participation_kpi["scrutins_participes"].fillna(0).astype(int)
    )
    if (
        group_participation_kpi["scrutins_participes"]
        > group_participation_kpi["scrutins_eligibles"]
    ).any():
        raise ValueError("Les scrutins participés dépassent les scrutins éligibles d'un groupe.")
    group_participation_kpi["taux_participation_eligible"] = (
        group_participation_kpi["scrutins_participes"]
        / group_participation_kpi["scrutins_eligibles"]
        * 100.0
    )

    group_votes_kpi = df_votes_with_majority.groupby("organe_groupe").agg(
        total_votes_cast=("position", lambda x: x.isin(["pour", "contre", "abstention", "non_votant"]).sum()),
        votes_pour=("position", lambda x: (x == "pour").sum()),
        votes_contre=("position", lambda x: (x == "contre").sum()),
        abstentions=("position", lambda x: (x == "abstention").sum()),
        votes_loyaux=("is_loyal", "sum"),
        votes_exprimes=("position", lambda x: x.isin(["pour", "contre", "abstention"]).sum())
    ).reset_index()
    group_votes_kpi["cohesion_score"] = (group_votes_kpi["votes_loyaux"] / group_votes_kpi["votes_exprimes"]).fillna(0.0)
    group_votes_kpi = group_votes_kpi.loc[group_votes_kpi["organe_groupe"].ne("PO0")]

    df_group_vote_kpis = group_participation_kpi.merge(
        group_votes_kpi,
        left_on="organe_ref",
        right_on="organe_groupe",
        how="outer",
        validate="one_to_one"
    )
    df_group_vote_kpis["organe_groupe"] = df_group_vote_kpis["organe_groupe"].fillna(
        df_group_vote_kpis["organe_ref"]
    )
    df_group_vote_kpis = df_group_vote_kpis.drop(columns=["organe_ref"])
    df_group_vote_kpis["scrutins_eligibles"] = df_group_vote_kpis[
        "scrutins_eligibles"
    ].astype("Int64")
    df_group_vote_kpis["scrutins_participes"] = df_group_vote_kpis[
        "scrutins_participes"
    ].astype("Int64")
    if (
        df_group_vote_kpis["scrutins_eligibles"].notna()
        & (
            df_group_vote_kpis["scrutins_participes"]
            > df_group_vote_kpis["scrutins_eligibles"]
        )
    ).any():
        raise ValueError("Les scrutins participés dépassent les scrutins éligibles d'un groupe.")
    df_group_vote_kpis["taux_participation_eligible"] = (
        df_group_vote_kpis["scrutins_participes"]
        / df_group_vote_kpis["scrutins_eligibles"]
        * 100.0
    )

    # Exports finaux
    AN_GOLD.mkdir(parents=True, exist_ok=True)
    df_deputy_kpis.to_parquet(AN_GOLD / "df_deputy_kpis.parquet", index=False)
    df_group_current_kpis.to_parquet(AN_GOLD / "df_group_current_kpis.parquet", index=False)
    df_group_vote_kpis.to_parquet(AN_GOLD / "df_group_vote_kpis.parquet", index=False)

    logging.info("Génération des KPI Gold Députés et Groupes terminée avec succès !")

except Exception as e:
    logging.exception(f"Échec de la génération de la couche Gold : {e}")
    raise RuntimeError("Échec du traitement Gold") from e

# %%
logging.info("Enregistrement des fichiers Gold Députés et Groupes")
try:
    logging.info("Enregistrement du fichier Gold Députés")

    AN_GOLD.mkdir(parents=True, exist_ok=True)
    df_deputy_kpis.to_parquet(AN_GOLD / "df_deputy_kpis.parquet", index=False)
    df_group_current_kpis.to_parquet(AN_GOLD / "df_group_current_kpis.parquet", index=False)
    df_group_vote_kpis.to_parquet(AN_GOLD / "df_group_vote_kpis.parquet", index=False)

    logging.info("Enregistrement des fichiers Gold Députés et Groupes terminé avec succès !")

except Exception as e:
    logging.exception(f"Échec de l'enregistrement des fichiers Gold Députés et Groupes : {e}")
    raise RuntimeError("Échec de l'enregistrement des fichiers Gold Députés et Groupes") from e

