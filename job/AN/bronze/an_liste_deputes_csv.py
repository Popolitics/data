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
try:
    logging.info("Début de l'enregistrement du fichier des députés au format d'origine csv")

    output_file = AN_BRONZE / "an_liste_deputes.csv"

    output_file.parent.mkdir(parents=True, exist_ok=True)

    df_dep.to_csv(output_file, index=False)

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible d'enregistrer le fichier des députés au format csv. "
        f"Erreur : {e}"
    )
    raise RuntimeError("ÉCHEC DU TRAITEMENT") from e

logging.info("Enregistrement du fichier des députés au format csv terminé avec succès")

# %%

