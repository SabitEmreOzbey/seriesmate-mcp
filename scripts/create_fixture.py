"""Maintainer utility. Generates synthetic users and original illustrative synopsis text."""

import json
from pathlib import Path

# Film/episode lengths and counts are illustrative fixtures, not authoritative metadata.
ROWS = [
    ("Arrival", "movie", 2016, 116, "drama,science-fiction", "mindful,hopeful", 0, 0),
    ("Knives Out", "movie", 2019, 130, "comedy,mystery", "puzzle,tense", 0, 0),
    ("Coherence", "movie", 2013, 89, "science-fiction,thriller", "puzzle,tense", 0, 0),
    ("The Grand Budapest Hotel", "movie", 2014, 99, "comedy,adventure", "light,comfort", 0, 0),
    ("Paddington 2", "movie", 2017, 103, "comedy,family", "family,hopeful,comfort", 0, 0),
    ("Inside Out", "movie", 2015, 95, "animation,family", "family,hopeful", 0, 0),
    ("The Iron Giant", "movie", 1999, 86, "animation,family", "family,hopeful", 0, 0),
    ("My Neighbor Totoro", "movie", 1988, 86, "animation,family", "family,comfort", 0, 0),
    ("Before Sunrise", "movie", 1995, 101, "drama,romance", "mindful,melancholy", 0, 0),
    ("Past Lives", "movie", 2023, 106, "drama,romance", "mindful,melancholy", 0, 0),
    ("Aftersun", "movie", 2022, 102, "drama", "melancholy", 0, 0),
    ("Little Miss Sunshine", "movie", 2006, 101, "comedy,drama", "hopeful,light", 0, 0),
    ("Chef", "movie", 2014, 114, "comedy,drama", "comfort,hopeful", 0, 0),
    (
        "The Secret Life of Walter Mitty",
        "movie",
        2013,
        114,
        "adventure,comedy",
        "hopeful,light",
        0,
        0,
    ),
    ("The Truman Show", "movie", 1998, 103, "comedy,drama", "puzzle,hopeful", 0, 0),
    ("Moon", "movie", 2009, 97, "science-fiction,drama", "puzzle,melancholy", 0, 0),
    ("Source Code", "movie", 2011, 93, "science-fiction,thriller", "puzzle,tense", 0, 0),
    ("Searching", "movie", 2018, 102, "thriller,mystery", "puzzle,tense", 0, 0),
    ("Run Lola Run", "movie", 1998, 81, "thriller,crime", "tense", 0, 0),
    ("The Guilty", "movie", 2018, 85, "thriller,crime", "tense,puzzle", 0, 0),
    ("Brooklyn Nine-Nine", "series", 2013, 22, "comedy,crime", "light,comfort", 8, 153),
    ("The Good Place", "series", 2016, 22, "comedy,fantasy", "light,hopeful,puzzle", 4, 53),
    ("Ted Lasso", "series", 2020, 30, "comedy,drama", "comfort,hopeful", 3, 34),
    ("Detectorists", "series", 2014, 30, "comedy,drama", "comfort,light", 3, 19),
    ("Derry Girls", "series", 2018, 24, "comedy", "light", 3, 19),
    ("Modern Family", "series", 2009, 22, "comedy,family", "light,comfort", 11, 250),
    ("Avatar: The Last Airbender", "series", 2005, 23, "animation,family", "family,hopeful", 3, 61),
    ("Bluey", "series", 2018, 7, "animation,family", "family,comfort", 3, 154),
    ("Gravity Falls", "series", 2012, 22, "animation,family,mystery", "family,puzzle", 2, 40),
    ("Hilda", "series", 2018, 24, "animation,family", "family,comfort", 3, 34),
    ("Severance", "series", 2022, 50, "science-fiction,thriller", "puzzle,tense", 2, 19),
    ("Dark", "series", 2017, 50, "science-fiction,mystery", "puzzle,tense", 3, 26),
    ("Black Mirror", "series", 2011, 50, "science-fiction,thriller", "puzzle,tense", 6, 27),
    ("The Twilight Zone", "series", 1959, 25, "science-fiction,mystery", "puzzle,tense", 5, 156),
    ("Inside No. 9", "series", 2014, 30, "comedy,thriller", "puzzle,tense", 9, 55),
    ("The Bear", "series", 2022, 30, "drama,comedy", "tense,hopeful", 3, 28),
    ("Fleabag", "series", 2016, 27, "comedy,drama", "melancholy", 2, 12),
    ("After Life", "series", 2019, 30, "comedy,drama", "melancholy,hopeful", 3, 18),
    ("Over the Garden Wall", "series", 2014, 11, "animation,fantasy", "melancholy,puzzle", 1, 10),
    ("Scavengers Reign", "series", 2023, 25, "animation,science-fiction", "mindful,tense", 1, 12),
]


def quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def main():
    sql = [
        "PRAGMA foreign_keys=ON;",
        "CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);",
        "INSERT INTO metadata VALUES ('schema_version', '1');",
        "CREATE TABLE titles (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL "
        "CHECK(kind IN ('series','movie')), year INTEGER NOT NULL, runtime INTEGER, "
        "genres TEXT NOT NULL, summary TEXT NOT NULL, tags TEXT NOT NULL, "
        "seasons INTEGER, episodes INTEGER);",
        "CREATE TABLE collection (user_id TEXT NOT NULL, title_id TEXT NOT NULL "
        "REFERENCES titles(id), status TEXT NOT NULL CHECK(status IN "
        "('watching','completed','watchlist')), rating REAL CHECK(rating BETWEEN 0 AND 10), "
        "PRIMARY KEY(user_id,title_id));",
    ]
    for i, (name, kind, year, runtime, genres, tags, seasons, episodes) in enumerate(ROWS, 1):
        summary = (
            f"Illustrative demo entry for {name}. "
            f"Genre: {genres.replace(',', ', ')}. "
            "Use tags and runtime to explore recommendations; verify factual metadata elsewhere."
        )
        values = [
            f"seed:{i:03}",
            name,
            kind,
            year,
            runtime,
            json.dumps(genres.split(",")),
            summary,
            json.dumps(tags.split(",")),
            seasons or None,
            episodes or None,
        ]
        sql.append(
            "INSERT INTO titles VALUES ("
            + ",".join(
                "NULL" if x is None else str(x) if isinstance(x, int) else quote(x) for x in values
            )
            + ");"
        )
    for user, title, status, rating in [
        ("u_demo_1", "seed:001", "completed", 9),
        ("u_demo_1", "seed:021", "watching", 8),
        ("u_demo_1", "seed:031", "watchlist", None),
        ("u_demo_2", "seed:006", "completed", 8),
        ("u_demo_2", "seed:032", "watching", 9),
        ("u_demo_2", "seed:010", "watchlist", None),
    ]:
        sql.append(
            f"INSERT INTO collection VALUES ({quote(user)}, {quote(title)}, "
            f"{quote(status)}, {'NULL' if rating is None else rating});"
        )
    (Path(__file__).resolve().parents[1] / "fixtures/seed.sql").write_text(
        "-- Generated synthetic demo. No production data. See scripts/create_fixture.py.\n"
        + "\n".join(sql)
        + "\n"
    )


if __name__ == "__main__":
    main()
