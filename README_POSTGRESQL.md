# Configuration PostgreSQL pour Auth Centralise

## Étapes de configuration

### 1. Installer PostgreSQL
- Téléchargez et installez PostgreSQL depuis https://www.postgresql.org/download/windows/
- Pendant l'installation, notez le mot de passe de l'utilisateur `postgres`

### 2. Créer la base de données
```sql
-- Ouvrez psql ou pgAdmin et exécutez:
CREATE DATABASE auth_centralise;
```

### 3. Mettre à jour le fichier .env
Modifiez le fichier `.env` avec vos informations:
```
DB_NAME=auth_centralise
DB_USER=postgres
DB_PASSWORD=votre_vrai_mot_de_passe_postgresql
DB_HOST=localhost
DB_PORT=5432
```

### 4. Tester la connexion
```bash
# Activez l'environnement virtuel
.\venv\Scripts\activate

# Testez la connexion
python manage.py migrate --plan
python manage.py migrate
python manage.py createsuperuser
```

### 5. Alternative: Utiliser Docker avec PostgreSQL
```bash
# Créez un conteneur PostgreSQL
docker run --name postgres-auth -e POSTGRES_PASSWORD=votre_mot_de_passe -e POSTGRES_DB=auth_centralise -p 5432:5432 -d postgres:15

# Mettez à jour .env avec:
DB_HOST=localhost
DB_PASSWORD=votre_mot_de_passe
```

## Dépannage

### Erreur de connexion
- Vérifiez que PostgreSQL est en cours d'exécution
- Vérifiez que le fichier `.env` contient les bonnes informations
- Assurez-vous que la base de données `auth_centralise` existe

### Erreur d'encodage
Si vous rencontrez une erreur d'encodage UTF-8, vérifiez que votre mot de passe dans `.env` ne contient pas de caractères spéciaux non-ASCII.
