# Résilience — TP5

Dans ce TP, le service `locations` communique avec le service `vehicules` pour vérifier le véhicule et récupérer son tarif.

## Test sans protection

J’ai arrêté le service `vehicules` avec :

```bash
docker compose stop vehicules
```

Quand j’ai essayé de créer une location, j’ai obtenu :

- Erreur `500`
- Temps : environ `0.083 s`

## Timeout et retries

J’ai ajouté :

- un timeout de `1 seconde`
- `2 tentatives`
- un petit délai entre les tentatives

Après cette modification, le service retourne :

- Erreur `503 Service Unavailable`
- Temps : environ `0.375 s`

Message retourné :

```json
{
  "detail": "Service vehicules momentanément indisponible"
}
```

## Circuit breaker

J’ai ajouté un circuit breaker avec :

- `5` erreurs maximum
- `30 secondes` avant de réessayer

Pendant le test, les premières requêtes prenaient environ `0.3 s`.

Après plusieurs erreurs, la dernière requête était plus rapide :

```text
0.066 s
```

Cela montre que le circuit breaker était ouvert et que le service `locations` n’essayait plus de contacter `vehicules`.

## Retour à la normale

J’ai redémarré le service :

```bash
docker compose start vehicules
```

Le service fonctionne de nouveau :

```json
{
  "status": "ok",
  "service": "vehicules"
}
```

Après le délai du circuit breaker, j’ai pu créer une nouvelle location.

Résultat :

- HTTP `201 Created`
- Tarif par jour : `250`
- Durée : `3 jours`
- Prix total : `750`

## Conclusion

Le timeout, les retries et le circuit breaker permettent au service `locations` de mieux gérer les problèmes du service `vehicules`.

Quand `vehicules` est indisponible, `locations` retourne maintenant une erreur `503` au lieu d’une erreur `500`.