# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/bronze/an_liste_deputes_csv.ipynb

# %%
import pandas as pd
import logging
import sys

# Configuration des chemins
from popolitics_lib.config import AN_BRONZE, AN_SILVER

print(AN_BRONZE)
print(AN_SILVER)

# %%
# Configuration du logger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début du téléchargements du fichier députés")

url_dep = "https://data.assemblee-nationale.fr/static/openData/repository/17/amo/deputes_actifs_csv_opendata/liste_deputes_excel.csv"

try:
    logging.info("Téléchargement du fichier des députés")

    df_dep = pd.read_csv(
        url_dep,
        sep=";",
        encoding="cp1252"
    )

    logging.info(f"Fichier chargé avec succès : {len(df_dep)} lignes")

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible de récupérer le fichier des députés. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec du chargement du fichier des députés") from e

logging.info("Traitement du fichier des députés terminé avec succès")

# %%
logging.info("Normalisation du fichier députés")

# normalisation typages

try:

  logging.info("Normalisation du fichier des députés")

  # Récupérer les colonnes de type object
  colonnes_object = df_dep.select_dtypes(include=["object", "str"]).columns

  # Convertir ces colonnes en string
  df_dep[colonnes_object] = df_dep[colonnes_object].astype("string")

  # Vire les espaces
  for colonne in colonnes_object:
      df_dep[colonne] = df_dep[colonne].str.strip()
  
  # normalisation des identifiants avec PA pour jointure autres df
  df_dep["identifiant"] = df_dep["identifiant"].astype("string")
  df_dep["identifiant"] = "PA" + df_dep["identifiant"]

  logging.info(f"Normalisation effectuée avec succès : {len(df_dep)} lignes")

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible traiter le fichier des députés. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec du traitement du fichier des députés") from e

logging.info("Traitement du fichier des députés terminé avec succès")

# %%
try:
    logging.info("Début des contrôles qualité")

    # Vérifier la présence de \n et \r
    presence_n = df_dep.astype(str).apply(lambda col: col.str.contains("\n")).any().any()
    presence_r = df_dep.astype(str).apply(lambda col: col.str.contains("\r")).any().any()

    logging.info(f"Présence de \\n : {presence_n}")
    logging.info(f"Présence de \\r : {presence_r}")

    if presence_n or presence_r:
        raise ValueError("Caractères de retour à la ligne détectés")

    # Vérifier les identifiants manquants
    if df_dep["identifiant"].isna().any():
        raise ValueError("Identifiants manquants détectés")

    # Vérifier les identifiants dupliqués
    if df_dep["identifiant"].duplicated().any():
        raise ValueError("Identifiants dupliqués détectés")

    logging.info("Contrôle des identifiants : OK")

    logging.info(f"Contrôles qualité terminés : {len(df_dep)} lignes")

except Exception as e:
    logging.exception("ÉCHEC DES CONTRÔLES QUALITÉ")
    raise RuntimeError("Échec de la validation du DataFrame") from e

logging.info("Tous les contrôles qualité sont terminés avec succès")

# %%
try:
    logging.info("Début de l'enregistrement du fichier des députés au format Parquet")

    output_file = AN_BRONZE / "an_liste_deputes.parquet"

    output_file.parent.mkdir(parents=True, exist_ok=True)

    df_dep.to_parquet(output_file, index=False)

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible d'enregistrer le fichier des députés au format Parquet. "
        f"Erreur : {e}"
    )
    raise RuntimeError("ÉCHEC DU TRAITEMENT") from e

logging.info("Enregistrement du fichier des députés au format Parquet terminé avec succès")

# %%

