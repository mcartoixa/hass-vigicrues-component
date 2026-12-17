# Recorded Vigicrues responses

Real responses from [Vigicrues](https://www.vigicrues.gouv.fr), recorded so that tests can run the
integration without calling the service; file names as in
[vigicrues-client](https://github.com/mcartoixa/vigicrues-client), whose recordings are copied here
but the ones recorded on 2026-12-13 (see the table). Files are stored exactly as
received, quirks included (git treats them as binary to keep their bytes, LF in all of them but
`station_unknown.html`: see `.gitattributes`). The service redirected (HTTP 302) the requests to `StaEntVigiCru.json` (to
`/services/StaEntVigiCru.json`), `observations.json` and `station.json` (to
`/services/<name>.json/index.php`), and the requests to `TronEntVigiCru.json` recorded on 2026-12-13;
the status and content type are those of the final response. `maintenance.html` is the home page of
the degraded site served during the maintenance of 2026-12-17: the service redirected (HTTP 302) all
the requests under `/services/` and `/bulletin_local/` to it.

Exception: the `_trimmed` files keep only the first 2 and the last 3 of the observations received,
byte for byte, the rest of the body being unchanged: `observations_E540031001_Q_trimmed.json`
(20,806 observations, 1.27 MB), `observations_E541000401_trimmed.json` (4,065),
`observations_E550572001_trimmed.json` (2,603) and `observations_U234503001_trimmed.json` (2,598).

Vigicrues content is published under the
[Etalab Open Licence 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/).

| File | Request | Status | Content type | Recorded on |
|---|---|---|---|---|
| `bulletin_local_18.html` | `/bulletin_local/18` | 200 | `text/html; charset=UTF-8` | 2026-11-22 08:49 UTC |
| `bulletin_local_25.html` | `/bulletin_local/25` | 200 | `text/html; charset=UTF-8` | 2026-11-22 08:49 UTC |
| `bulletin_local_29.html` | `/bulletin_local/29` | 200 | `text/html; charset=UTF-8` | 2026-11-22 08:49 UTC |
| `maintenance.html` | `/` | 200 | `text/html` | 2026-12-17 17:30 UTC |
| `observations_E540031001.json` | `/services/observations.json?CdStationHydro=E540031001&GrdSerie=H&FormatDate=iso` | 200 | `application/json` | 2026-12-13 13:33 UTC |
| `observations_E540031001_Q_trimmed.json` | `/services/observations.json?CdStationHydro=E540031001&GrdSerie=Q&FormatDate=iso` | 200 | `application/json` | 2026-11-21 19:06 UTC |
| `observations_E541000401_trimmed.json` | `/services/observations.json?CdStationHydro=E541000401&GrdSerie=H&FormatDate=iso` | 200 | `application/json` | 2026-12-13 19:36 UTC |
| `observations_E550572001_trimmed.json` | `/services/observations.json?CdStationHydro=E550572001&GrdSerie=H&FormatDate=iso` | 200 | `application/json` | 2026-12-13 19:36 UTC |
| `observations_O262002001.json` | `/services/observations.json?CdStationHydro=O262002001&FormatDate=iso` | 200 | `application/json` | 2026-11-21 18:55 UTC |
| `observations_O262002001_Q.json` | `/services/observations.json?CdStationHydro=O262002001&GrdSerie=Q&FormatDate=iso` | 200 | `application/json` | 2026-11-21 19:06 UTC |
| `observations_U234503001_trimmed.json` | `/services/observations.json?CdStationHydro=U234503001&GrdSerie=H&FormatDate=iso` | 200 | `application/json` | 2026-12-13 19:36 UTC |
| `observations_unknown.json` | `/services/observations.json?CdStationHydro=X000000000` | 200 | `application/json` | 2026-11-21 18:27 UTC |
| `StaEntVigiCru_E540031001.json` | `/services/v1.1/StaEntVigiCru.json?CdEntVigiCru=E540031001&TypEntVigiCru=7` | 200 | `application/json;charset=UTF-8` | 2026-11-21 19:11 UTC |
| `StaEntVigiCru_unknown.json` | `/services/v1.1/StaEntVigiCru.json?CdEntVigiCru=X000000000&TypEntVigiCru=7` | 200 | `application/json;charset=UTF-8` | 2026-11-21 18:27 UTC |
| `station_E540031001.json` | `/services/station.json?CdStationHydro=E540031001` | 200 | `application/json` | 2026-12-13 12:11 UTC |
| `station_E541000401.json` | `/services/station.json?CdStationHydro=E541000401` | 200 | `application/json` | 2026-11-21 19:11 UTC |
| `station_E550572001.json` | `/services/station.json?CdStationHydro=E550572001` | 200 | `application/json` | 2026-12-13 19:33 UTC |
| `station_invalid.json` | `/services/station.json?CdStationHydro=E54003100` | 200 | `application/json` | 2026-11-22 07:33 UTC |
| `station_O262002001.json` | `/services/station.json?CdStationHydro=O262002001` | 200 | `application/json` | 2026-12-13 19:33 UTC |
| `station_U234503001.json` | `/services/station.json?CdStationHydro=U234503001` | 200 | `application/json` | 2026-12-13 19:33 UTC |
| `station_unknown.html` | `/services/station.json?CdStationHydro=X000000000` | 500 | `text/html` | 2026-11-21 18:27 UTC |
| `TronEntVigiCru_AP16.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=AP16&TypEntVigiCru=8` | 200 | `application/json;charset=UTF-8` | 2026-11-21 18:31 UTC |
| `TronEntVigiCru_MP18.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=MP18&TypEntVigiCru=8` | 200 | `application/json;charset=UTF-8` | 2026-11-22 09:14 UTC |
| `TronEntVigiCru_RS18.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=RS18&TypEntVigiCru=8` | 200 | `application/json;charset=UTF-8` | 2026-12-13 19:33 UTC |
| `TronEntVigiCru_territory_18.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=18&TypEntVigiCru=5` | 200 | `application/json;charset=UTF-8` | 2026-12-13 19:33 UTC |
| `TronEntVigiCru_territory_25.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=25&TypEntVigiCru=5` | 200 | `application/json;charset=UTF-8` | 2026-11-22 07:03 UTC |
| `TronEntVigiCru_territory_29.json` | `/services/v1.1/TronEntVigiCru.json?CdEntVigiCru=29&TypEntVigiCru=5` | 200 | `application/json;charset=UTF-8` | 2026-12-13 19:33 UTC |
