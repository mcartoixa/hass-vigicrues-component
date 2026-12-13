# Recorded Vigicrues responses

Real responses from [Vigicrues](https://www.vigicrues.gouv.fr), recorded so that tests can run the
integration without calling the service; file names as in
[vigicrues-client](https://github.com/mcartoixa/vigicrues-client), whose recordings are copied here
but `observations_E540031001.json` and `station_E540031001.json`. Files are stored exactly as
received, quirks included (git treats them as binary to keep their bytes, LF in all of them but
`station_unknown.html`: see `.gitattributes`). The service redirected (HTTP 302) the requests to `StaEntVigiCru.json` (to
`/services/StaEntVigiCru.json`), `observations.json` and `station.json` (to
`/services/<name>.json/index.php`); the status and content type are those of the final response.

Exception: `observations_E540031001_Q_trimmed.json` keeps only the first 2 and the last 3 of the
20,806 observations received (1.27 MB), byte for byte, the rest of the body being unchanged.

Vigicrues content is published under the
[Etalab Open Licence 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

| File | Request | Status | Content type | Recorded on |
|---|---|---|---|---|
| `observations_E540031001_Q_trimmed.json` | `/services/observations.json?CdStationHydro=E540031001&GrdSerie=Q&FormatDate=iso` | 200 | `application/json` | 2026-11-21 19:06 UTC |
| `observations_E540031001.json` | `/services/observations.json?CdStationHydro=E540031001&GrdSerie=H&FormatDate=iso` | 200 | `application/json` | 2026-12-13 13:33 UTC |
| `observations_O262002001_Q.json` | `/services/observations.json?CdStationHydro=O262002001&GrdSerie=Q&FormatDate=iso` | 200 | `application/json` | 2026-11-21 19:06 UTC |
| `observations_O262002001.json` | `/services/observations.json?CdStationHydro=O262002001&FormatDate=iso` | 200 | `application/json` | 2026-11-21 18:55 UTC |
| `observations_unknown.json` | `/services/observations.json?CdStationHydro=X000000000` | 200 | `application/json` | 2026-11-21 18:27 UTC |
| `StaEntVigiCru_E540031001.json` | `/services/v1.1/StaEntVigiCru.json?CdEntVigiCru=E540031001&TypEntVigiCru=7` | 200 | `application/json;charset=UTF-8` | 2026-11-21 19:11 UTC |
| `StaEntVigiCru_unknown.json` | `/services/v1.1/StaEntVigiCru.json?CdEntVigiCru=X000000000&TypEntVigiCru=7` | 200 | `application/json;charset=UTF-8` | 2026-11-21 18:27 UTC |
| `station_E540031001.json` | `/services/station.json?CdStationHydro=E540031001` | 200 | `application/json` | 2026-12-13 12:11 UTC |
| `station_invalid.json` | `/services/station.json?CdStationHydro=E54003100` | 200 | `application/json` | 2026-11-22 07:33 UTC |
| `station_unknown.html` | `/services/station.json?CdStationHydro=X000000000` | 500 | `text/html` | 2026-11-21 18:27 UTC |
