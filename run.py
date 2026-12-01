import os
import sys
import threading
import time
import shutil
from datetime import datetime

# --- 1. GESTION DES CHEMINS (BUNDLE vs DATA) ---
if getattr(sys, 'frozen', False):
    BUNDLE_DIR = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    DATA_DIR = os.path.join(os.path.expanduser('~'), 'Documents', 'AppEtatCivil_Data')
else:
    BUNDLE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATA_DIR = BUNDLE_DIR

if BUNDLE_DIR not in sys.path:
    sys.path.insert(0, BUNDLE_DIR)

# --- NOUVEAU : FORCER DJANGO À UTILISER "MES DOCUMENTS" ---
os.environ['APP_DATA_DIR'] = DATA_DIR

# --- 2. INITIALISATION AU 1er LANCEMENT (NOUVEAU PC) ---
if getattr(sys, 'frozen', False):
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, 'media', 'logos_structures'), exist_ok=True)
    
    db_source = os.path.join(BUNDLE_DIR, 'db.sqlite3')
    db_dest = os.path.join(DATA_DIR, 'db.sqlite3')
    
    if not os.path.exists(db_dest) and os.path.exists(db_source):
        shutil.copy2(db_source, db_dest)

# --- 3. SÉCURITÉ ANTI-PLANTAGE ---
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mon_projet.settings')

# --- 4. SAUVEGARDE AUTOMATIQUE ---
def backup_database():
    source = os.path.join(DATA_DIR, 'db.sqlite3')
    sauvegardes_dir = os.path.join(DATA_DIR, 'sauvegardes')
    
    if os.path.exists(source):
        if not os.path.exists(sauvegardes_dir):
            os.makedirs(sauvegardes_dir)
        timestamp = datetime.now().strftime('%Y-%m-%d_%Hh%M')
        destination = os.path.join(sauvegardes_dir, f'backup_{timestamp}.sqlite3')
        try:
            shutil.copy2(source, destination)
            liste_sauvegardes = sorted([os.path.join(sauvegardes_dir, f) for f in os.listdir(sauvegardes_dir) if f.endswith('.sqlite3')])
            if len(liste_sauvegardes) > 30:
                os.remove(liste_sauvegardes[0])
        except Exception:
            pass

# --- 5. DÉMARRAGE DJANGO ---
def start_django():
    from django.core.management import execute_from_command_line
    try:
        # Applique automatiquement les nouvelles migrations sans toucher aux actes existants
        execute_from_command_line([sys.argv[0], 'migrate', '--noinput'])
        # Démarre le serveur local
        execute_from_command_line([sys.argv[0], 'runserver', '127.0.0.1:8026', '--noreload'])
    except Exception as e:
        import traceback
        with open(os.path.join(DATA_DIR, "erreur_serveur.txt"), "w") as f:
            f.write("Erreur au démarrage :\n")
            f.write(traceback.format_exc())

# --- 6. OUVERTURE NAVIGATEUR ---
def open_browser():
    time.sleep(3)
    try:
        os.startfile('http://127.0.0.1:8026/connexion/')
    except Exception:
        pass

if __name__ == "__main__":
    backup_database()
    threading.Thread(target=open_browser, daemon=True).start()
    start_django()