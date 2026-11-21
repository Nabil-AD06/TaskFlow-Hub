<<<<<<< HEAD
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
=======
# test-trivy



## Getting started

To make it easy for you to get started with GitLab, here's a list of recommended next steps.

Already a pro? Just edit this README.md and make it your own. Want to make it easy? [Use the template at the bottom](#editing-this-readme)!

## Add your files

* [Create](https://docs.gitlab.com/user/project/repository/web_editor/#create-a-file) or [upload](https://docs.gitlab.com/user/project/repository/web_editor/#upload-a-file) files
* [Add files using the command line](https://docs.gitlab.com/topics/git/add_files/#add-files-to-a-git-repository) or push an existing Git repository with the following command:

```
cd existing_repo
git remote add origin https://gitlab.com/nabilaitdriss09/test-trivy.git
git branch -M main
git push -uf origin main
```

## Integrate with your tools

* [Set up project integrations](https://gitlab.com/nabilaitdriss09/test-trivy/-/settings/integrations)

## Collaborate with your team

* [Invite team members and collaborators](https://docs.gitlab.com/user/project/members/)
* [Create a new merge request](https://docs.gitlab.com/user/project/merge_requests/creating_merge_requests/)
* [Automatically close issues from merge requests](https://docs.gitlab.com/user/project/issues/managing_issues/#closing-issues-automatically)
* [Enable merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
* [Set auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)

## Test and Deploy

Use the built-in continuous integration in GitLab.

* [Get started with GitLab CI/CD](https://docs.gitlab.com/ci/quick_start/)
* [Analyze your code for known vulnerabilities with Static Application Security Testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
* [Deploy to Kubernetes, Amazon EC2, or Amazon ECS using Auto Deploy](https://docs.gitlab.com/topics/autodevops/requirements/)
* [Use pull-based deployments for improved Kubernetes management](https://docs.gitlab.com/user/clusters/agent/)
* [Set up protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)

***

# Editing this README

When you're ready to make this README your own, just edit this file and use the handy template below (or feel free to structure it however you want - this is just a starting point!). Thanks to [makeareadme.com](https://www.makeareadme.com/) for this template.

## Suggestions for a good README

Every project is different, so consider which of these sections apply to yours. The sections used in the template are suggestions for most open source projects. Also keep in mind that while a README can be too long and detailed, too long is better than too short. If you think your README is too long, consider utilizing another form of documentation rather than cutting out information.

## Name
Choose a self-explaining name for your project.

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation
Within a particular ecosystem, there may be a common way of installing things, such as using Yarn, NuGet, or Homebrew. However, consider the possibility that whoever is reading your README is a novice and would like more guidance. Listing specific steps helps remove ambiguity and gets people to using your project as quickly as possible. If it only runs in a specific context like a particular programming language version or operating system or has dependencies that have to be installed manually, also add a Requirements subsection.

## Usage
Use examples liberally, and show the expected output if you can. It's helpful to have inline the smallest example of usage that you can demonstrate, while providing links to more sophisticated examples if they are too long to reasonably include in the README.

## Support
Tell people where they can go to for help. It can be any combination of an issue tracker, a chat room, an email address, etc.

## Roadmap
If you have ideas for releases in the future, it is a good idea to list them in the README.

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.
>>>>>>> 481e9c331fc2e550afffd2f60e1dcc2a9d2fd13c
