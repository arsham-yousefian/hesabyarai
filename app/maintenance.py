"""Binary-safe PostgreSQL backups before schema upgrades.

Uses an installed pg_dump client, or the existing local Compose database container.
No backup path is silently replaced. A failed backup aborts the upgrade preflight.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.db.session import engine


def postgres_environment(url):
    config = os.environ.copy()
    config.update(
        PGHOST=url.host or "127.0.0.1",
        PGPORT=str(url.port or 5432),
        PGUSER=url.username or "",
        PGDATABASE=url.database or "",
        PGPASSWORD=url.password or "",
    )
    for key in ("sslmode", "sslrootcert", "sslcert", "sslkey", "connect_timeout"):
        if key in url.query:
            config["PG" + key.replace("_", "").upper()] = str(url.query[key])
    return config


def backup(destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / (
        "hesabyar-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + ".dump"
    )
    url = make_url(settings.database_url)
    env = postgres_environment(url)
    client = shutil.which("pg_dump")
    if client:
        command = [client, "--format=custom", "--no-password"]
    else:
        docker = shutil.which("docker")
        if not docker and os.name == "nt":
            candidate = (
                Path(os.environ.get("ProgramFiles", "C:/Program Files"))
                / "Docker/Docker/resources/bin/docker.exe"
            )
            if candidate.exists():
                docker = str(candidate)
        if not docker or url.host not in {"localhost", "127.0.0.1", "::1"}:
            raise RuntimeError(
                "Backup needs pg_dump on PATH, or the local Docker database. Install the PostgreSQL client for an external database."
            )
        port = subprocess.run(
            [docker, "compose", "-p", "hesabyarai-update", "port", "db", "5432"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if not port.endswith(":" + str(url.port or 5432)):
            raise RuntimeError(
                "The configured database does not match the Compose database port. Use pg_dump for this connection."
            )
        command = [
            docker,
            "compose",
            "-p",
            "hesabyarai-update",
            "exec",
            "-T",
            "-e",
            "PGPASSWORD",
            "db",
            "pg_dump",
            "-U",
            url.username or "hesabyar",
            "-d",
            url.database or "hesabyar",
            "--format=custom",
            "--no-password",
        ]
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            result = subprocess.run(
                command, stdout=output, stderr=subprocess.PIPE, env=env, check=False
            )
        if result.returncode or target.stat().st_size < 100:
            raise RuntimeError(
                "PostgreSQL backup failed. Check the connection and database permissions; migration was not started."
            )
        with target.open("rb") as stream:
            if stream.read(5) != b"PGDMP":
                raise RuntimeError("The backup is not a PostgreSQL custom archive.")
        checksum = hashlib.sha256(target.read_bytes()).hexdigest()
        checksum_path = target.with_suffix(target.suffix + ".sha256")
        checksum_path.write_text(f"{checksum}  {target.name}\n", encoding="ascii")
        os.chmod(checksum_path, 0o600)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target.resolve()


def preflight(destination: Path):
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    with engine.connect() as connection:
        exists = connection.scalar(
            text("SELECT to_regclass('public.alembic_version') IS NOT NULL")
        )
        version = (
            connection.scalar(text("SELECT version_num FROM alembic_version"))
            if exists
            else None
        )
    if version and version != head:
        target = backup(destination)
        print("Backup created before upgrade: " + str(target))
    else:
        print("Schema is current or this is a new database; no upgrade backup needed.")


def restore(archive: Path, target_database: str):
    """Restore a trusted archive into a separate, empty database on the same host."""
    client = shutil.which("pg_restore")
    if not client:
        raise RuntimeError("Restore requires a compatible pg_restore on PATH.")
    source = make_url(settings.database_url)
    if (
        not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", target_database)
        or target_database == source.database
    ):
        raise RuntimeError("Choose a separate database name, not the live database.")
    with archive.open("rb") as stream:
        if stream.read(5) != b"PGDMP":
            raise RuntimeError("Expected a PostgreSQL custom archive.")
    target = source.set(database=target_database)
    target_engine = create_engine(target, connect_args={"connect_timeout": 5})
    try:
        with target_engine.connect() as connection:
            acquired = connection.scalar(
                text("SELECT pg_try_advisory_lock(8113920308)")
            )
            if not acquired:
                raise RuntimeError(
                    "A restore is already running on the target database."
                )
            has_objects = connection.scalar(
                text("""
                SELECT EXISTS (
                    SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname != 'information_schema'
                    AND c.relkind IN ('r','p','v','m','S','f')
                ) OR EXISTS (
                    SELECT 1 FROM pg_namespace
                    WHERE nspname NOT LIKE 'pg_%' AND nspname NOT IN ('information_schema', 'public')
                )
            """)
            )
            if has_objects:
                raise RuntimeError("The target database must be empty.")
            connection.commit()
            result = subprocess.run(
                [
                    client,
                    "--single-transaction",
                    "--no-owner",
                    "--no-privileges",
                    "--no-password",
                    "--dbname",
                    target_database,
                    str(archive.resolve()),
                ],
                env=postgres_environment(target),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=False,
            )
            if result.returncode:
                raise RuntimeError(
                    "Restore failed. Check archive and client/server compatibility."
                )
            return {
                "database": target_database,
                "schema": connection.scalar(
                    text("SELECT version_num FROM alembic_version")
                ),
                "journal_count": connection.scalar(
                    text("SELECT count(*) FROM journal_entries")
                ),
                "posted_debit": int(
                    connection.scalar(
                        text("""
                    SELECT coalesce(sum(l.debit), 0) FROM journal_lines l JOIN journal_entries j
                      ON (l.company_id, l.journal_entry_id) = (j.company_id, j.id)
                      WHERE j.status = 'posted'
                """)
                    )
                ),
                "posted_credit": int(
                    connection.scalar(
                        text("""
                    SELECT coalesce(sum(l.credit), 0) FROM journal_lines l JOIN journal_entries j
                      ON (l.company_id, l.journal_entry_id) = (j.company_id, j.id)
                      WHERE j.status = 'posted'
                """)
                    )
                ),
            }
    finally:
        target_engine.dispose()


def purge_expired_auth():
    from sqlalchemy import delete, func

    from app.models.identity import AuthRequestLimit, PasswordReset

    with engine.begin() as connection:
        connection.execute(
            delete(AuthRequestLimit).where(AuthRequestLimit.expires_at <= func.now())
        )
        connection.execute(
            delete(PasswordReset).where(PasswordReset.expires_at <= func.now())
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["backup", "preflight", "restore", "purge-expired-auth"]
    )
    parser.add_argument("--directory", type=Path, default=Path("backups"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--target-database")
    parser.add_argument("--keep", type=int, default=30, help="Keep newest N verified dumps when pruning")
    args = parser.parse_args()
    try:
        if args.command == "backup":
            print(backup(args.directory))
        elif args.command == "preflight":
            preflight(args.directory)
        elif args.command == "restore":
            if not args.archive or not args.target_database:
                parser.error("restore requires --archive and --target-database")
            import json

            if str(args.archive) == "-":
                with TemporaryDirectory(prefix="hesabyar-restore-") as directory:
                    local = Path(directory) / "archive.dump"
                    with local.open("wb") as stream:
                        shutil.copyfileobj(sys.stdin.buffer, stream)
                    result = restore(local, args.target_database)
            else:
                result = restore(args.archive, args.target_database)
            print(json.dumps(result))
        else:
            purge_expired_auth()
    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
