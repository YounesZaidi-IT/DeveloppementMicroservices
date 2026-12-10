# Démonstration — Location de véhicules (Microservices)

**Étudiant : Younes Zaidi**  
**Module : Développement de microservices en Python**  
**Dépôt GitHub :** https://github.com/YounesZaidi-IT/DeveloppementMicroservices

> Ouvrir le Terminal dans le dossier `microservices-template`. Exécuter les commandes dans **le même terminal** afin de conserver les variables (`TOKEN`, `ADMIN_TOKEN`, etc.). Les comptes ci-dessous sont ceux créés pour le TP local, pas des identifiants à utiliser en production. Ne pas afficher les JWT complets pendant la soutenance.

## 1 — Docker : démarrer et vérifier

```bash
docker compose up -d
docker compose ps

curl -i http://localhost:8000/health   # vehicules
curl -i http://localhost:8002/health   # locations
curl -i http://localhost:8004/health   # auth
```

**Attendu :** services opérationnels ; HTTP `200 OK` pour les trois endpoints `/health`.

## 2 — Auth : inscription, connexion et JWT

**Test d’inscription (`POST /register`) :** créer un compte de démonstration avec un email différent à chaque exécution, pour éviter le conflit `409`.

```bash
DEMO_EMAIL="demo_$(date +%s)@ensi.com"

curl -i -X POST http://localhost:8004/register \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$DEMO_EMAIL\",\"mot_de_passe\":\"Test123456!\"}"
```

**Attendu :** `HTTP/1.1 201 Created`, réponse avec `id`, `email` et `role: "client"` (sans mot de passe).

**Tester la connexion avec ce nouveau compte :**

```bash
curl -i -X POST http://localhost:8004/token \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$DEMO_EMAIL\",\"mot_de_passe\":\"Test123456!\"}"
```

**Attendu :** `200 OK`, `access_token` et `token_type: "bearer"`. Ne pas afficher ou partager ce token en dehors du TP.

**Récupérer ensuite les JWT des comptes déjà préparés pour la démonstration :**

```bash
TOKEN=$(curl -fsS -X POST http://localhost:8004/token \
  -H 'Content-Type: application/json' \
  -d '{"email":"client@ensi.com","mot_de_passe":"Test123456!"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

ADMIN_TOKEN=$(curl -fsS -X POST http://localhost:8004/token \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@ensi.com","mot_de_passe":"Admin123456!"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

test -n "$TOKEN" && echo 'CLIENT JWT OK'
test -n "$ADMIN_TOKEN" && echo 'ADMIN JWT OK'
```

**Attendu :** `CLIENT JWT OK`, `ADMIN JWT OK`. JWT contient `sub`, `role`, `exp` (8 heures).

## 3 — RBAC : vérifier 401, 403 et 201

**POST sans JWT ⇒ 401**

```bash
curl -i -X POST http://localhost:8000/vehicules \
  -H 'Content-Type: application/json' \
  -d '{"modele":"Demo non autorisee","tarif_par_jour":250,"places":5}'
```

**Attendu :** `401 Unauthorized`, `{"detail":"Jeton requis"}`.

**POST avec CLIENT ⇒ 403**

```bash
curl -i -X POST http://localhost:8000/vehicules \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"modele":"Demo non autorisee","tarif_par_jour":250,"places":5}'
```

**Attendu :** `403 Forbidden`, `{"detail":"Accès interdit"}`.

**POST avec ADMIN ⇒ 201 (création du véhicule de démonstration)**

```bash
VEHICULE_RESPONSE=$(curl -fsS -X POST http://localhost:8000/vehicules \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"modele":"Voiture Demo Soutenance","tarif_par_jour":250,"places":5}')

echo "$VEHICULE_RESPONSE" | python3 -m json.tool
VEHICULE_ID=$(echo "$VEHICULE_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "VEHICULE_ID=$VEHICULE_ID"
curl -i "http://localhost:8000/vehicules/$VEHICULE_ID"
```

**Attendu :** un véhicule avec `tarif_par_jour=250` et un `id` attribué automatiquement. Si la commande échoue, ne pas utiliser les variables vides dans les étapes suivantes.

## 4 — REST + Locations : créer une location de 2 jours

Pour limiter les conflits avec les dates des anciens TP, les dates de démonstration sont placées en juin et juillet 2028. Choisir d'autres dates si la démonstration a déjà été exécutée.

```bash
LOCATION_RESPONSE=$(curl -fsS -X POST http://localhost:8002/locations \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"vehicule_id\":$VEHICULE_ID,\"date_debut\":\"2028-06-10\",\"date_fin\":\"2028-06-12\",\"email\":\"client@ensi.com\"}")

echo "$LOCATION_RESPONSE" | python3 -m json.tool
LOCATION_ID=$(echo "$LOCATION_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "LOCATION_ID=$LOCATION_ID"
```

**Attendu :** création HTTP 201, prix `2 × 250 = 500 DH`, statut initial `CREATED` (il peut évoluer très rapidement). Les services communiquent en REST pour obtenir le prix du véhicule.

## 5 — RabbitMQ + Saga : suivre la location

