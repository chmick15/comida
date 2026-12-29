import sqlite3
from typing import Protocol


class ProviderUnavailable(RuntimeError):
    pass


class DataProvider(Protocol):
    def prices_for_food(self, food_id: int) -> list[dict]:
        ...

    def catalog(self) -> list[dict]:
        ...


class LocalDataProvider:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def prices_for_food(self, food_id: int) -> list[dict]:
        rows = self.connection.execute(
            "SELECT * FROM prices WHERE food_id = ? ORDER BY consulted_on DESC, id DESC", (food_id,)
        ).fetchall()
        return [dict(row) for row in rows]

    def catalog(self) -> list[dict]:
        rows = self.connection.execute("SELECT * FROM prices ORDER BY consulted_on DESC, id DESC").fetchall()
        return [dict(row) for row in rows]


class MercadonaDataProvider(LocalDataProvider):
    def synchronize(self, postal_code: str | None = None) -> dict:
        raise ProviderUnavailable(
            "Aucune source Mercadona en direct n’est autorisée. Les prix locaux sourcés restent utilisables ; "
            "une synchronisation nécessite une API officielle ou une autorisation écrite."
        )
