import os
import sys
from pathlib import Path


def find_project_root() -> Path:
    """
    Détecte la racine du repository data à partir de l'emplacement de ce module.
    """
    module_path = Path(__file__).resolve()
    for candidate in module_path.parents:
        if (candidate / "lib" / "config.py").is_file():
            return candidate

    raise FileNotFoundError("Impossible de trouver la racine du repository data.")


# Détection de la racine du repository
PROJECT_ROOT = find_project_root()

# Ajout au PYTHONPATH
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# Racine des données (variable d'environnement prioritaire)
DATA_ROOT = Path(os.getenv("DATA_ROOT", "/data"))


# Assemblée nationale
AN_BRONZE = DATA_ROOT / "AN" / "bronze"
AN_SILVER = DATA_ROOT / "AN" / "silver"
AN_GOLD = DATA_ROOT / "AN" / "gold"

# Union européenne
EU_BRONZE = DATA_ROOT / "EU" / "bronze"
EU_SILVER = DATA_ROOT / "EU" / "silver"
EU_GOLD = DATA_ROOT / "EU" / "gold"

# Sénat
SNT_BRONZE = DATA_ROOT / "SNT" / "bronze"
SNT_SILVER = DATA_ROOT / "SNT" / "silver"
SNT_GOLD = DATA_ROOT / "SNT" / "gold"