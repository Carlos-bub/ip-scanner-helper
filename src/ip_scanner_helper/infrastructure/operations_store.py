"""Manual watchlists, separate from expiring scan history and personal sessions."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from ip_scanner_helper.domain.operations import environment_key, remote_address
from ip_scanner_helper.domain.recognition import CATEGORIES, device_label

APPLICATION_ID = 0x4953484F


class OperationsStore:
    def __init__(self, path):
        self.path = Path(path)

    def _connect(self):
        if self.path.exists() and self.path.stat().st_size > 32 * 1024 * 1024:
            raise ValueError("Banco de favoritos acima do limite; arquivo preservado.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=.2)
        try:
            connection.execute("BEGIN IMMEDIATE")
            app_id = connection.execute("PRAGMA application_id").fetchone()[0]
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if (app_id, version) == (0, 0) and not tables:
                with connection:
                    connection.execute("CREATE TABLE favorites (environment TEXT NOT NULL, ip TEXT NOT NULL, label TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(environment, ip))")
                    connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
                    connection.execute("PRAGMA user_version=1")
            elif (app_id, version) != (APPLICATION_ID, 1):
                raise ValueError("Banco de favoritos não reconhecido; arquivo preservado.")
            # Optional label index; existing favorite keys remain authoritative.
            connection.execute("CREATE TABLE IF NOT EXISTS environments (id TEXT PRIMARY KEY, label TEXT NOT NULL)")
            connection.execute("CREATE TABLE IF NOT EXISTS archived_environments (id TEXT PRIMARY KEY, label TEXT NOT NULL)")
            connection.execute("CREATE TABLE IF NOT EXISTS device_labels (environment TEXT NOT NULL, ip TEXT NOT NULL, name TEXT NOT NULL, category TEXT NOT NULL, mac TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(environment, ip))")
            connection.commit()
            return connection
        except BaseException:
            connection.close()
            raise

    def list_favorites(self, environment):
        key = environment_key(environment)
        if not self.path.exists():
            return []
        connection = self._connect()
        try:
            rows = connection.execute("SELECT ip, label, created_at FROM favorites WHERE environment=? ORDER BY ip LIMIT 4097", (key,)).fetchall()
            if len(rows) > 4096:
                raise ValueError("Banco de favoritos contém registros acima do limite.")
            return [{"ip": remote_address(ip), "nome": label, "created_at": created} for ip, label, created in rows]
        finally:
            connection.close()

    def list_environments(self):
        if not self.path.exists():
            return []
        connection = self._connect()
        try:
            return [row[0] for row in connection.execute("SELECT label FROM environments WHERE id NOT IN "
                                                       "(SELECT id FROM archived_environments) ORDER BY label LIMIT 16384")]
        finally:
            connection.close()

    def toggle_favorite(self, environment, ip, label):
        key, ip = environment_key(environment), remote_address(ip)
        if not isinstance(label, str) or len(label) > 253 or any(ord(c) < 32 for c in label):
            raise ValueError("Nome do favorito inválido.")
        connection = self._connect()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                if connection.execute("SELECT 1 FROM favorites WHERE environment=? AND ip=?", (key, ip)).fetchone():
                    connection.execute("DELETE FROM favorites WHERE environment=? AND ip=?", (key, ip))
                    if (not connection.execute("SELECT 1 FROM favorites WHERE environment=? LIMIT 1", (key,)).fetchone()
                            and not connection.execute("SELECT 1 FROM device_labels WHERE environment=? LIMIT 1", (key,)).fetchone()):
                        connection.execute("DELETE FROM environments WHERE id=?", (key,))
                else:
                    if connection.execute("SELECT count(*) FROM favorites").fetchone()[0] >= 16384 or connection.execute("SELECT count(*) FROM favorites WHERE environment=?", (key,)).fetchone()[0] >= 4096:
                        raise ValueError("Limite de favoritos atingido.")
                    connection.execute("INSERT INTO favorites VALUES(?, ?, ?, ?)", (key, ip, label, datetime.now(timezone.utc).isoformat()))
                    connection.execute("INSERT OR REPLACE INTO environments VALUES(?, ?)", (key, environment.strip()))
        finally:
            connection.close()
        return self.list_favorites(environment)

    def list_device_labels(self, environment):
        key = environment_key(environment)
        if not self.path.exists():
            return []
        connection = self._connect()
        try:
            return self._device_labels(connection, key)
        finally:
            connection.close()

    @staticmethod
    def _device_labels(connection, key):
        rows = connection.execute("SELECT ip,name,category,mac,updated_at FROM device_labels WHERE environment=? LIMIT 4097", (key,)).fetchall()
        if len(rows) > 4096:
            raise ValueError("Limite de identificações por ambiente excedido.")
        return [dict(device_label(ip, name, category, mac), updated_at=stamp) for ip, name, category, mac, stamp in rows]

    def save_device_label(self, environment, ip, name, category, mac=""):
        key = environment_key(environment)
        label = device_label(ip, name, category, mac)
        connection = self._connect()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                if not label["name"] and not label["category"]:
                    connection.execute("DELETE FROM device_labels WHERE environment=? AND ip=?", (key, label["ip"]))
                    if (not connection.execute("SELECT 1 FROM favorites WHERE environment=? LIMIT 1", (key,)).fetchone()
                            and not connection.execute("SELECT 1 FROM device_labels WHERE environment=? LIMIT 1", (key,)).fetchone()):
                        connection.execute("DELETE FROM environments WHERE id=?", (key,))
                else:
                    exists = connection.execute("SELECT 1 FROM device_labels WHERE environment=? AND ip=?", (key, label["ip"])).fetchone()
                    if not exists and (connection.execute("SELECT count(*) FROM device_labels").fetchone()[0] >= 16384
                                       or connection.execute("SELECT count(*) FROM device_labels WHERE environment=?", (key,)).fetchone()[0] >= 4096):
                        raise ValueError("Limite de identificações atingido.")
                    connection.execute("INSERT INTO device_labels VALUES(?,?,?,?,?,?) ON CONFLICT(environment,ip) DO UPDATE SET name=excluded.name,category=excluded.category,mac=excluded.mac,updated_at=excluded.updated_at",
                                       (key, label["ip"], label["name"], label["category"], label["mac"], datetime.now(timezone.utc).isoformat()))
                    connection.execute("INSERT OR REPLACE INTO environments VALUES(?,?)", (key, environment.strip()))
        finally:
            connection.close()
        return self.list_device_labels(environment)

    def set_device_categories(self, environment, updates, category):
        key = environment_key(environment)
        if category not in CATEGORIES or not isinstance(updates, list) or not 1 <= len(updates) <= 4096:
            raise ValueError("Categoria ou quantidade de equipamentos inválida.")
        safe = [dict(device_label(row["ip"], "", category, row["mac"]), expected=row["expected"]) for row in updates]
        if len({row["ip"] for row in safe}) != len(safe):
            raise ValueError("Equipamentos repetidos no lote.")
        connection = self._connect()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                existing = {ip: dict(name=name, category=kind, mac=mac, updated_at=stamp)
                            for ip, name, kind, mac, stamp in connection.execute(
                                "SELECT ip,name,category,mac,updated_at FROM device_labels WHERE environment=?", (key,))}
                for row in safe:
                    if existing.get(row["ip"]) != row["expected"]:
                        raise ValueError("O cadastro mudou. Atualize as identificações e revise o lote.")
                    old_mac = (row["expected"] or {}).get("mac", "")
                    if old_mac and old_mac != row["mac"]:
                        raise ValueError("O MAC cadastrado não corresponde ao equipamento revisado.")
                additions = sum(row["ip"] not in existing for row in safe) if category else 0
                if len(existing) + additions > 4096 or connection.execute("SELECT count(*) FROM device_labels").fetchone()[0] + additions > 16384:
                    raise ValueError("Limite de identificações atingido.")
                stamp = datetime.now(timezone.utc).isoformat()
                for row in safe:
                    name = (existing.get(row["ip"]) or {}).get("name", "")
                    if not category and not name:
                        connection.execute("DELETE FROM device_labels WHERE environment=? AND ip=?", (key, row["ip"]))
                    else:
                        connection.execute("INSERT INTO device_labels VALUES(?,?,?,?,?,?) ON CONFLICT(environment,ip) "
                            "DO UPDATE SET category=excluded.category,mac=excluded.mac,updated_at=excluded.updated_at",
                            (key, row["ip"], name, category, row["mac"], stamp))
                if connection.execute("SELECT 1 FROM device_labels WHERE environment=? LIMIT 1", (key,)).fetchone() or connection.execute(
                        "SELECT 1 FROM favorites WHERE environment=? LIMIT 1", (key,)).fetchone():
                    connection.execute("INSERT OR REPLACE INTO environments VALUES(?,?)", (key, environment.strip()))
                else:
                    connection.execute("DELETE FROM environments WHERE id=?", (key,))
                result = self._device_labels(connection, key)
        finally:
            connection.close()
        return result
