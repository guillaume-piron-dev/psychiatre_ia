"""Dossier médical : consultations et traitements, dans une base SQLite locale."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import List, Optional


class Dossier:
    def __init__(self, chemin: str):
        self.chemin = str(chemin)
        if self.chemin != ":memory:":
            Path(self.chemin).parent.mkdir(parents=True, exist_ok=True)
        self._verrou = threading.Lock()
        self._cx = sqlite3.connect(self.chemin, check_same_thread=False)
        self._cx.execute("""CREATE TABLE IF NOT EXISTS consultations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, modele TEXT, fournisseur TEXT,
            score REAL, nb_troubles INTEGER, contenu TEXT)""")
        self._cx.execute("""CREATE TABLE IF NOT EXISTS traitements (
            id INTEGER PRIMARY KEY AUTOINCREMENT, consultation_id INTEGER REFERENCES consultations(id),
            date TEXT, medicaments TEXT, contenu TEXT)""")
        self._cx.commit()

    def ajouter_consultation(self, c: dict) -> int:
        with self._verrou:
            cur = self._cx.execute(
                "INSERT INTO consultations (date, modele, fournisseur, score, nb_troubles, contenu) VALUES (?,?,?,?,?,?)",
                (c["date"], c["modele"], c["fournisseur"], c["score_global"], len(c["diagnostic"]),
                 json.dumps(c, ensure_ascii=False)))
            self._cx.commit()
            return cur.lastrowid

    def ajouter_traitement(self, consultation_id: int, t: dict) -> int:
        with self._verrou:
            cur = self._cx.execute(
                "INSERT INTO traitements (consultation_id, date, medicaments, contenu) VALUES (?,?,?,?)",
                (consultation_id, t["date"], ", ".join(t["ordonnance"]["medicaments"]),
                 json.dumps(t, ensure_ascii=False)))
            self._cx.commit()
            return cur.lastrowid

    def consultation(self, cid: int) -> Optional[dict]:
        with self._verrou:
            row = self._cx.execute("SELECT id, contenu FROM consultations WHERE id=?", (cid,)).fetchone()
            if not row:
                return None
            c = json.loads(row[1])
            c["id"] = row[0]
            c["traitements"] = [dict(json.loads(t[1]), id=t[0]) for t in self._cx.execute(
                "SELECT id, contenu FROM traitements WHERE consultation_id=? ORDER BY id", (cid,))]
            return c

    def toutes(self) -> List[dict]:
        """Consultations complètes, traitements compris, de la plus ancienne à la plus récente."""
        with self._verrou:
            ids = [r[0] for r in self._cx.execute("SELECT id FROM consultations ORDER BY id")]
        return [c for c in (self.consultation(i) for i in ids) if c]

    def exporter_jsonl(self) -> str:
        """Une consultation par ligne (JSON Lines), pour pandas, jq ou un tableur."""
        return "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in self.toutes())

    def fermer(self) -> None:
        with self._verrou:
            self._cx.close()

    def liste(self) -> List[dict]:
        with self._verrou:
            rows = self._cx.execute(
                "SELECT c.id, c.date, c.modele, c.fournisseur, c.score, c.nb_troubles, "
                "(SELECT COUNT(*) FROM traitements t WHERE t.consultation_id=c.id) "
                "FROM consultations c ORDER BY c.id DESC").fetchall()
        return [{"id": r[0], "date": r[1], "modele": r[2], "fournisseur": r[3], "score": r[4],
                 "nb_troubles": r[5], "nb_traitements": r[6]} for r in rows]
