# Observation and time

Use `event.date` (YYYY-MM-DD), `event.time` (HH:MM or HH:MM:SS) and `event.place`. The clock is local to the observation site. Supply both `latitude` and `longitude` in decimal degrees or omit both for a place search. Positive values mean north and east. A manual `timezone` such as `Europe/London` overrides the coordinate lookup.

When a local hour occurs twice, ask which UTC offset applies. Set `event.fold` to 0 for the earlier instant or 1 for the later instant, or use the matching quoted `event.utc_offset` such as "+01:00". A skipped time needs a corrected observation. Do not silently shift it.

The zenith is at the centre, north up and east left. The projection uses Skyfield, JPL ephemerides and the Hipparcos catalogue down to magnitude 6.5. Stars geometrically above the horizon are included even in daylight. Weather, terrain and light pollution are outside the model. Accuracy of historical civil time depends on available time zone data.

The first run caches star, ephemeris and constellation data. Automatic ephemeris selection covers years 1550–2650 subject to the data file's exact bounds. Dates outside the smaller DE440s range need a larger download. See [sources and licence terms](../THIRD_PARTY_NOTICES.md).

## Data mirrors

Studio and the file generator check local files first. No network request is needed for a verified file. For a missing or damaged file the app probes the candidates in parallel, independently per dataset. Requests contain only public file paths, never the observation or project. There is no location detection.

Each probe requests at most 128 KiB and checks the prefix against a fixed SHA-256. The ranking estimates full transfer time from first-byte latency and sample throughput. It favors HTTPS within 10% of the HTTP estimate. Probes have a six-second selection window. Hosts without a valid sample are tried last because some do not support range requests. On download failure or a full-file hash mismatch, the next source is tried. After verification the successful source moves to the front of the ranking saved beside the file in `.mirrors.json`. Rankings expire 24 hours after probing. Expiry alone never triggers a download.

Set `TPSM_MIRROR=cn` in the process environment to bypass automatic selection and use the fixed order on the right. Unset it to restore automatic selection.

| File | Automatic candidates | Fixed mainland preference |
| --- | --- | --- |
| DE440s | JPL SSD, NAIF | NAIF → JPL SSD |
| Hipparcos | CDS, Harvard VizieR, Beijing China-VO | Beijing China-VO → CDS → Harvard VizieR |
| Western constellations | GitHub Raw, jsDelivr, JSDMirror | JSDMirror → jsDelivr → GitHub Raw |

Both DE440s hosts are overseas. China-VO uses unencrypted HTTP for the public catalogue. All three files are checked against pinned SHA-256 values before use. Invalid downloads trigger fallback and cannot replace the cache. This setting does not change the larger DE440 download, explicit ephemeris paths, package installation or geocoding.

To work offline, render a modern map once while connected. Reuse the same system account or copy the verified `skyfield` and `stellarium` cache subdirectories to the destination machine. The cache is under `~/Library/Caches/time-place-star-map` on macOS, `%LOCALAPPDATA%/time-place-star-map` on Windows and `$XDG_CACHE_HOME/time-place-star-map` (normally `~/.cache/time-place-star-map`) on Linux. Supply coordinates and a time zone to avoid geocoding.
