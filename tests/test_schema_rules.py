"""Schema rules: every migration, applied to an empty database, yields well-made tables.

From the skill's references/design.md (schema defaults). A failure names the table,
the column where there is one, the reason, and the rule to quote in an exemption.
Set the three constants for the project; everything else is checked as it stands.
"""

import re
import sqlite3
from pathlib import Path

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
# True for a product with more than one customer: every table then needs tenant_id.
MULTI_TENANT = False
# The only way round a rule: ("table" or "table.column", rule) -> the reason, which
# the reviewer reads. Rules: strict, snake_case, primary_key, timestamps, money,
# tenant, fk_index. A link table needs none: its key may be its foreign keys, led
# by tenant_id where there is more than one customer. An entry that excuses nothing fails, so the list can't go stale.
EXEMPT: dict[tuple[str, str], str] = {}

MONEY = {"amount", "price", "total", "cost", "fee", "balance"}
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")


def build(migrations: Path) -> tuple[sqlite3.Connection, list[str]]:
    """Apply every .sql file in name order; a file that fails is reported by name."""
    db = sqlite3.connect(":memory:")
    db.execute("PRAGMA foreign_keys = ON")
    for sql in sorted(migrations.glob("*.sql")):
        try:
            db.executescript(sql.read_text())
        except sqlite3.Error as error:
            return db, [f"{sql.name}: the migration fails: {error}"]
    return db, []


def is_money(column: str) -> bool:
    """A money word as a whole part of the name; the currency beside it is not money."""
    return bool(MONEY & set(column.split("_"))) and not column.endswith("currency")


def index_starts(db: sqlite3.Connection, table: str) -> set[tuple[str, ...]]:
    """The leading one and two columns of every whole-table index."""
    starts = set()
    for (index,) in db.execute(
        "SELECT name FROM pragma_index_list(?) WHERE partial = 0", (table,)
    ):
        columns = tuple(
            name
            for (name,) in db.execute(
                "SELECT name FROM pragma_index_info(?) ORDER BY seqno", (index,)
            )
        )
        starts.add(columns[:1])
        starts.add(columns[:2])
    return starts


Column = tuple[str, bool, bool]  # type, not null, part of the primary key
Problem = tuple[str, str, str]  # table or table.column, rule, reason


def columns_of(db: sqlite3.Connection, table: str) -> dict[str, Column]:
    """Every column by name, generated ones included."""
    return {
        name: (kind.upper(), bool(notnull), bool(pk))
        for _, name, kind, notnull, _, pk, hidden in db.execute(
            "SELECT * FROM pragma_table_xinfo(?)", (table,)
        )
        if hidden != 1
    }


def foreign_keys(db: sqlite3.Connection, table: str) -> list[list[str]]:
    """Each foreign key's columns, in order."""
    keys: dict[int, list[str]] = {}
    for key, column in db.execute(
        'SELECT id, "from" FROM pragma_foreign_key_list(?) ORDER BY id, seq', (table,)
    ):
        keys.setdefault(key, []).append(column)
    return list(keys.values())


def is_link_table(
    key: list[str], pointing_out: list[list[str]], multi_tenant: bool
) -> bool:
    """A link table joins two or more things: its key is their foreign keys, no id.

    With more than one customer the tenant may lead the key without being a foreign
    key itself; where it is one, it counts like any other.
    """
    tenant_only_scopes = multi_tenant and ["tenant_id"] not in pointing_out
    joined = [name for name in key if not (tenant_only_scopes and name == "tenant_id")]
    used = [columns for columns in pointing_out if set(columns) & set(joined)]
    covered = {column for columns in used for column in columns}
    return len(joined) >= 2 and len(used) >= 2 and set(joined) <= covered


def key_problems(
    table: str,
    cols: dict[str, Column],
    pointing_out: list[list[str]],
    multi_tenant: bool,
) -> list[Problem]:
    key = [name for name, col in cols.items() if col[2]]
    if is_link_table(key, pointing_out, multi_tenant):
        return []
    if key == ["id"] and cols["id"][0] == "TEXT":
        return []
    return [(table, "primary_key", "primary key must be one TEXT column named id")]


