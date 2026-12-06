
# TP8 — Authentification JWT et contrôle d'accès

**Module :** Développement de microservices  
**Projet :** Application de location de véhicules

## 1. Objectif du TP

Dans ce TP, j'ai ajouté un système d'authentification et de contrôle d'accès à mon application de location de véhicules.

Le but est de permettre aux utilisateurs de se connecter avec un JWT et de limiter certaines actions selon leur rôle.

J'ai utilisé deux rôles :
- **client** : peut consulter les véhicules et gérer ses propres locations.
- **admin** : peut gérer les véhicules et consulter toutes les locations.

J'ai également ajouté une protection pour empêcher un client de consulter les locations d'un autre utilisateur.

## 2. Service Auth

J'ai utilisé le service `auth` avec sa propre base de données PostgreSQL.

Les services sont accessibles sur les ports suivants :

| Service | Port |
|---|---|
| Véhicules | 8000 |
| Locations | 8002 |
| Auth | 8004 |

Le service Auth propose deux routes principales :

- `POST /register` : inscription d'un utilisateur.
- `POST /token` : connexion et génération d'un JWT.

Les mots de passe sont hachés avec bcrypt avant d'être enregistrés.

Le JWT utilise l'algorithme HS256 et reste valide pendant 8 heures.

Il contient les informations suivantes :

- `sub` : identifiant de l'utilisateur.
- `role` : rôle de l'utilisateur.
- `exp` : date d'expiration du token.

## 3. Création de la table utilisateurs

J'ai utilisé Alembic pour créer la table `utilisateurs`.

Commande :

```bash
docker compose exec auth alembic revision --autogenerate -m "table utilisateurs"
```

Migration générée :

```text
82932e86754f_table_utilisateurs.py
```

J'ai ensuite appliqué la migration :

```bash
docker compose exec auth alembic upgrade head
```

La table contient les colonnes :

```text
id
email
mot_de_passe_hache
role
```

L'email est unique dans la base de données.

## 4. Test de l'inscription

J'ai commencé par créer un utilisateur client.

Commande :

```bash
curl -i -X POST http://localhost:8004/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "client@ensi.com",
    "mot_de_passe": "Test123456!"
  }'
```

Résultat obtenu :

```text
HTTP/1.1 201 Created
```

```json
{
  "id": 1,
  "email": "client@ensi.com",
  "role": "client"
}
```

L'inscription fonctionne. Le rôle `client` est attribué automatiquement.

Le mot de passe n'apparaît pas dans la réponse.

## 5. Test de connexion JWT

Après l'inscription, j'ai testé la connexion.

Commande :

```bash
curl -i -X POST http://localhost:8004/token \
  -H "Content-Type: application/json" \
  -d '{
    "email": "client@ensi.com",
    "mot_de_passe": "Test123456!"
  }'
```

Résultat obtenu :

```text
HTTP/1.1 200 OK
```

La réponse contient :

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

Le token permet ensuite d'accéder aux routes protégées.

Pour faciliter les tests, j'ai enregistré le JWT dans une variable :

```bash
TOKEN=$(curl -s -X POST http://localhost:8004/token \
  -H "Content-Type: application/json" \
  -d '{"email":"client@ensi.com","mot_de_passe":"Test123456!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

## 6. Protection du service Véhicules

J'ai modifié `services/vehicules/app/security.py` pour vérifier les JWT.

J'ai utilisé `HTTPBearer` et `jwt.decode()` pour récupérer les informations de l'utilisateur.

J'ai ensuite protégé les routes de création, modification et suppression avec :

```python
Depends(exiger_role("admin"))
```

Les routes GET restent publiques.

### Test 1 : création sans JWT

```bash
curl -i -X POST http://localhost:8000/vehicules \
  -H "Content-Type: application/json" \
  -d '{"modele":"Renault Clio","tarif_par_jour":300,"places":5}'
