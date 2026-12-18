# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/bronze/an_mandats_json_zip.ipynb

# %%
import requests
import zipfile
import io
import logging
import sys

# Configuration des chemins
from popolitics_lib.config import AN_BRONZE

# %%
# Configuration du logger

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début du téléchargements du fichier AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip depuis l'Assemblée Nationale")

url = "http://data.assemblee-nationale.fr/static/openData/repository/17/amo/tous_acteurs_mandats_organes_xi_legislature/AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip"

try:
    logging.info("Téléchargement du fichier AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip depuis l'Assemblée Nationale")

    response = requests.get(url)
    response.raise_for_status()

    zip_file = zipfile.ZipFile(io.BytesIO(response.content))

    print(len(zip_file.namelist()), "fichiers dans le ZIP")

    logging.info(f"Fichier chargé avec succès : {len(zip_file.namelist())} fichiers dans le ZIP")

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible de récupérer le fichier AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip. "
        f"Erreur : {e}"
    )
    raise RuntimeError("Échec du chargement du fichier AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip") from e

logging.info("Traitement du fichier AMO30_tous_acteurs_tous_mandats_tous_organes_historique.json.zip terminé avec succès")

# %%
try:
    logging.info("Début de l'enregistrement du fichier mandats.json.zip dans le répertoire bronze")

    output_file = AN_BRONZE / "mandats.json.zip"
    output_file.parent.mkdir(parents=True, exist_ok=True)

    output_file.write_bytes(response.content)

    print(f"Fichier enregistré : {output_file}")

    logging.info(f"Fichier enregistré avec succès : {output_file}")

except Exception as e:
    logging.exception(
        f"ÉCHEC DU TRAITEMENT : impossible d'enregistrer le fichier mandats.json.zip. "
        f"Erreur : {e}"
    )
    raise RuntimeError("ÉCHEC DU TRAITEMENT") from e

logging.info("Enregistrement du fichier mandats.json.zip terminé avec succès")

