# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/silver/an_liste_deputes_transform.ipynb

# %%
import pandas as pd
import logging
import sys

# %%
# Configuration des chemins
from popolitics_lib.config import AN_BRONZE, AN_SILVER

# %%
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début de la transformation Silver : Normalisation des députés")

# %%
logging.info("Chargement du fichier des députés")

try:
    # Lecture du fichier brut depuis la couche Bronze
    input_csv = AN_BRONZE / "an_liste_deputes.csv"
    df_dep = pd.read_csv(input_csv)

    logging.info(f"Fichier des députés chargé avec succès ({len(df_dep)} lignes).")

except Exception as e:
    logging.exception(f"Échec du chargement du fichier des députés : {e}")
    raise RuntimeError("Échec du chargement du fichier des députés") from e

# %%
logging.info("Début du traitement : Normalisation des députés")

try:
    logging.info("Normalisation des colonnes et nettoyage des données")

    # Harmonisation des noms de colonnes
    df_dep_silver = df_dep.rename(columns={
        "Prénom": "prenom",
        "Nom": "nom",
        "Région": "region",
        "Département": "departement",
        "Numéro de circonscription": "circonscription",
        "Profession": "profession",
        "Groupe politique (complet)": "groupe_nom",
        "Groupe politique (abrégé)": "groupe_code"
    })

    # Normalisation de l'identifiant avec ajout du préfixe 'PA'
    def ajouter_prefixe_pa(val):
        val_str = str(val).strip()
        if not val_str.startswith("PA"):
            return f"PA{val_str}"
        return val_str

    df_dep_silver["identifiant"] = df_dep_silver["identifiant"].apply(ajouter_prefixe_pa).astype("string")

    # Traitement des colonnes textuelles
    colonnes_texte = ["prenom", "nom", "region", "departement", "profession", "groupe_nom", "groupe_code"]
    for col in colonnes_texte:
        df_dep_silver[col] = df_dep_silver[col].astype("string").str.strip()

    # Conversion de la circonscription en entier numérique
    df_dep_silver["circonscription"] = pd.to_numeric(
        df_dep_silver["circonscription"],
        errors="coerce"
    ).astype("Int64")

    # Contrôles Qualité
    presence_n = df_dep_silver.astype(str).apply(lambda col: col.str.contains("\n")).any().any()
    presence_r = df_dep_silver.astype(str).apply(lambda col: col.str.contains("\r")).any().any()
    
    if presence_n or presence_r:
        raise ValueError("Caractères de retour à la ligne indésirables détectés.")
    if df_dep_silver["identifiant"].isna().any():
        raise ValueError("Des identifiants de députés sont manquants.")
    if df_dep_silver["identifiant"].duplicated().any():
        raise ValueError("Des doublons d'identifiants de députés ont été détectés.")

    logging.info("Normalisation des députés terminée avec succès.")

    
except Exception as e:
    logging.exception(f"Échec de la normalisation des députés : {e}")
    raise RuntimeError("Échec de la normalisation des députés") from e
    

# %%
logging.info("Début de la sauvegarde de la table Silver des députés")

try:
    logging.info("Sauvegarde de la table Silver des députés")

    # Sauvegarde Parquet dans la couche Silver
    output_file = AN_SILVER / "an_liste_deputes.parquet"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    df_dep_silver.to_parquet(output_file, index=False)

    logging.info(f"Table Silver des députés sauvegardée avec succès ({len(df_dep_silver)} lignes) dans {output_file}.")

except Exception as e:
    logging.exception(f"Échec de la sauvegarde de la table Silver des députés : {e}")
    raise RuntimeError("Échec de la sauvegarde de la table Silver des députés") from e

