# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/silver/an_mandats_transform.ipynb

# %%
import pandas as pd
import zipfile
import json
import logging
import sys

# Configuration des chemins
from popolitics_lib.config import AN_BRONZE
from popolitics_lib.config import AN_SILVER

# %%
# Configuration du logger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
def extraire_texte(valeur):
    """Extrait le texte d'un champ chaîne ou dictionnaire."""
    if isinstance(valeur, dict):
        if "#text" in valeur:
            return valeur["#text"]
        elif valeur.get("@xsi:nil") == "true":
            return None
        return None
    return valeur

# %%
# Chemin vers le fichier ZIP dans Bronze
zip_file = AN_BRONZE / "mandats.json.zip"

# Ouvrir le ZIP et récupérer la liste des fichiers
with zipfile.ZipFile(zip_file, "r") as zip_ref:
    print(len(zip_ref.namelist()), "fichiers dans le ZIP")

# %%
zip_ref.namelist()[:5]

# %%
acteurs_propres = []

with zipfile.ZipFile(zip_file, "r") as z:

    json_acteurs_files = [
        f for f in z.namelist()
        if f.startswith("json/acteur/") and f.endswith(".json")
    ]

    print(f"{len(json_acteurs_files)} fichiers d'acteurs identifiés.")

    for idx, file_name in enumerate(json_acteurs_files):

        with z.open(file_name) as f:
            data = json.load(f)
            acteur = data.get("acteur")

            if acteur:
                acteurs_propres.append(acteur)

        if (idx + 1) % 2000 == 0:
            print(f"-> {idx + 1} acteurs lus...")


# 3. Extraction des mandats uniquement
print("Extraction des mandats...")

mandats_list = []

for act in acteurs_propres:

    uid = extraire_texte(act.get("uid"))

    mandats = act.get("mandats", {}).get("mandat", [])

    if isinstance(mandats, dict):
        mandats = [mandats]

    for m in mandats:
        mandats_list.append({
            "acteur_id": uid,
            "mandat_id": extraire_texte(m.get("uid")),
            "type_mandat": extraire_texte(m.get("@xsi:type")),
            "legislature": extraire_texte(m.get("legislature")),
            "type_organe": extraire_texte(m.get("typeOrgane")),
            "date_debut": extraire_texte(m.get("dateDebut")),
            "date_fin": extraire_texte(m.get("dateFin")),
            "organe_ref": extraire_texte(
                m.get("organes", {}).get("organeRef")
            ),
            "cause_fin": extraire_texte(
                m.get("mandature", {}).get("causeFin")
            ),
            "circonscription_num": extraire_texte(
                m.get("election", {}).get("lieu", {}).get("numCirco")
            ),
            "departement_election": extraire_texte(
                m.get("election", {}).get("lieu", {}).get("departement")
            )
        })


# 4. Création du DataFrame
df_acteurs_mandats = pd.DataFrame(mandats_list)

print(
    "DataFrame des mandats créé avec succès.",
    f"Dimensions : {df_acteurs_mandats.shape}"
)

display(df_acteurs_mandats.head())

# %%
# normalisation

logging.info("Normalisation des données des mandats...")

try:

    logging.info("Début de la normalisation des données des mandats...")

    # Création d'une copie du DataFrame pour la normalisation...

    df_mandats_silver = df_acteurs_mandats.copy()

    # Identifiants et libellés : conserver les références comme du texte.
    colonnes_texte = [
        "acteur_id",
        "mandat_id",
        "type_mandat",
        "type_organe",
        "organe_ref",
        "cause_fin",
        "departement_election",
    ]

    for colonne in colonnes_texte:
        df_mandats_silver[colonne] = (
            df_mandats_silver[colonne]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    # Dates ISO YYYY-MM-DD : conserver les valeurs manquantes comme NaT,
    # mais signaler toute valeur non vide qui ne se parse pas.
    for colonne in ["date_debut", "date_fin"]:
        brut = (
            df_mandats_silver[colonne]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )
        dates = pd.to_datetime(brut, format="%Y-%m-%d", errors="coerce")

        invalides = brut.notna() & dates.isna()
        if invalides.any():
            exemples = brut[invalides].head(5).tolist()
            raise ValueError(f"{colonne} contient des dates invalides : {exemples}")

        df_mandats_silver[colonne] = dates

    # Nombres nullable : on préserve les valeurs manquantes.
    for colonne in ["legislature", "circonscription_num"]:
        brut = (
            df_mandats_silver[colonne]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )
        nombres = pd.to_numeric(brut, errors="coerce")

        invalides = brut.notna() & nombres.isna()
        if invalides.any() or (nombres.dropna() % 1 != 0).any():
            raise ValueError(f"{colonne} contient des valeurs non entières.")

        df_mandats_silver[colonne] = nombres.astype("Int64")

    # Contrôles de cohérence avant sauvegarde.
    if df_mandats_silver[["acteur_id", "mandat_id"]].isna().any().any():
        raise ValueError("Des acteur_id ou mandat_id sont manquants.")

    if df_mandats_silver["date_debut"].isna().any():
        raise ValueError("Des dates_debut sont manquantes.")

    """
    dates_incoherentes = (
        df_mandats_silver["date_fin"].notna()
        & (df_mandats_silver["date_fin"] < df_mandats_silver["date_debut"])
    )
    if dates_incoherentes.any():
        raise ValueError("Des dates_fin sont antérieures aux dates_debut.")

    """

    if df_mandats_silver.duplicated(["acteur_id", "mandat_id"]).any():
        raise ValueError("Des couples acteur_id/mandat_id sont dupliqués.")

    df_mandats_silver = df_mandats_silver.sort_values(
        ["acteur_id", "date_debut", "mandat_id"]
    ).reset_index(drop=True)

    logging.info(
        "Normalisation des données des mandats terminée avec succès. "
        f"Nombre de lignes : {len(df_mandats_silver)}"
    )

except Exception as e: 
    logging.error(f"Erreur lors de la normalisation des données des mandats : {e}")
    raise RuntimeError("La normalisation des données des mandats a échoué.") from e

# %%
"""
colonnes_diag = [
    "acteur_id", "mandat_id", "type_mandat", "type_organe",
    "legislature", "date_debut", "date_fin", "organe_ref",
]

lignes_incoherentes = df_mandats_silver.loc[
    dates_incoherentes, colonnes_diag
]

print(f"{len(lignes_incoherentes)} mandats avec une date_fin antérieure")
display(lignes_incoherentes.head(30))

display(
    lignes_incoherentes
    .groupby(["type_organe", "type_mandat"], dropna=False)
    .size()
    .sort_values(ascending=False)
)
"""

# %%
logging.info(f"Enregistrement du DataFrame des mandats dans des fichiers Parquet")

try:
    logging.info(f"Début de l'enregistrement du DataFrame des mandats dans des fichiers Parquet")

    output_file_scrutins = AN_SILVER / "mandats.parquet"
    output_file_scrutins.parent.mkdir(parents=True, exist_ok=True)

    df_mandats_silver.to_parquet(output_file_scrutins, index=False)

    print(f"Fichier enregistré : {output_file_scrutins}")

except Exception as e:
    logging.exception(
        f"ÉCHEC DE L'ENREGISTREMENT DES DATAFRAMES : impossible d'enregistrer le Dataframe mandats dans des fichiers Parquet. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec de l'enregistrement du DataFrame") from e   

