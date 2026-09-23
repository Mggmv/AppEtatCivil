import os
from pathlib import Path

# Chemin de base du projet
BASE_DIR = Path(__file__).resolve().parent.parent

# --- RÉCEPTION DU CHEMIN FORCÉ PAR RUN.PY ---
if 'APP_DATA_DIR' in os.environ:
    # En mode exécutable, run.py nous force à utiliser Mes Documents
    DATA_DIR = Path(os.environ['APP_DATA_DIR'])
else:
    # En mode développement, on utilise le dossier racine
    DATA_DIR = BASE_DIR

# Création automatique des dossiers de données s'ils n'existent pas encore
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DATA_DIR / 'media', exist_ok=True)
os.makedirs(DATA_DIR / 'media' / 'logos_structures', exist_ok=True)


# --- CONFIGURATION DE SÉCURITÉ ---
SECRET_KEY = 'votre-cle-secrete-ici' # Gardez celle que vous avez déjà
DEBUG = True # À mettre sur False en production réelle
ALLOWED_HOSTS = ['*'] # Permet le fonctionnement sur Render

# --- APPLICATIONS ---
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'registre', # Votre application d'état civil
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware', # Pour les fichiers statiques sur Render
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'mon_projet.urls'

# --- GESTION DES TEMPLATES ---
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'registre.context_processors.infos_structure', 
            ],
        },
    },
]

WSGI_APPLICATION = 'mon_projet.wsgi.application'

# --- BASE DE DONNÉES ---
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': DATA_DIR / 'db.sqlite3', # <-- CORRIGÉ : pointe vers DATA_DIR
    }
}

# --- INTERNATIONALISATION (CI) 🇨🇮 ---
LANGUAGE_CODE = 'fr-fr'
# Fuseau horaire réglé sur Abidjan pour la validité des actes
TIME_ZONE = 'Africa/Abidjan' 
USE_I18N = True
USE_TZ = True

# --- FICHIERS STATIQUES ---
STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [os.path.join(BASE_DIR, 'registre/static')]

# --- FICHIERS MÉDIAS (LOGOS, UPLOADS) ---
MEDIA_URL = '/media/'
MEDIA_ROOT = DATA_DIR / 'media' # <-- CORRIGÉ : pointe vers DATA_DIR

# --- CONFIGURATION DES ACCÈS ---
# Redirige l'agent vers le Dashboard après connexion au lieu de /accounts/profile/
LOGIN_REDIRECT_URL = 'dashboard'
# Redirige vers la page d'accueil après déconnexion
LOGOUT_REDIRECT_URL = 'home'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
