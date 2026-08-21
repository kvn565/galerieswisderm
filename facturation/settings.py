"""
Django settings for facturation project.
"""

from pathlib import Path
import os
import sys

# ═══════════════════════════════════════════════════════════════
#  CHEMINS
# ═══════════════════════════════════════════════════════════════
#  - En développement : BASE_DIR = dossier du projet
#  - Dans l'exe figé (PyInstaller) : FACTURATION_RUN_DIR pointe vers
#    le dossier OÙ se trouve l'exe (db.sqlite3, media/, logs/ y vivent).
#    Les ressources en lecture seule (templates, static) sont dans
#    le dossier temporaire _MEIPASS extrait au lancement.

_FROZEN   = getattr(sys, 'frozen', False)
_MEIPASS  = getattr(sys, '_MEIPASS', None)

_RUN_DIR  = os.environ.get('FACTURATION_RUN_DIR')
if _RUN_DIR:
    BASE_DIR = Path(_RUN_DIR)
elif _FROZEN:
    BASE_DIR = Path(os.path.dirname(sys.executable))
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

SRC_DIR = Path(_MEIPASS) if (_FROZEN and _MEIPASS) else BASE_DIR

LOGS_DIR = BASE_DIR / 'logs'
LOGS_DIR.mkdir(exist_ok=True)


# ═══════════════════════════════════════════════════════════════
#  SÉCURITÉ DE BASE
# ═══════════════════════════════════════════════════════════════

SECRET_KEY = ')g)fllhbq=1oyb4l@=!-9(5xfv4yz_q7&fg#g^p6%im_=v&q2e'
# Clé aléatoire forte générée le 19/08/2026. Ne pas partager ni versionner sur un dépôt public.

DEBUG = False
# ⚠️ False en production : active la vérification du certificat SSL OBR (VERIFY_CERT),
#    HSTS et empêche l'affichage d'informations sensibles sur les erreurs.

ALLOWED_HOSTS = ['127.0.0.1', 'localhost']
# Accès LAN autorisé dynamiquement : on ajoute les adresses IP locales de la machine
# (l'app est servie sur 0.0.0.0 par waitress / runserver — voir demarrer_reseau.bat).
import socket
try:
    _local_ips = socket.gethostbyname_ex(socket.gethostname())[2]
    ALLOWED_HOSTS += _local_ips
except Exception:
    pass


# ═══════════════════════════════════════════════════════════════
#  APPLICATIONS INSTALLÉES
#  ✅ 'societe' DOIT être avant 'superadmin'
#     superadmin/models.py importe depuis societe.models (FK)
# ═══════════════════════════════════════════════════════════════

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',

    # ── Modules socle ─────────────────────────────────────────────
    'societe',      # ✅ AVANT superadmin (FK dependency)
    'superadmin',
    'accounts',

    # ── Modules métier créés ──────────────────────────────────────
    'categories',
    'clients',

    # ── Modules en cours de création (décommenter au fur et à mesure)
    'taux',
    'fournisseurs',
    'produits',
    'services',
    'stock',
    'facturer',
    'rapports',
    'devis',
    'equipe',
    'packages',
    'caisse',
]


# ═══════════════════════════════════════════════════════════════
#  MIDDLEWARE
# ═══════════════════════════════════════════════════════════════

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'superadmin.middleware.SecurityHeadersMiddleware',   # En-têtes HTTP sécurité
    'superadmin.middleware.NoCacheMiddleware',           # Rechargement forcé (anti-cache navigateur)
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'superadmin.middleware.SocieteMiddleware',           # Attache request.societe (single-tenant)
    'superadmin.middleware.RateLimitMiddleware',         # Anti brute-force
    'superadmin.middleware.AuditLogMiddleware',          # Journal sécurité
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


# ═══════════════════════════════════════════════════════════════
#  URLS & AUTH
# ═══════════════════════════════════════════════════════════════

ROOT_URLCONF = 'facturation.urls'

AUTH_USER_MODEL    = 'superadmin.Utilisateur'
LOGIN_URL          = '/accounts/login/'
LOGIN_REDIRECT_URL = '/accueil/'

# Single-tenant : pas de système de licence (accès permanent)


# ═══════════════════════════════════════════════════════════════
#  TEMPLATES
# ═══════════════════════════════════════════════════════════════

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [SRC_DIR / 'templates'],   # ✅ Dossier templates/ à la racine du projet
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'superadmin.context_processors.app_config',
                'superadmin.context_processors.obr_mode',
                'superadmin.context_processors.app_base_url',
            ],
        },
    },
]

WSGI_APPLICATION = 'facturation.wsgi.application'


# ═══════════════════════════════════════════════════════════════
#  BASE DE DONNÉES
# ═══════════════════════════════════════════════════════════════

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}


