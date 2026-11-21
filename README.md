# TaskFlow : application de test pour IntelliOps Agent 1

TaskFlow est une application de gestion de tâches **indépendante** d'IntelliOps.
Elle sert de « client fictif » : plusieurs conteneurs Docker, lancés avec Docker Compose,
que le collecteur Docker de l'Agent 1 doit découvrir puis faire scanner avec Trivy.

Elle ne contient ni IntelliOps, ni Trivy, ni agent de sécurité.

## 1. Architecture

```
Navigateur ──► nginx (port 8080) ──┬──► frontend (Vue 3 compilé, servi par Nginx)
                                   └──► /api ──► backend (Flask + Gunicorn) ──► database (PostgreSQL)
```

| Service | Image | Rôle |
|---|---|---|
| `nginx` | `taskflow-nginx:1.0.0` (construite) | Reverse proxy, seul service exposé sur l'hôte |
| `frontend` | `taskflow-frontend:1.0.0` (construite) | Interface Vue 3 + Vite, compilée puis servie par Nginx |
| `backend` | `taskflow-backend:1.0.0` (construite) | API REST Flask (CRUD des tâches) |
| `database` | `postgres:16-alpine` (téléchargée) | Base PostgreSQL, données conservées dans le volume `pgdata` |

On obtient donc **4 conteneurs** et **4 images distinctes**.

## 2. Structure du projet

```
TaskFlow/
├── frontend/
│   ├── Dockerfile          # build Vite (Node) puis image Nginx statique
│   ├── package.json        # dépendances Vue 3 / Vite
│   ├── vite.config.js
│   ├── index.html
│   └── src/ (main.js, App.vue)
├── backend/
│   ├── Dockerfile          # Python 3.12 + Gunicorn, utilisateur non-root
│   ├── requirements.txt
│   └── app.py              # API REST : /api/health, /api/tasks
├── database/
│   └── init.sql            # crée la table tasks (au premier démarrage)
├── nginx/
│   ├── Dockerfile
│   └── nginx.conf          # / -> frontend, /api/ -> backend
├── docker-compose.yml
├── .env.example
└── README.md
```

Le service `database` n'a pas de Dockerfile : l'image officielle PostgreSQL suffit,
`init.sql` y est simplement monté.

## 3. Démarrer (Windows + Docker Desktop)

1. Lancez **Docker Desktop** et attendez qu'il soit prêt.
2. Ouvrez PowerShell dans le dossier `TaskFlow`.
3. Créez votre fichier de configuration :
   ```powershell
   copy .env.example .env
   ```
   Ouvrez `.env` et changez `POSTGRES_PASSWORD`. Ne commitez jamais `.env`.
4. Construisez et démarrez :
   ```powershell
   docker compose up -d --build
   ```
   Le premier lancement est long (téléchargement des images, `npm install`).
5. Vérifiez que tout est « healthy » :
   ```powershell
   docker compose ps
   ```
6. Ouvrez http://localhost:8080 (ou le `HTTP_PORT` choisi dans `.env`).
   Test rapide de l'API : http://localhost:8080/api/tasks

## 4. Arrêter

```powershell
docker compose down        # arrête et supprime les conteneurs, GARDE les données
docker compose down -v     # supprime aussi le volume pgdata (efface les tâches)
```

## 5. Docker Compose et labels

Le fichier fixe `name: taskflow`. Docker Compose ajoute alors automatiquement à chaque
conteneur ces labels :

| Label | Exemple | Utilité pour l'Agent 1 |
|---|---|---|
| `com.docker.compose.project` | `taskflow` | **Identifier les conteneurs de TaskFlow** |
| `com.docker.compose.service` | `backend` | Nom du service |
| `com.docker.compose.container-number` | `1` | Numéro de l'instance |
| `com.docker.compose.config-hash`, `.version`, `.oneoff`... | | Métadonnées de Compose |

En plus, chaque service porte le label `app.taskflow.component`
(`database`, `backend`, `frontend`, `reverse-proxy`).

Les conteneurs d'une autre application auront un autre `com.docker.compose.project`
(ou aucun, s'ils ont été lancés avec `docker run`) : c'est ce qui permet de les exclure.

## 6. Commandes de vérification

Conteneurs actifs du projet, avec leur image :
```powershell
docker ps --filter "label=com.docker.compose.project=taskflow" --format "table {{.Names}}\t{{.Image}}\t{{.Status}}"
```

Nom, image et **ImageID** (`sha256:...`) de chaque conteneur du projet :
```powershell
docker ps -q --filter "label=com.docker.compose.project=taskflow" | ForEach-Object { docker inspect -f "{{.Name}} | {{.Config.Image}} | {{.Image}}" $_ }
```

Labels d'un conteneur :
```powershell
docker inspect -f "{{json .Config.Labels}}" taskflow-backend-1
```

Tous les conteneurs actifs (pour comparer avec ceux du projet) :
```powershell
docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Label \"com.docker.compose.project\"}}"
```

Images présentes sur la machine, avec leur identifiant :
```powershell
docker image ls --no-trunc
```

Via l'API Docker (c'est la source de `Image` et `ImageID` ; depuis WSL2 ou Linux) :
```bash
curl --unix-socket /var/run/docker.sock \
  -G "http://localhost/containers/json" \
  --data-urlencode 'filters={"label":["com.docker.compose.project=taskflow"]}'
```
La réponse JSON contient, pour chaque conteneur, `Names`, `Image`, `ImageID` et `Labels`.

## 7. Scénarios de test pour l'Agent 1

**A. Ne pas prendre les conteneurs d'une autre application.**
Avec TaskFlow démarré, lancez un conteneur étranger :
```powershell
docker run -d --name autre-app nginx:1.25-alpine
```
L'agent ne doit découvrir que les 4 conteneurs `taskflow`.

**B. Ne pas scanner les images inutilisées.**
```powershell
docker pull alpine:3.18
```
Cette image n'est utilisée par aucun conteneur : elle ne doit pas être scannée.

**C. Dédoublonner les images partagées.**
Faites tourner 2 instances du backend (même image, 2 conteneurs) :
```powershell
docker compose up -d --scale backend=2
```
L'agent doit voir 5 conteneurs mais seulement **4 images distinctes** à scanner.
Retour à une instance : `docker compose up -d --scale backend=1`.

**D. Rescanner quand l'ImageID change.**
Notez l'ImageID du backend (commande du chapitre 6), modifiez par exemple un commentaire
dans `backend/app.py`, puis :
```powershell
docker compose up -d --build backend
```
L'ImageID de `taskflow-backend:1.0.0` a changé : l'agent doit relancer un scan pour cette image
(le nom et le tag sont identiques, seul l'identifiant diffère).

## 8. Dépannage

- **`Définissez POSTGRES_PASSWORD dans .env`** : vous avez oublié `copy .env.example .env`.
- **Port 8080 déjà utilisé** : changez `HTTP_PORT` dans `.env`.
- **Un service reste « unhealthy »** : `docker compose logs backend` (ou le nom du service).
- **Changer le mot de passe PostgreSQL après coup** n'a aucun effet tant que le volume existe :
  faites `docker compose down -v`.