```bash
curl -s "http://localhost:8002/locations/$LOCATION_ID" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

docker compose logs --tail=60 locations vehicules paiement notifications

docker compose exec db-locations psql -U app -d locations \
  -c "SELECT id, vehicule_id, prix_total, statut, user_id FROM locations WHERE id=$LOCATION_ID;"
```

**Attendu si tous les consumers tournent :** `CREATED → RESERVED → PAID`. Pour la simulation du TP7, les paiements **≤ 1000 DH** sont acceptés. Si le statut reste `CREATED` ou `RESERVED`, examiner les logs : ne pas annoncer `PAID` si ce n'est pas visible.

**Événements utiles :** `location.created`, `vehicle.reserved`, `payment.processed`.

## 6 — Saga Compensation : simuler l'échec du paiement

Nouvelle location de 5 jours : `5 × 250 = 1250 DH` ; dans la simulation du TP7, ce montant entraîne `payment.failed`.

```bash
FAILED_RESPONSE=$(curl -fsS -X POST http://localhost:8002/locations \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"vehicule_id\":$VEHICULE_ID,\"date_debut\":\"2028-07-10\",\"date_fin\":\"2028-07-15\",\"email\":\"client@ensi.com\"}")

echo "$FAILED_RESPONSE" | python3 -m json.tool
FAILED_ID=$(echo "$FAILED_RESPONSE" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "FAILED_ID=$FAILED_ID"

# Vérifier après traitement des événements
curl -s "http://localhost:8002/locations/$FAILED_ID" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

docker compose exec db-vehicules psql -U app -d vehicules \
  -c "SELECT location_id, vehicule_id, statut FROM reservations_vehicules WHERE location_id=$FAILED_ID;"

docker compose logs --tail=80 locations vehicules paiement
```

**Attendu si Saga et compensation fonctionnent :** location `CANCELLED`, réservation du véhicule `CANCELLED`, événement `vehicle.release` après `payment.failed`. Les traitements sont asynchrones : vérifier de nouveau si nécessaire.

## 7 — BOLA : empêcher un client de lire la location d'un autre

```bash
TOKEN2=$(curl -fsS -X POST http://localhost:8004/token \
  -H 'Content-Type: application/json' \
  -d '{"email":"client2@ensi.com","mot_de_passe":"Test123456!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

# Propriétaire (CLIENT 1) : 200
curl -i "http://localhost:8002/locations/$LOCATION_ID" \
  -H "Authorization: Bearer $TOKEN"

# Autre utilisateur (CLIENT 2) : 404
curl -i "http://localhost:8002/locations/$LOCATION_ID" \
  -H "Authorization: Bearer $TOKEN2"
```

**Attendu :** `200 OK` pour Client 1 ; `404 Not Found` pour Client 2. `user_id` est pris du JWT, pas du corps JSON de création.

## 8 — JWT invalide et JWT expiré

**JWT invalide ⇒ 401**

```bash
curl -i http://localhost:8002/locations \
  -H 'Authorization: Bearer token-invalide'
```

**JWT expiré ⇒ 401**

```bash
EXPIRED_TOKEN=$(docker compose exec -T auth python -c '
import os, jwt, datetime
payload = {
    "sub": "1", "role": "client",
    "exp": datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
}
print(jwt.encode(payload, os.environ["JWT_SECRET"], algorithm="HS256"))
')

curl -i http://localhost:8002/locations \
  -H "Authorization: Bearer $EXPIRED_TOKEN"
```

**Attendu :** `401`, `Jeton invalide` / `Jeton expiré`.

## 9 — Montrer la séparation des bases PostgreSQL

```bash
# Auth
docker compose exec db-auth psql -U app -d auth \
  -c 'SELECT id, email, role FROM utilisateurs;'

# Véhicules
docker compose exec db-vehicules psql -U app -d vehicules \
  -c 'SELECT id, modele, tarif_par_jour FROM vehicules;'

# Locations
docker compose exec db-locations psql -U app -d locations \
  -c 'SELECT id, vehicule_id, prix_total, statut, user_id FROM locations ORDER BY id DESC LIMIT 10;'
```

**À expliquer :** les données de chaque service sont isolées. Aucune jointure SQL directe entre bases de microservices n'est nécessaire.

## 10 — Liens de démonstration

- Auth Swagger : http://localhost:8004/docs
- Véhicules Swagger : http://localhost:8000/docs
- Locations Swagger : http://localhost:8002/docs
- RabbitMQ Management : http://localhost:15672 (environnement de TP : `guest/guest`, si non modifié)
- GitHub : https://github.com/YounesZaidi-IT/DeveloppementMicroservices

## 11 — Tableau mémo

| Test | Résultat attendu |
|---|---|
| Health | 200 |
| POST /register (nouvel utilisateur) | 201 |
| POST /token (connexion) | 200 + JWT |
| POST véhicule sans token | 401 |
| POST véhicule avec CLIENT | 403 |
| POST véhicule avec ADMIN | 201 |
| POST location avec CLIENT | 201 |
| Saga normale | `PAID` si traitement complet |
| Saga paiement refusé | `CANCELLED` + compensation si traitement complet |
| Lecture de sa propre location | 200 |
| Lecture par un autre client | 404 |
| Token invalide / expiré | 401 |