# ═══════════════════════════════════════════════════════════════
#  CACHE  (requis pour le Rate Limiting)
# ═══════════════════════════════════════════════════════════════

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "facturation-ratelimit",
    }
}
# ── Option Redis (plus robuste en production) :
# pip install django-redis
# CACHES = {
#     "default": {
#         "BACKEND": "django_redis.cache.RedisCache",
#         "LOCATION": "redis://127.0.0.1:6379/1",
#     }
# }


# ═══════════════════════════════════════════════════════════════
#  RATE LIMITING (RateLimitMiddleware)
# ═══════════════════════════════════════════════════════════════

RATELIMIT_LOGIN_MAX    = 10   # Max 10 tentatives POST sur /accounts/login/ en 5 minutes
RATELIMIT_LOGIN_WINDOW = 300

SUPERADMIN_WHITELIST_IPS = ['127.0.0.1', '::1']


# ═══════════════════════════════════════════════════════════════
#  SESSIONS
# ═══════════════════════════════════════════════════════════════

SESSION_COOKIE_HTTPONLY         = True
SESSION_COOKIE_SAMESITE         = 'Lax'
SESSION_COOKIE_AGE              = 28800   # 8 heures
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# À activer en production (HTTPS uniquement) :
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE    = True
# SECURE_SSL_REDIRECT   = True


# ═══════════════════════════════════════════════════════════════
#  SÉCURITÉ DJANGO NATIVE
# ═══════════════════════════════════════════════════════════════

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS             = 'DENY'


# ═══════════════════════════════════════════════════════════════
#  VALIDATION MOTS DE PASSE
# ═══════════════════════════════════════════════════════════════

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# ═══════════════════════════════════════════════════════════════
#  INTERNATIONALISATION
# ═══════════════════════════════════════════════════════════════

LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Bujumbura'

USE_I18N = True
USE_L10N = False          # ← Important pour les formats français
USE_TZ = True            # ← Très important (ne pas commenter !)

# Devise par défaut pour le Burundi
DEFAULT_CURRENCY = 'BIF'

# ==============================================================
# Configuration des formats de date et heure (recommandé)
# ==============================================================

# Formats d'affichage par défaut (format français)
DATE_FORMAT = 'd/m/Y'                    # jj/mm/aaaa
TIME_FORMAT = 'H:i'                      # 14:30
DATETIME_FORMAT = 'd/m/Y H:i'            # 25/03/2026 14:30

# Formats acceptés en saisie
DATE_INPUT_FORMATS = [
    '%d/%m/%Y',     # 25/03/2026
    '%d-%m-%Y',     # 25-03-2026
    '%Y-%m-%d',     # 2026-03-25
]

# Formats courts (utiles pour les listes et admin)
SHORT_DATE_FORMAT = 'd/m/Y'
SHORT_DATETIME_FORMAT = 'd/m/Y H:i'

# Optionnel : format avec secondes si tu en as besoin
# TIME_FORMAT = 'H:i:s'

# ═══════════════════════════════════════════════════════════════
#  FICHIERS STATIQUES & MEDIA
# ═══════════════════════════════════════════════════════════════

STATIC_URL  = '/static/'
STATICFILES_DIRS = [SRC_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'   # copie de production (collectstatic)
MEDIA_URL   = '/media/'
MEDIA_ROOT  = os.path.join(BASE_DIR, 'media')

# WhiteNoise : sert les fichiers statiques sans serveur externe.
# WHITENOISE_USE_FINDERS = True  → sert directement depuis STATICFILES_DIRS
# (utile dans l'exe figé où collectstatic n'a pas besoin de tourner).
WHITENOISE_USE_FINDERS = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# ═══════════════════════════════════════════════════════════════════════════
#  EMAIL (Gmail SMTP)
# ═══════════════════════════════════════════════════════════════════════════

# Pour Gmail :
#   1. Active 2FA sur ton compte Google
#   2. Crée un "Mot de passe d'application" :
#      https://myaccount.google.com/apppasswords
#   3. Utilise ce mot de passe ci-dessous
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'votre.email@gmail.com'       # ← À CHANGER
EMAIL_HOST_PASSWORD = 'votre-mot-de-passe-app'  # ← À CHANGER (mot de passe d'application)
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER


# ═══════════════════════════════════════════════════════════════
#  LOGGING
# ═══════════════════════════════════════════════════════════════

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'security': {
            'format': '[{asctime}] [{levelname}] {message}',
            'style': '{',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'security_file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'security.log'),
            'maxBytes': 5 * 1024 * 1024,
            'backupCount': 10,
            'formatter': 'security',
            'encoding': 'utf-8',
        },
        'app_file': {
            'level': 'WARNING',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'app.log'),
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 5,
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'security',
        },
    },
    'loggers': {
        'superadmin.security': {
            'handlers': ['security_file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
        'django': {
            'handlers': ['console', 'app_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'django.request': {
            'handlers': ['console','app_file'],
            'level': 'ERROR',
            'propagate': True,
        },
    },
}
