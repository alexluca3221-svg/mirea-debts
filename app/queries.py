QUERIES: dict[str, dict[str, str]] = {
    "summary_view": {
        "title": "Сводка по долгам студентов (VIEW)",
        "sql": """
            SELECT *
            FROM v_student_debt_summary
            ORDER BY open_debts DESC, full_name
        """,
    },
    "top_debtors": {
        "title": "Топ студентов по открытым долгам",
        "sql": """
            SELECT
                full_name,
                open_debts,
                cleared_debts,
                DENSE_RANK() OVER (ORDER BY open_debts DESC) AS debt_rank
            FROM v_student_debt_summary
            ORDER BY debt_rank, full_name
        """,
    },
    "active_vs_inactive": {
        "title": "Статус активности и долги",
        "sql": """
            SELECT
                is_active,
                COUNT(*) AS students_cnt,
                COALESCE(SUM(open_debts), 0) AS total_open_debts,
                COALESCE(SUM(cleared_debts), 0) AS total_cleared_debts
            FROM v_student_debt_summary
            GROUP BY is_active
            ORDER BY is_active DESC
        """,
    },
    "courses_debt_ranking": {
        "title": "Рейтинг курсов по открытым долгам",
        "sql": """
            SELECT
                sem.label AS semester_label,
                c.title AS course_title,
                COUNT(*) FILTER (WHERE sa.debt_status = 'open') AS open_debts,
                COUNT(*) FILTER (WHERE sa.debt_status = 'cleared') AS cleared_debts,
                DENSE_RANK() OVER (
                    ORDER BY COUNT(*) FILTER (WHERE sa.debt_status = 'open') DESC, c.title
                ) AS debt_rank
            FROM courses c
            JOIN semesters sem ON sem.semester_id = c.semester_id
            LEFT JOIN student_access sa ON sa.course_id = c.course_id
            GROUP BY sem.seq_num, sem.label, c.course_id, c.title
            ORDER BY debt_rank, sem.seq_num, c.title
        """,
    },
    "semester_debt_totals": {
        "title": "Долги по семестрам и накопительный итог",
        "sql": """
            WITH sem_stats AS (
                SELECT
                    sem.seq_num,
                    sem.label AS semester_label,
                    COUNT(*) FILTER (WHERE sa.debt_status = 'open') AS open_debts
                FROM semesters sem
                LEFT JOIN courses c ON c.semester_id = sem.semester_id
                LEFT JOIN student_access sa ON sa.course_id = c.course_id
                GROUP BY sem.seq_num, sem.label
            )
            SELECT
                semester_label,
                open_debts,
                SUM(open_debts) OVER (ORDER BY seq_num) AS cumulative_open_debts
            FROM sem_stats
            ORDER BY seq_num
        """,
    },
}
