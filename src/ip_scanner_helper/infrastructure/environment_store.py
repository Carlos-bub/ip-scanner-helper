"""Environment lifecycle with coordinated SQLite locks and atomic deletion."""

from contextlib import closing, contextmanager
from hashlib import sha256
import json
import os
import shutil
import sqlite3
import time
from uuid import uuid4

from ip_scanner_helper.domain.history import validate_environment_id
from ip_scanner_helper.infrastructure.history_store import HistoryStoreError, HistoryBusyError


class SqliteEnvironmentStore:
    def __init__(self, history, operations):
        self.history, self.operations = history, operations

    @contextmanager
    def _connection(self, *, exclusive=False):
        with self.history._guard():
            # Initialize/validate both owners before attaching. Their normal
            # writers use the same files and SQLite locking protocol.
            validation = self.operations._connect()
            validation.close()
            connection = self.history._current()
            try:
                connection.execute("ATTACH DATABASE ? AS operations", (str(self.operations.path.resolve()),))
                if exclusive:
                    for database in ("main", "operations"):
                        mode = connection.execute(f"PRAGMA {database}.journal_mode").fetchone()[0]
                        if mode.lower() not in ("delete", "truncate", "persist"):
                            raise HistoryStoreError("Feche outras instâncias e use bancos com diário de rollback.")
                        connection.execute(f"PRAGMA {database}.locking_mode=EXCLUSIVE")
                    connection.execute("BEGIN EXCLUSIVE")
                    connection.commit()
                else:
                    connection.execute("BEGIN")
                self.history._validate(connection, full=True)
                yield connection
            finally:
                connection.close()

    def _catalog(self, connection):
        rows = {}

        def entry(identifier, label=None):
            validate_environment_id(identifier)
            row = rows.setdefault(identifier, dict(id=identifier, label=identifier, archived=False,
                sessionCount=0, reservationCount=0, favoriteCount=0, labelCount=0, runningCount=0))
            if label:
                row["label"] = label
            return row

        for identifier, label in connection.execute("SELECT id,label FROM operations.environments"):
            entry(identifier, label)
        for identifier, started, raw in connection.execute("SELECT id,started_at,snapshot FROM sessions"):
            snapshot = self.history._snapshot(raw, identifier, started)
            context = snapshot["network_context"]
            if context["environment_reusable"]:
                row = entry(context["environment_id"], context["environment_label"])
                row["sessionCount"] += 1
                row["runningCount"] += snapshot["status"] == "running"
        for table, column, field in (("reservations", "environment_id", "reservationCount"),
                                     ("operations.favorites", "environment", "favoriteCount"),
                                     ("operations.device_labels", "environment", "labelCount")):
            for identifier, count in connection.execute(f"SELECT {column},count(*) FROM {table} GROUP BY {column}"):
                entry(identifier)[field] = count
        for identifier, label in connection.execute("SELECT id,label FROM operations.archived_environments"):
            entry(identifier, label)["archived"] = True
        return sorted(rows.values(), key=lambda row: (row["archived"], row["label"].casefold(), row["id"]))

    def list_environments(self):
        with self._connection() as connection:
            return self._catalog(connection)

    def set_archived(self, identifier, archived):
        validate_environment_id(identifier)
        if not isinstance(archived, bool):
            raise ValueError("Estado de arquivamento inválido.")
        with self._connection(exclusive=True) as connection:
            row = next((row for row in self._catalog(connection) if row["id"] == identifier), None)
            if row is None:
                raise HistoryStoreError("Ambiente não encontrado. Atualize a lista.")
            with self.history._transaction(connection):
                if archived:
                    connection.execute("INSERT OR REPLACE INTO operations.archived_environments VALUES(?,?)", (identifier, row["label"]))
                else:
                    connection.execute("DELETE FROM operations.archived_environments WHERE id=?", (identifier,))
                    connection.execute("INSERT OR REPLACE INTO operations.environments VALUES(?,?)", (identifier, row["label"]))

    def _plan(self, connection, identifier):
        validate_environment_id(identifier)
        row = next((row for row in self._catalog(connection) if row["id"] == identifier), None)
        if row is None:
            raise HistoryStoreError("Ambiente não encontrado. Atualize a lista.")
        manifest = dict(environment=row, sessions=[], reservations=[], favorites=[], labels=[], index=[], archive=[])
        ids = []
        for session_id, started, raw in connection.execute("SELECT id,started_at,snapshot FROM sessions ORDER BY id"):
            value = self.history._snapshot(raw, session_id, started)
            context = value["network_context"]
            if context["environment_reusable"] and context["environment_id"] == identifier:
                ids.append(session_id)
                manifest["sessions"].append((session_id, started, raw))
        for key, table, column in (("reservations", "reservations", "environment_id"),
                                   ("favorites", "operations.favorites", "environment"),
                                   ("labels", "operations.device_labels", "environment"),
                                   ("index", "operations.environments", "id"),
                                   ("archive", "operations.archived_environments", "id")):
            manifest[key] = sorted(connection.execute(f"SELECT * FROM {table} WHERE {column}=?", (identifier,)).fetchall())
        revision = sha256(json.dumps(manifest, ensure_ascii=True, sort_keys=True).encode()).hexdigest()
        return dict(row, revision=revision, sessionIds=ids)

    def deletion_preview(self, identifier):
        with self._connection() as connection:
            plan = self._plan(connection, identifier)
            plan.pop("sessionIds")
            return plan

    def _backups(self, connection):
        size = self.history.path.stat().st_size + self.operations.path.stat().st_size
        if shutil.disk_usage(self.history.path.parent).free < size * 3 + 1024 * 1024:
            raise HistoryStoreError("Não há espaço suficiente para os backups da exclusão.")
        folder = self.history.path.parent / ("pre-environment-delete-" + uuid4().hex)
        folder.mkdir()
        self.history._backup_locked(connection, folder / "inventory.sqlite")
        destination = folder / "operations.sqlite"
        deadline = time.monotonic() + 10

        def progress(status, remaining, total):
            if time.monotonic() >= deadline:
                raise HistoryBusyError("O backup de favoritos não terminou a tempo.")

        with closing(sqlite3.connect(destination)) as output:
            connection.backup(output, name="operations", pages=128, progress=progress, sleep=.025)
            if output.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise HistoryStoreError("O backup de favoritos não passou na validação.")
        with destination.open("r+b") as handle:
            os.fsync(handle.fileno())
        return str(folder)

    def delete_environment(self, identifier, revision):
        if not isinstance(revision, str) or len(revision) != 64:
            raise ValueError("Revise a prévia antes de excluir o ambiente.")
        with self._connection(exclusive=True) as connection:
            plan = self._plan(connection, identifier)
            if plan["revision"] != revision:
                raise HistoryStoreError("Os dados mudaram. Atualize a prévia antes de excluir.")
            if plan["runningCount"]:
                raise HistoryBusyError("O ambiente possui coletas sem encerramento registrado.")
            backup = self._backups(connection)
            # A rollback-journal super-journal covers both attached disk databases.
            with self.history._transaction(connection):
                connection.executemany("DELETE FROM sessions WHERE id=?", ((value,) for value in plan["sessionIds"]))
                connection.execute("DELETE FROM reservations WHERE environment_id=?", (identifier,))
                for table in ("favorites", "device_labels"):
                    connection.execute(f"DELETE FROM operations.{table} WHERE environment=?", (identifier,))
                for table in ("environments", "archived_environments"):
                    connection.execute(f"DELETE FROM operations.{table} WHERE id=?", (identifier,))
            return dict(id=identifier, backup=backup)
