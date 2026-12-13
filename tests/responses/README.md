# Recorded Vigicrues responses

Real responses from [Vigicrues](https://www.vigicrues.gouv.fr), recorded so that tests can run the
integration without calling the service; file names as in
[vigicrues-client](https://github.com/mcartoixa/vigicrues-client). Files are stored exactly as
received, quirks included (git treats them as binary to keep their bytes: see `.gitattributes`).
The service redirected (HTTP 302) the requests to `station.json` (to
`/services/station.json/index.php`); the status and content type are those of the final response.

Vigicrues content is published under the
[Etalab Open Licence 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

| File | Request | Status | Content type | Recorded on |
|---|---|---|---|---|
| `station_E540031001.json` | `/services/station.json?CdStationHydro=E540031001` | 200 | `application/json` | 2026-12-13 12:11 UTC |