def table_wide_problems(
    table: str, strict: int, cols: dict[str, Column], multi_tenant: bool
) -> list[Problem]:
    found = []
    if not SNAKE.match(table):
        found.append((table, "snake_case", "name is not snake_case"))
    if not strict:
        found.append((table, "strict", "not a STRICT table, so types aren't enforced"))
    for stamp in ("created_at", "updated_at"):
        if stamp not in cols or not cols[stamp][1]:
            found.append((table, "timestamps", f"missing NOT NULL {stamp}"))
    if multi_tenant and ("tenant_id" not in cols or not cols["tenant_id"][1]):
        found.append((table, "tenant", "missing NOT NULL tenant_id"))
    return found


def column_problems(table: str, cols: dict[str, Column]) -> list[Problem]:
    found = []
    for name, (kind, _, _) in cols.items():
        if not SNAKE.match(name):
            found.append((f"{table}.{name}", "snake_case", "name is not snake_case"))
        if is_money(name) and kind not in ("INTEGER", "INT"):
            found.append(
                (f"{table}.{name}", "money", "money must be INTEGER minor units")
            )
    return found


def index_problems(
    table: str,
    pointing_out: list[list[str]],
    starts: set[tuple[str, ...]],
    multi_tenant: bool,
) -> list[Problem]:
    """A foreign key of several columns needs an index starting with its first two."""
    found = []
    for columns in pointing_out:
        wanted: set[tuple[str, ...]] = {tuple(columns[:2])}
        if multi_tenant:
            # The design method puts tenant_id first in every secondary index.
            wanted.add(("tenant_id", columns[0]))
        if not wanted & starts:
            reason = "foreign key has no index starting with it"
            found.append((f"{table}.{columns[0]}", "fk_index", reason))
    return found


def table_problems(
    db: sqlite3.Connection, table: str, strict: int, multi_tenant: bool
) -> list[Problem]:
    """One table's problems, rule by rule, in a fixed order."""
    cols = columns_of(db, table)
    pointing_out = foreign_keys(db, table)
    wide = table_wide_problems(table, strict, cols, multi_tenant)
    # Name and strictness first, then the key, then the rest, as before the split.
    head = [p for p in wide if p[1] in ("snake_case", "strict")]
    tail = [p for p in wide if p[1] not in ("snake_case", "strict")]
    return [
        *head,
        *key_problems(table, cols, pointing_out, multi_tenant),
        *tail,
        *column_problems(table, cols),
        *index_problems(table, pointing_out, index_starts(db, table), multi_tenant),
    ]


def problems(
    migrations: Path, *, multi_tenant: bool, exempt: dict[tuple[str, str], str]
) -> list[str]:
    """Every broken rule, as "table[.column]: reason (rule: name)".

    No folder at that path means nothing is stored, and passes: check the path.
    """
    if not migrations.is_dir():
        return []
    db, found = build(migrations)
    try:
        if found:
            return found
        tables = db.execute(
            "SELECT name, strict FROM pragma_table_list "
            "WHERE schema = 'main' AND type = 'table' "
            "AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\'"
        ).fetchall()
        if not tables:
            return [f"{migrations.name}/: the migrations create no tables"]
        unused = set(exempt)
        for table, strict in tables:
            for where, rule, reason in table_problems(db, table, strict, multi_tenant):
                if (where, rule) in exempt:
                    unused.discard((where, rule))
                else:
                    found.append(f"{where}: {reason} (rule: {rule})")
    finally:
        db.close()
    for where, rule in sorted(exempt):
        if not exempt[(where, rule)].strip():
            found.append(f"{where}, {rule}: an exemption needs a reason")
        elif (where, rule) in unused:
            found.append(f"{where}, {rule}: this exemption excuses nothing; remove it")
    return found


def test_schema_follows_the_design_defaults() -> None:
    found = problems(MIGRATIONS, multi_tenant=MULTI_TENANT, exempt=EXEMPT)
    # Every problem on its own line: pytest shortens a long list.
    assert not found, "\n".join(found)
