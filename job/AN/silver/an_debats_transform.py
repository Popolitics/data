# Generated from the matching src notebook by job_deploy.sh.
# Edit the notebook in src, then regenerate this production script.
# Source: src/AN/silver/an_debats_transform.ipynb

# %%
import os
import zipfile
import xml.etree.ElementTree as ET
import pandas as pd
import logging
import sys

# %%
from popolitics_lib.config import AN_BRONZE, AN_SILVER

# %%
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True
)

# %%
logging.info("Début de la transformation Silver : Extraction des interventions")

zip_path = AN_BRONZE / "syseron.xml.zip"
ns = {"an": "http://schemas.assemblee-nationale.fr/referentiel"}
lignes = []

def texte_complet(element):
    if element is None:
        return None
    texte = " ".join("".join(element.itertext()).split())
    return texte or None

# %%
logging.info("Début de la transformation Silver : Extraction des interventions")

try:
    with zipfile.ZipFile(zip_path, "r") as z:
        xml_files = [f for f in z.namelist() if f.endswith(".xml")]
        logging.info(f"Nombre de fichiers XML à parser : {len(xml_files)}")
        
        for file_name in xml_files:
            with z.open(file_name) as f:
                tree = ET.parse(f)
                racine = tree.getroot()
                
                meta = racine.find("an:metadonnees", ns)
                contenu = racine.find("an:contenu", ns)
                
                if meta is None or contenu is None:
                    continue
                
                date_seance = texte_complet(meta.find("an:dateSeance", ns))
                date_jour = texte_complet(meta.find("an:dateSeanceJour", ns))
                numero_seance = texte_complet(meta.find("an:numSeance", ns))
                
                for point in contenu.findall("an:point", ns):
                    titre_point = texte_complet(point.find("an:texte", ns))
                    
                    for paragraphe in point.findall("an:paragraphe", ns):
                        orateurs = paragraphe.find("an:orateurs", ns)
                        noms, ids = [], []
                        
                        if orateurs is not None:
                            for orateur in orateurs.findall("an:orateur", ns):
                                nom = texte_complet(orateur.find("an:nom", ns))
                                identifiant = texte_complet(orateur.find("an:id", ns))
                                if nom: noms.append(nom)
                                if identifiant: ids.append(identifiant)
                        
                        textes = []
                        for element in paragraphe.iter():
                            if element.tag == "{http://schemas.assemblee-nationale.fr/referentiel}texte":
                                texte = texte_complet(element)
                                if texte: textes.append(texte)
                        
                        lignes.append({
                            "fichier_source": os.path.basename(file_name),
                            "date_seance": date_seance,
                            "date_jour": date_jour,
                            "numero_seance": numero_seance,
                            "point": titre_point,
                            "orateur": "; ".join(noms) if noms else None,
                            "id_orateur": "; ".join(ids) if ids else None,
                            "texte": " ".join(textes) if textes else None
                        })
                        
    if not lignes:
        raise ValueError(f"Aucune intervention extraite des fichiers XML de {zip_path}")

    df_interventions = pd.DataFrame(lignes)
    
    # Nettoyage et typage
    df_interventions = df_interventions.replace(r"[\r\n]+", " ", regex=True)
    for col in df_interventions.columns:
        df_interventions[col] = df_interventions[col].astype("string").str.strip()
        

except Exception as e:
    logging.exception(f"Échec de la transformation Silver des débats : {e}")
    raise RuntimeError("Échec de la transformation Silver des débats") from e

# %%
df_interventions.head()

# %%
logging.info("Sauvegarde de la table Silver des interventions")    

try:
    logging.info("Début de la sauvegarde de la table Silver des interventions")

    output_file = AN_SILVER / "interventions.parquet"
    output_file.parent.mkdir(parents=True, exist_ok=True)
    df_interventions.to_parquet(output_file, index=False)
    
    logging.info(f"Table Silver des interventions sauvegardée avec succès ({len(df_interventions)} lignes).")

except Exception as e:
    logging.exception(f"Échec de la sauvegarde de la table Silver des débats : {e}")
    raise RuntimeError("Échec du traitement Silver débats") from e