```

Résultat obtenu :

```text
HTTP/1.1 401 Unauthorized
```

```json
{
  "detail": "Jeton requis"
}
```

L'accès est refusé car aucun JWT n'a été fourni.

### Test 2 : création avec un compte client

```bash
curl -i -X POST http://localhost:8000/vehicules \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"modele":"Renault Clio","tarif_par_jour":300,"places":5}'
```

Résultat obtenu :

```text
HTTP/1.1 403 Forbidden
```

```json
{
  "detail": "Accès interdit"
}
```

Le JWT est valide, mais le rôle `client` n'autorise pas cette opération.

### Test 3 : création avec un compte admin

Pour tester le rôle administrateur, j'ai créé un deuxième utilisateur puis modifié son rôle dans PostgreSQL.

```bash
docker compose exec db-auth psql -U app -d auth \
  -c "UPDATE utilisateurs SET role='admin' WHERE email='admin@ensi.com';"
```

J'ai ensuite vérifié les utilisateurs :

```text
 id |      email      |  role
----+-----------------+--------
  1 | client@ensi.com | client
  2 | admin@ensi.com  | admin
```

Après la connexion du compte admin, j'ai récupéré son JWT :

```bash
ADMIN_TOKEN=$(curl -s -X POST http://localhost:8004/token \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@ensi.com","mot_de_passe":"Admin123456!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

J'ai testé la création d'un véhicule :

```bash
curl -i -X POST http://localhost:8000/vehicules \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"modele":"Renault Clio","tarif_par_jour":300,"places":5}'
```

Résultat obtenu :

```text
HTTP/1.1 201 Created
```

```json
{
  "modele": "Renault Clio",
  "tarif_par_jour": 300.0,
  "places": 5,
  "id": 2
}
```

Le compte admin peut donc ajouter un véhicule.

## 7. Protection du service Locations

Dans le service `locations`, j'ai ajouté la colonne `user_id` pour enregistrer le propriétaire de chaque location.

J'ai généré une migration Alembic :

```bash
docker compose exec locations alembic revision --autogenerate -m "ajout user_id locations"
```

Migration obtenue :

```text
84580eb07db6_ajout_user_id_locations.py
```

La migration ajoute cette colonne :

```python
op.add_column(
    'locations',
    sa.Column('user_id', sa.Integer(), server_default='0', nullable=False)
)
```

J'ai appliqué la migration :

```bash
docker compose exec locations alembic upgrade head
```

Les neuf anciennes locations ont été conservées avec `user_id = 0`.

Pour les nouvelles locations, le `user_id` est récupéré directement depuis le JWT :

```python
user_id=int(user["sub"])
```

Un client ne peut donc pas choisir lui-même le propriétaire de sa location.

## 8. Test de création d'une location

J'ai créé une location avec mon compte client.

Commande :

```bash
curl -i -X POST http://localhost:8002/locations \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "vehicule_id": 2,
    "date_debut": "2027-04-10",
    "date_fin": "2027-04-12",
    "email": "client@ensi.com"
  }'
```

Résultat obtenu :

```text
HTTP/1.1 201 Created
```

```json
{
  "vehicule_id": 2,
  "date_debut": "2027-04-10",
  "date_fin": "2027-04-12",
  "email": "client@ensi.com",
  "id": 10,
  "tarif_par_jour": 300.0,
  "prix_total": 600.0,
  "statut": "CREATED"
}
```

La location a bien été créée.

J'ai ensuite vérifié le propriétaire dans PostgreSQL :

```bash
docker compose exec db-locations psql -U app -d locations \
  -c "SELECT id, vehicule_id, statut, user_id FROM locations WHERE id=10;"
```

Résultat :

```text
 id | vehicule_id |  statut  | user_id
----+-------------+----------+---------
 10 |           2 | RESERVED |       1
```

On voit que la location appartient bien à l'utilisateur `1`.

Le statut est également passé de `CREATED` à `RESERVED` grâce au traitement des événements RabbitMQ.

## 9. Protection BOLA

La protection BOLA (Broken Object Level Authorization) permet d'empêcher un utilisateur d'accéder aux ressources d'un autre utilisateur en changeant simplement leur identifiant dans l'URL.

### Test 1 : un client consulte sa propre location

```bash
curl -i http://localhost:8002/locations/10 \
  -H "Authorization: Bearer $TOKEN"
```

Résultat obtenu :

```text
HTTP/1.1 200 OK
```

Le client peut consulter sa location `10`.

### Test 2 : un autre client essaie de consulter la location 10

J'ai créé un autre compte :

```bash
curl -s -X POST http://localhost:8004/register \
  -H "Content-Type: application/json" \
  -d '{"email":"client2@ensi.com","mot_de_passe":"Test123456!"}'
```

Résultat :

```json
{
  "id": 3,
  "email": "client2@ensi.com",
  "role": "client"
}
```

J'ai récupéré son JWT :

```bash
TOKEN2=$(curl -s -X POST http://localhost:8004/token \
  -H "Content-Type: application/json" \
  -d '{"email":"client2@ensi.com","mot_de_passe":"Test123456!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
```

Puis j'ai essayé de consulter la location `10` :

```bash
curl -i http://localhost:8002/locations/10 \
  -H "Authorization: Bearer $TOKEN2"
```

Résultat obtenu :

```text
HTTP/1.1 404 Not Found
```

```json
{
  "detail": "Location introuvable"
}
```

Le deuxième client ne peut pas accéder à la location du premier client.

La protection BOLA fonctionne donc correctement.

## 10. Tests des JWT invalides et expirés

### Test 1 : JWT invalide

```bash
curl -i http://localhost:8002/locations \
  -H "Authorization: Bearer token-invalide"
```

Résultat obtenu :

```text
HTTP/1.1 401 Unauthorized
```

```json
{
  "detail": "Jeton invalide"
}
```

### Test 2 : JWT expiré

J'ai généré un JWT dont la date d'expiration est déjà dépassée :

```bash
EXPIRED_TOKEN=$(docker compose exec -T auth python -c '
import os, jwt, datetime

payload = {
    "sub": "1",
    "role": "client",
    "exp": datetime.datetime.now(datetime.timezone.utc)
           - datetime.timedelta(hours=1)
}

print(jwt.encode(
    payload,
    os.environ["JWT_SECRET"],
    algorithm="HS256"
))
')
```

Puis j'ai essayé d'accéder aux locations :

```bash
curl -i http://localhost:8002/locations \
  -H "Authorization: Bearer $EXPIRED_TOKEN"
```

Résultat obtenu :

```text
HTTP/1.1 401 Unauthorized
```

```json
{
  "detail": "Jeton expiré"
}
```

Le service refuse donc les JWT invalides ou expirés.

## 11. Tableau récapitulatif des tests

| Test | Résultat |
|---|---|
| Inscription utilisateur | 201 Created |
| Connexion utilisateur | 200 OK |
| Ajouter véhicule sans JWT | 401 Unauthorized |
| Ajouter véhicule avec CLIENT | 403 Forbidden |
| Ajouter véhicule avec ADMIN | 201 Created |
| Consulter locations sans JWT | 401 Unauthorized |
| Lister les locations du CLIENT | 200 OK |
| Lister toutes les locations avec ADMIN | 200 OK |
| Créer une location avec CLIENT | 201 Created |
| Vérifier user_id dans PostgreSQL | user_id = 1 |
| Consulter sa propre location | 200 OK |
| Consulter la location d'un autre client | 404 Not Found |
| JWT invalide | 401 Unauthorized |
| JWT expiré | 401 Unauthorized |

Tous ces tests ont été réalisés avec succès.

## 12. Conclusion

Dans ce TP, j'ai mis en place une authentification JWT dans mon application de location de véhicules.

J'ai créé un service Auth indépendant avec sa propre base PostgreSQL et ajouté la gestion des rôles `client` et `admin`.

J'ai ensuite sécurisé les routes des services Véhicules et Locations.

Les tests montrent qu'un client ne peut pas ajouter de véhicule et qu'il peut consulter uniquement ses propres locations. Un administrateur peut gérer les véhicules et consulter toutes les locations.

J'ai également vérifié que les JWT invalides ou expirés sont refusés.

Enfin, les fonctionnalités réalisées dans les TP précédents, notamment RabbitMQ et la Saga, ont été conservées.
