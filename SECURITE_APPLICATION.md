# Sécurité de l'application de facturation (OBR — Burundi)

Document récapitulatif des mesures de sécurité en place dans l'application.
Ce document sert de référence pour expliquer la sécurité de l'application à
un client, un auditeur ou un partenaire.

---

## 1. Authentification et sessions

| Mesure | Détail | Emplacement |
|---|---|---|
| Mots de passe hachés | Les mots de passe ne sont jamais stockés en clair (hachage Django). | Django `auth` |
| Session HttpOnly | Le cookie de session est inaccessible au JavaScript. | `facturation/settings.py:196` |
| Session SameSite=Lax | Protection contre les attaques CSRF via les cookies. | `facturation/settings.py:197` |
| Durée de session | Expiration automatique de la session après 8 heures. | `facturation/settings.py:198` |
| Contrôle d'accès | Accès aux zones sensibles réservé aux utilisateurs connectés et aux rôles autorisés. | Vues + `login_required` |

## 2. Anti brute-force (tentatives de connexion)

`RateLimitMiddleware` :

- Maximum de **10 tentatives de connexion par adresse IP** dans une fenêtre de **5 minutes**.
- Au-delà : blocage temporaire avec compte à rebours (code HTTP 429).
- Les IP locales (`127.0.0.1`, `::1`) sont autorisées sans restriction.
- Source : `superadmin/middleware.py` (classe `RateLimitMiddleware`).

## 3. En-têtes HTTP de sécurité

`SecurityHeadersMiddleware` ajoute sur chaque réponse :

- **Content-Security-Policy (CSP)** : limite les scripts, styles et médias autorisés.
- **X-Frame-Options: DENY** et `frame-ancestors 'none'` : blocage du clickjacking.
- **X-Content-Type-Options: nosniff** : empêche l'interprétation de fichiers d'un autre type MIME.
- **Referrer-Policy** et **Permissions-Policy** : limitation du suivi et des API navigateur.
- **HSTS** (en production) : force la navigation en HTTPS.
- Suppression des en-têtes `Server` et `X-Powered-By` : la technologie utilisée n'est pas divulguée.
- Source : `superadmin/middleware.py` (classe `SecurityHeadersMiddleware`).

## 4. Journalisation et audit

`AuditLogMiddleware` écrit dans `logs/security.log` :

- Les accès aux zones sensibles (`/superadmin/`, `/admin/`).
- Les erreurs HTTP 403 (refus), 404 en POST (suspicion de scan) et 500.
- La détection de motifs d'injection SQL / XSS dans les paramètres
  (`' OR`, `1=1`, `<script`, `javascript:`, `../`, `etc/passwd`, etc.).

## 5. Protection CSRF / XSS / injection SQL

- **CSRF** : token de protection natif Django sur tous les formulaires POST.
- **Injection SQL** : toutes les requêtes passent par l'ORM Django (requêtes paramétrées),
  aucune concaténation SQL manuelle.
- **XSS** : échappement automatique des variables dans les templates Django.

## 6. Sécurité des échanges avec l'OBR (obligation fiscale)

- Connexion à l'API OBR via un **jeton (fingerprint)** délivré après authentification.
- Jeton mis en **cache avec expiration de 45 minutes** (pas de jeton persistant sur le disque).
- Communication en **HTTPS** : port 8443 en production, 9443 en mode test.
- Vérification du **certificat SSL** en production (`VERIFY_CERT`).
- En cas de succès, l'application enregistre l'**identifiant fiscal et la signature
  électronique** renvoyés par l'OBR pour chaque facture.
- Source : `facturer/obr_service.py`.

## 7. Protection du code source (anti-vol)

- Tout le code Python est **chiffré avec PyArmor** avant empaquetage.
- Le fichier livré `Facturation.exe` (compilé en mode `--windowed`) ne contient
  **aucun fichier `.py` lisible**, ni clé lisible.
- Impossible de récupérer le code source depuis l'exécutable livré au client.
- Source : `construire_exe.ps1` + `crypter_code.py`.

---

## Résumé en une phrase

> Sécurité en profondeur : authentification et sessions protégées, anti brute-force
> par IP, en-têtes HTTP sécurisés, journalisation des accès sensibles, protection
> CSRF / XSS / injection SQL, échanges en HTTPS avec jetons à durée limitée vers
> l'OBR, et code source chiffré (PyArmor) dans l'exécutable livré.