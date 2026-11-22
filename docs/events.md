
# TP6 — Événements RabbitMQ

## Projet : Location de véhicules

### 1. location.created

- Déclencheur : un client crée une location.
- Contenu : location_id, vehicule_id, total, email.
- Consommateur : notifications.
- Statut : implémenté et testé.

### 2. location.cancelled

- Déclencheur : un client annule une location.
- Contenu : location_id, email.
- Consommateur : notifications.
- Statut : proposé, non implémenté.

### 3. paiement.completed

- Déclencheur : le paiement d'une location est confirmé.
- Contenu : location_id, montant, email.
- Consommateurs : notifications, locations.
- Statut : proposé, non implémenté.

## Test réalisé

J'ai arrêté le service notifications et créé 3 locations.

Les locations ont été créées normalement.

Après le redémarrage de notifications, RabbitMQ a transmis les 3 messages en attente.

Résultat : les 3 notifications ont été traitées avec succès.

## Test d'idempotence

J'ai envoyé deux fois le même événement `location.created` avec le même `message_id`.

La première fois, la notification a été traitée normalement.

La deuxième fois, le service a affiché :

`message déjà traité : test-duplicate-001`

- http://localhost:15672/#/exchanges/%2F/events
- Routing key : location.created
-  Payload: {
            "message_id": "test-duplicate-001",
            "location_id": 4,
            "email": "client1@ensi.com",
            "total": 750
        }
```
microservices-template-notifications-1  | 2026-11-22 20:58:08,261 INFO notification envoyée : location 4 -> client1@ensi.com
microservices-template-notifications-1  | 2026-11-22 20:58:28,041 INFO message déjà traité : test-duplicate-001
```

Cela montre que le service Notifications ignore les messages déjà traités.

