import httpx
import pybreaker

from tenacity import retry, stop_after_attempt, wait_exponential


VEHICULES_URL = "http://vehicules:8000"

breaker = pybreaker.CircuitBreaker(
    fail_max=5,
    reset_timeout=30,
)

@retry(
    stop=stop_after_attempt(2),
    wait=wait_exponential(multiplier=0.2, max=1),
    reraise=True,
)
async def _appel(client, url):
    reponse = await client.get(url)

    if reponse.status_code != 404:
        reponse.raise_for_status()

    return reponse


async def get_vehicule(vehicule_id: int) -> dict | None:
    async with httpx.AsyncClient(
        base_url=VEHICULES_URL,
        timeout=httpx.Timeout(5.0),
    ) as client:

        with breaker.calling():
            reponse = await _appel(
                client,
                f"/vehicules/{vehicule_id}",
            )

        if reponse.status_code == 404:
            return None

        return reponse.json()