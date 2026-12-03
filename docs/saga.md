

 TP7 — Saga et Compensation

## Projet : Location de véhicules

Dans ce TP, j'ai utilisé RabbitMQ pour gérer la réservation et le paiement d'une location de véhicule.

## 1. Fonctionnement de la Saga

1. Le client crée une location : CREATED.
2. Le service vehicules réserve la voiture : RESERVED.
3. Le service paiement vérifie le montant.
4. Si le paiement est accepté : PAID.
5. Si le paiement est refusé : CANCELLED.
6. En cas de refus, la voiture est libérée (compensation).

### Événements RabbitMQ

| Événement | Description |
|---|---|
| location.created | Nouvelle location créée |
| vehicle.reserved | Véhicule réservé |
| vehicle.rejected | Véhicule indisponible |
| payment.processed | Paiement accepté |
| payment.failed | Paiement refusé |
| vehicle.release | Libération de la réservation |

Chaque microservice modifie uniquement sa propre base de données.

## 2. Test : paiement accepté (750 DH)

Création d'une location de 3 jours :

```bash
curl -i -X POST http://localhost:8002/locations \
  -H "Content-Type: application/json" \
  -d '{
    "vehicule_id": 1,
    "date_debut": "2027-02-10",
    "date_fin": "2027-02-13",
    "email": "client@ensi.com"
  }'
```

Résultat : HTTP 201 Created.

Vérification du statut :

```bash
curl http://localhost:8002/locations/8
```

Résultat :

```json
{
  "id": 8,
  "vehicule_id": 1,
  "prix_total": 750.0,
  "statut": "PAID"
}
```

Le paiement est accepté car 750 DH est inférieur à 1 000 DH.

## 3. Test : paiement refusé (1 500 DH)

Création d'une location de 6 jours :

```bash
curl -i -X POST http://localhost:8002/locations \
  -H "Content-Type: application/json" \
  -d '{
    "vehicule_id": 1,
    "date_debut": "2027-03-10",
    "date_fin": "2027-03-16",
    "email": "client@ensi.com"
  }'
```

Vérification :

```bash
curl http://localhost:8002/locations/9
```

Résultat :

```json
{
  "id": 9,
  "vehicule_id": 1,
  "prix_total": 1500.0,
  "statut": "CANCELLED"
}
```

Le paiement est refusé car le montant dépasse 1 000 DH.

## 4. Vérification de la compensation

Après le refus du paiement, le service locations publie l'événement vehicle.release.

Le service vehicules reçoit cet événement et annule la réservation.

Vérification dans PostgreSQL :

```bash
docker compose exec db-vehicules \
  psql -U app -d vehicules \
  -c "SELECT location_id, vehicule_id, statut FROM reservations_vehicules ORDER BY id;"
```

Résultat observé pour la location 9 :

```text
location_id | vehicule_id | statut
------------+-------------+----------
9           | 1           | CANCELLED
```

La voiture est donc libérée après l'échec du paiement.

## 5. Test : compensation après une panne

Pour vérifier que RabbitMQ conserve les événements lorsque le Consumer est arrêté, j'ai désactivé temporairement le Consumer du service vehicules.

Dans docker-compose.yml :

```yaml
vehicules:
  environment:
    CONSOMMATEUR_ACTIF: "0"
```

Puis :

```bash
docker compose up -d --force-recreate vehicules
```

Vérification :

```bash
docker compose exec vehicules printenv CONSOMMATEUR_ACTIF
```

Résultat : 0.

### Publication manuelle du message

Dans RabbitMQ Management :

http://localhost:15672

Identifiants : guest / guest.

Ouvrir Exchanges → events → Publish message.

Routing key :

```text
vehicle.release
```

Payload JSON :

```json
{
  "message_id": "test-compensation-007",
  "location_id": 7
}
```

Publier le message.

### Vérifier le message en attente

```bash
docker compose exec rabbitmq \
  rabbitmqctl list_queues name consumers messages_ready
```

Résultat observé :

```text
reservations-vehicules    0    1
```

Le Consumer est arrêté, mais RabbitMQ conserve le message.

### Réactiver le Consumer

Supprimer CONSOMMATEUR_ACTIF: "0" du docker-compose.yml.

Puis :

```bash
docker compose up -d --force-recreate vehicules
```

Vérifier RabbitMQ :

```bash
docker compose exec rabbitmq \
  rabbitmqctl list_queues name consumers messages_ready
```

Résultat attendu :

```text
reservations-vehicules    1    0
```

Vérifier la réservation :

```bash
docker compose exec db-vehicules \
  psql -U app -d vehicules \
  -c "SELECT location_id, statut FROM reservations_vehicules WHERE location_id = 7;"
```

Résultat attendu après traitement :

```text
7 | CANCELLED
```

Ce test utilise une compensation manuelle sur la location 7. Il faut également synchroniser son statut dans locations pour garder la cohérence métier.

## 6. Vérification des logs

```bash
docker compose logs paiement --tail=20
docker compose logs vehicules --tail=20
docker compose logs locations --tail=20
```

Les logs du paiement ont confirmé :

```text
Paiement location 8 (total=750.0) : ACCEPTÉ
Paiement location 9 (total=1500.0) : REFUSÉ
```

## 7. Conclusion

Dans ce TP, j'ai compris le fonctionnement d'une Saga.

Chaque microservice possède sa propre base de données et communique avec les autres grâce à RabbitMQ.

Si le paiement échoue, une compensation est envoyée pour libérer la voiture réservée.

RabbitMQ permet également de conserver les messages pendant l'arrêt d'un Consumer et de les traiter après son redémarrage.
