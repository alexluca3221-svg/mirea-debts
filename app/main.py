import os
from pathlib import Path
from typing import Any

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="РСБО-01-24 — База долгов")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def get_connection() -> psycopg.Connection[dict[str, Any]]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("Не задана переменная окружения DATABASE_URL")
    return psycopg.connect(database_url, row_factory=dict_row)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/summary")
def get_summary() -> JSONResponse:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM students) AS students_cnt,
                    (SELECT COUNT(*) FROM courses) AS courses_cnt,
                    (SELECT COUNT(*) FROM student_access) AS access_cnt,
                    (SELECT COUNT(*) FROM student_access WHERE debt_status = 'open') AS open_debts_cnt
                """
            )
            kpi = cur.fetchone() or {}

            cur.execute(
                """
                SELECT
                    group_code,
                    student_id,
                    full_name,
                    is_active,
                    tracked_courses,
                    open_debts,
                    cleared_debts,
                    last_synced_at
                FROM v_student_debt_summary
                ORDER BY open_debts DESC, full_name
                """
            )
            students = cur.fetchall()

    return JSONResponse({"kpi": kpi, "students": students}, default=str)


@app.get("/api/students/{student_id}/courses")
def get_student_courses(student_id: str) -> JSONResponse:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    s.student_id,
                    s.full_name,
                    s.is_active,
                    sg.code AS group_code
                FROM students s
                JOIN study_groups sg ON sg.group_id = s.group_id
                WHERE s.student_id = %s
                """,
                (student_id,),
            )
            student = cur.fetchone()
            if not student:
                raise HTTPException(status_code=404, detail="Студент не найден")

            cur.execute(
                """
                SELECT
                    sem.label AS semester_label,
                    c.title AS course_title,
                    sa.access_status,
                    sa.debt_status,
                    sa.updated_at
                FROM student_access sa
                JOIN courses c ON c.course_id = sa.course_id
                JOIN semesters sem ON sem.semester_id = c.semester_id
                WHERE sa.student_id = %s
                ORDER BY sem.seq_num, c.title
                """,
                (student_id,),
            )
            courses = cur.fetchall()

    return JSONResponse({"student": student, "courses": courses}, default=str)


@app.get("/api/queries")
def list_queries() -> list[dict[str, str]]:
    from app.queries import QUERIES

    return [{"id": qid, "title": item["title"]} for qid, item in QUERIES.items()]


@app.get("/api/queries/{query_id}")
def run_query(query_id: str) -> JSONResponse:
    from app.queries import QUERIES

    item = QUERIES.get(query_id)
    if not item:
        raise HTTPException(status_code=404, detail="Запрос не найден")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(item["sql"])
            rows = cur.fetchall()

    return JSONResponse({"id": query_id, "title": item["title"], "rows": rows}, default=str)
