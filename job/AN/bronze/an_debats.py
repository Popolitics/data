# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/bronze/an_debats.ipynb

# %%
import requests
import zipfile
import io
import logging
import sys

# %%
# Configuration des chemins
from popolitics_lib.config import AN_BRONZE

# %%
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début du téléchargement du fichier syseron.xml.zip (Débats)")

url_debat = "https://data.assemblee-nationale.fr/static/openData/repository/17/vp/syceronbrut/syseron.xml.zip"

try:
    response = requests.get(url_debat)
    response.raise_for_status()
    
    # Validation rapide du ZIP
    zip_file = zipfile.ZipFile(io.BytesIO(response.content))
    logging.info(f"Fichier ZIP validé : {len(zip_file.namelist())} fichiers contenus.")
    

except Exception as e:
    logging.exception(f"Échec du téléchargement du ZIP des débats : {e}")
    raise RuntimeError("Échec du traitement bronze débats") from e

# %%
try:
    logging.info("Début de l'enregistrement du ZIP des débats")

    output_file = AN_BRONZE / "syseron.xml.zip"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_bytes(response.content)

    logging.info(f"Fichier enregistré avec succès sous : {output_file}")

except Exception as e:
    logging.exception(f"Échec du stockage du ZIP des débats : {e}")
    raise RuntimeError("Échec du traitement bronze débats") from e

logging.info("Enregistrement du traitement bronze débats terminé avec succès")

