from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app.database import REPORTS_DIR, get_connection, initialize_database
from app.pdf import render_pdf
from app.reporting import get_report_data

app = FastAPI(title="PDF Report Generator", version="1.0.0")


class GenerateReportRequest(BaseModel):
    force: bool = False


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@app.on_event("startup")
def startup() -> None:
    initialize_database()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/reports")
def create_report(payload: GenerateReportRequest | None = None):
    force = payload.force if payload else False
    connection = get_connection()
    report_id = str(uuid.uuid4())
    destination = REPORTS_DIR / f"{report_id}.pdf"
    try:
        # Acquire the SQLite write reservation before checking today's report.
        # This makes the check + create critical section safe from duplicate POSTs.
        connection.execute("BEGIN IMMEDIATE")
        today = _utc_now().date().isoformat()
        if not force:
            existing = connection.execute(
                "SELECT id, path, created_at FROM reports WHERE date(created_at) = date(?) ORDER BY created_at LIMIT 1",
                (today,),
            ).fetchone()
            if existing:
                existing_path = Path(existing["path"])
                if existing_path.is_file():
                    connection.commit()
                    return JSONResponse(
                        status_code=200,
                        content={
                            "id": existing["id"],
                            "file": f"/reports/{existing['id']}/file",
                            "created_at": existing["created_at"],
                            "reused": True,
                        },
                    )
                # A missing artifact should not permanently block regeneration.
                connection.execute("DELETE FROM reports WHERE id = ?", (existing["id"],))

        data = get_report_data()
        render_pdf(data, report_id)
        created_at = _utc_now().isoformat(timespec="seconds")
        connection.execute(
            "INSERT INTO reports (id, path, created_at) VALUES (?, ?, ?)",
            (report_id, str(destination), created_at),
        )
        connection.commit()
        return JSONResponse(
            status_code=201,
            content={
                "id": report_id,
                "file": f"/reports/{report_id}/file",
                "created_at": created_at,
                "reused": False,
            },
        )
    except Exception:
        connection.rollback()
        if destination.exists():
            destination.unlink()
        raise
    finally:
        connection.close()


@app.get("/reports")
def list_reports() -> dict:
    connection = get_connection()
    try:
        rows = connection.execute(
            "SELECT id, path, created_at FROM reports ORDER BY created_at DESC"
        ).fetchall()
        return {"reports": [
            {"id": row["id"], "file": f"/reports/{row['id']}/file",
             "created_at": row["created_at"]}
            for row in rows
        ]}
    finally:
        connection.close()


@app.get("/reports/{report_id}")
def get_report(report_id: str) -> dict:
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT id, path, created_at FROM reports WHERE id = ?", (report_id,)
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": row["id"],
        "file": f"/reports/{row['id']}/file",
        "created_at": row["created_at"],
    }


@app.get("/reports/{report_id}/file")
def download_report(report_id: str):
    connection = get_connection()
    try:
        row = connection.execute(
            "SELECT path FROM reports WHERE id = ?", (report_id,)
        ).fetchone()
    finally:
        connection.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Report not found")
    path = Path(row["path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report file not found")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=f"sales-report-{report_id}.pdf",
    )
