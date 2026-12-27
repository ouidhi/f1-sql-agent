# F1 Data Dictionary

Read by the agent on every question. Joins between tables come from the schema graph, not this file.

## About F1
- Formula 1 is the top class of single-seater motor racing, run by the FIA. The World Championship began in 1950.
- A season is a series of Grands Prix (about 20–24 in recent years). Each team (constructor) builds its car and usually enters two drivers.
- A weekend has practice, qualifying (sets the starting grid; fastest = pole position) and the race. Some weekends since 2021 add a sprint: a short Saturday race worth fewer points.
- Qualifying since 2006 is a knockout in three sessions: Q1, Q2, Q3.
- Two championships: Drivers' (since 1950) and Constructors' (since 1958).
- Race points, top 10: 2010–2024: 25-18-15-12-10-8-6-4-2-1 (2019–2024: +1 for fastest lap if in the top 10). 2003–2009: 10-8-6-5-4-3-2-1. 1991–2002: 10-6-4-3-2-1. Earlier eras used other systems, and sometimes only a driver's best results counted.
- Sprint points: 2021: 3-2-1. 2022–2024: 8-7-6-5-4-3-2-1.
- The data covers 1950 to the end of 2024. Nothing for 2025 or later.

## Glossary
team = constructor. season = races.year. round = race number in the season (last round = finale).
win = results.position = 1. podium = results.position <= 3. DNF = results.position IS NULL.
pole = qualifying.position = 1 (before 1994: results.grid = 1).
places gained = results.grid - results.position, only where grid > 0 and position IS NOT NULL.
fastest lap = results.rank = 1 (from 2004).
champion = position = 1 in driver_standings / constructor_standings at the last round of that year.
last round of a season: join races r, then add
  AND r.round = (SELECT MAX(r2.round) FROM races r2 WHERE r2.year = r.year)

## Tables

### races: one row per Grand Prix, 1950–2024
columns: raceId, year, round, circuitId, name, date, time, url, fp1_date, fp1_time, fp2_date, fp2_time, fp3_date, fp3_time, quali_date, quali_time, sprint_date, sprint_time
notes: name repeats every year (e.g. 'British Grand Prix'), so filter by year too. time is the start in UTC, from 2005. Session dates/times from 2021; sprint_date is set only on sprint weekends.

### results: one row per driver per Grand Prix (main race only)
columns: resultId, raceId, driverId, constructorId, number, grid, position, positionText, positionOrder, points, laps, time, milliseconds, fastestLap, rank, fastestLapTime, fastestLapSpeed, statusId
notes: grid 0 = pit-lane start; exclude it for places gained. position is NULL if not classified (DNF/DSQ); use positionOrder to rank everyone. positionText codes: R retired, D disqualified, E excluded, W withdrawn, F failed to qualify, N not classified. points include the fastest-lap point (2019–2024) but not sprint points. For a season's points total use driver_standings, not SUM(points). 1950–1978 has a few drivers with two rows in one race (shared cars): count races with COUNT(DISTINCT raceId). time is text (winner's total, others '+gap'); use milliseconds for math. Fastest-lap columns from 2004; rank = 1 is the race's fastest lap. Margins and gaps must be positive: subtract the winner's milliseconds from the other driver's.

### sprint_results: one row per driver per sprint, 2021–2024
columns: resultId, raceId, driverId, constructorId, number, grid, position, positionText, positionOrder, points, laps, time, milliseconds, fastestLap, fastestLapTime, statusId
notes: same meaning as results. resultId is unrelated to results.resultId.

### qualifying: one row per driver per race, 1994–2024
columns: qualifyId, raceId, driverId, constructorId, number, position, q1, q2, q3
notes: position 1 = pole; the actual start can differ (penalties), see results.grid. q1/q2/q3 are lap times as text ('1:26.572'). q2 from 2005, q3 from 2006; NULL if knocked out earlier. Before 2005 q1 is the single qualifying time.

### driver_standings: Drivers' Championship after each race, 1950–2024
columns: driverStandingsId, raceId, driverId, points, position, positionText, wins
notes: running season totals up to that race (including sprint points). For final standings use the row at the last round of the year. Never SUM these rows.

### constructor_standings: Constructors' Championship after each race, 1958–2024
columns: constructorStandingsId, raceId, constructorId, points, position, positionText, wins
notes: running season totals, like driver_standings. Use the last round of the year; never SUM.

### constructor_results: one row per team per race, 1958–2024
columns: constructorResultsId, raceId, constructorId, points, status
notes: points from that race only. status 'D' = disqualified, otherwise NULL.

### drivers: one row per driver
columns: driverId, driverRef, number, code, forename, surname, dob, nationality, url
notes: surnames repeat (Schumacher, Verstappen); match forename too. number and code are NULL for most older drivers. driverRef is a lowercase key with no fixed format (e.g. 'hamilton', 'max_verstappen'), so filter on forename and surname instead.

### constructors: one row per team
columns: constructorId, constructorRef, name, nationality, url
notes: renamed teams are separate rows (e.g. 'Toro Rosso', 'AlphaTauri', 'RB F1 Team').

### circuits: one row per circuit
columns: circuitId, circuitRef, name, location, country, lat, lng, alt, url

### lap_times: one row per driver per lap, 1996–2024
columns: raceId, driverId, lap, position, time, milliseconds
notes: about 590,000 rows; always filter by race. time is text; use milliseconds for math.

### pit_stops: one row per stop, 2011–2024
columns: raceId, driverId, stop, lap, time, duration, milliseconds
notes: time is the time of day, not the stop length. duration is text and sometimes minutes ('6:50.005'); use milliseconds for math.

### seasons: one row per year, 1950–2024
columns: year, url

### status: how a driver's race ended (139 values)
columns: statusId, status
notes: 'Finished' and '+N Laps' = classified finishers; anything else (e.g. 'Engine', 'Accident') = retirement.
