"""Create the project database and least-privilege local application user."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import mysql.connector

ROOT = Path(__file__).resolve().parents[1]


def read_secret(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").rstrip("\r\n")


def statements(path: Path) -> list[str]:
    # Project DDL contains no stored procedures, so semicolon splitting is safe.
    return [part.strip() for part in path.read_text(encoding="utf-8").split(";") if part.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--admin-password-file", required=True)
    parser.add_argument("--app-password-file", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=3306, type=int)
    parser.add_argument("--database", default="nhs_productivity")
    parser.add_argument("--app-user", default="nhs_productivity_app")
    args = parser.parse_args()

    connection = mysql.connector.connect(
        host=args.host,
        port=args.port,
        user=os.getenv("MYSQL_ADMIN_USER", "root"),
        password=read_secret(args.admin_password_file),
        autocommit=True,
    )
    cursor = connection.cursor()
    try:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{args.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        app_password = read_secret(args.app_password_file)
        for host in ("localhost", "127.0.0.1"):
            cursor.execute(
                f"CREATE USER IF NOT EXISTS '{args.app_user}'@'{host}' IDENTIFIED BY %s",
                (app_password,),
            )
            cursor.execute(
                f"ALTER USER '{args.app_user}'@'{host}' IDENTIFIED BY %s",
                (app_password,),
            )
            cursor.execute(f"REVOKE ALL PRIVILEGES, GRANT OPTION FROM '{args.app_user}'@'{host}'")
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE ON `{args.database}`.* TO '{args.app_user}'@'{host}'")
        cursor.execute(f"USE `{args.database}`")
        for statement in statements(ROOT / "sql" / "01_schema.sql"):
            try:
                cursor.execute(statement)
            except mysql.connector.Error as exc:
                if exc.errno != 1061:  # named indexes already exist on repeat setup
                    raise
        for statement in statements(ROOT / "sql" / "02_views.sql"):
            cursor.execute(statement)
    finally:
        cursor.close()
        connection.close()

    print(f"Created/updated schema in {args.database}; application account: {args.app_user}")
    print("Credential values were read from private files and were not written to the repository.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
