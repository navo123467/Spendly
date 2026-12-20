import flask as fl
import calendar
import os
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation
from flask_sqlalchemy import SQLAlchemy
from flask import jsonify, request


app = fl.Flask(__name__)

DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "expenses.db")
DATABASE_URI = f"sqlite:///{DATABASE_PATH.replace(os.sep, '/')}"
BUDGET_DATABASE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "budgets.db")
MAX_BUDGET_AMOUNT = Decimal("9999999999.99")
MAX_BUDGET_CENTS = int(MAX_BUDGET_AMOUNT * 100)

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy()
db.init_app(app)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    description = db.Column(db.String(150), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    date = db.Column(db.Date, nullable=False)


def get_db():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def get_budget_db():
    connection = sqlite3.connect(BUDGET_DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                amount REAL NOT NULL,
                date TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def initialize_budget_database():
    with get_budget_db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS monthly_budgets (
                month TEXT PRIMARY KEY,
                amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


initialize_database()
initialize_budget_database()


def validate_expense_payload(expense, default_date=None):
    if not isinstance(expense, dict):
        raise ValueError("Invalid expense information")

    description = expense.get("description")
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 150:
        raise ValueError("Description must be between 1 and 150 characters")

    try:
        amount = Decimal(str(expense.get("amount")))
    except InvalidOperation as error:
        raise ValueError("Invalid amount") from error
    if not amount.is_finite() or amount <= 0 or amount > Decimal("9999999999.99"):
        raise ValueError("Amount must be greater than zero")
    try:
        rounded_amount = amount.quantize(Decimal("0.01"))
    except InvalidOperation as error:
        raise ValueError("Invalid amount") from error
    if amount != rounded_amount:
        raise ValueError("Amount can have at most two decimal places")

    expense_date = default_date if default_date is not None else expense.get("date")
    if not isinstance(expense_date, str):
        raise ValueError("Invalid expense date")
    try:
        parsed_date = date.fromisoformat(expense_date)
    except ValueError as error:
        raise ValueError("Invalid expense date") from error
    if parsed_date.isoformat() != expense_date:
        raise ValueError("Invalid expense date")

    return description.strip(), float(amount), expense_date


@app.route('/')
def home():
    today = date.today()
    current_month_key = today.strftime('%Y-%m')

    with get_db() as connection:
        total_expenses = connection.execute("""
            SELECT SUM(amount)
            FROM expenses
        """).fetchone()[0] or 0

        monthly_summaries = connection.execute("""
            SELECT strftime('%Y-%m', date) AS expense_month,
                   SUM(amount) AS total,
                   COUNT(*) AS transaction_count
            FROM expenses
            WHERE strftime('%Y-%m', date) IS NOT NULL
            GROUP BY strftime('%Y-%m', date)
            ORDER BY expense_month
        """).fetchall()
        monthly_summaries = [
            {
                'month': row['expense_month'],
                'amount': float(row['total']),
                'count': row['transaction_count'],
            }
            for row in monthly_summaries
        ]
        monthly_expenses = next(
            (row['amount'] for row in monthly_summaries if row['month'] == current_month_key),
            0
        )
        monthly_transaction_count = next(
            (row['count'] for row in monthly_summaries if row['month'] == current_month_key),
            0
        )

        recent_expenses = connection.execute("""
            SELECT description, amount, date
            FROM expenses
            ORDER BY date DESC, id DESC
            LIMIT 5
        """).fetchall()

        spending_by_date = connection.execute("""
            SELECT date(date) AS expense_date, SUM(amount) AS total
            FROM expenses
            GROUP BY date(date)
            ORDER BY date(date)
        """).fetchall()

    with get_budget_db() as connection:
        saved_budgets = connection.execute(
            """
            SELECT month, amount_cents
            FROM monthly_budgets
            ORDER BY month
            """
        ).fetchall()

    expense_amounts = {
        row["month"]: Decimal(str(row["amount"])).quantize(Decimal("0.01"))
        for row in monthly_summaries
    }
    monthly_savings = [
        {
            "month": row["month"],
            "saved": float(
                Decimal(row["amount_cents"]) / Decimal(100)
                - expense_amounts.get(row["month"], Decimal("0.00"))
            ),
        }
        for row in saved_budgets
    ]
    if not any(record["month"] == current_month_key for record in monthly_savings):
        monthly_savings.append({"month": current_month_key, "saved": None})
    monthly_savings.sort(key=lambda record: record["month"])
    current_savings = next(
        record["saved"]
        for record in monthly_savings
        if record["month"] == current_month_key
    )

    return fl.render_template(
        'home.html',
        total_expenses=total_expenses,
        monthly_expenses=monthly_expenses,
        monthly_transaction_count=monthly_transaction_count,
        monthly_summaries=monthly_summaries,
        recent_expenses=recent_expenses,
        spending_by_date=[
            {'date': row['expense_date'], 'amount': float(row['total'])}
            for row in spending_by_date
        ],
        current_month=today.strftime('%B %Y'),
        current_month_key=current_month_key,
        monthly_savings=monthly_savings,
        current_savings=current_savings,
    )

@app.route('/transactions')
def transactions():
    return fl.render_template('transactions.html')

saved_expenses = []

@app.route("/expenses", methods=["POST"])
def add_expenses():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid expense data"}), 400
    expenses = data.get("expenses", [])

    if not isinstance(expenses, list) or not expenses:
        return jsonify({"error": "At least one expense is required"}), 400

    try:
        validated_expenses = [validate_expense_payload(expense) for expense in expenses]
    except ValueError:
        return jsonify({"error": "Invalid expense data"}), 400

    with get_db() as connection:
        connection.executemany(
            """
            INSERT INTO expenses (description, amount, date)
            VALUES (?, ?, ?)
            """,
            validated_expenses,
        )

    return jsonify({
        "message": "Expenses saved",
        "count": len(expenses)
    }), 201

@app.route("/budget", methods=["GET", "POST"])
def budget():
    current_month = date.today().strftime("%Y-%m")
    selected_month = request.values.get("month", current_month)
    show_budget_form = request.values.get("show_form") == "1"
    editing_budget = request.values.get("edit") == "1"
    calendar_year = int(selected_month[:4]) if (
        isinstance(selected_month, str)
        and len(selected_month) == 7
        and selected_month[:4].isdigit()
    ) else date.today().year
    budget_amount = ""
    add_amount = ""
    message = None
    message_is_error = False
    status_code = 200

    try:
        if (
            not isinstance(selected_month, str)
            or len(selected_month) != 7
            or date.fromisoformat(f"{selected_month}-01").strftime("%Y-%m") != selected_month
        ):
            raise ValueError("Choose a valid month.")
    except ValueError:
        selected_month = current_month
        calendar_year = date.today().year
        message = "Choose a valid month."
        message_is_error = True
        status_code = 400

    raw_calendar_year = request.values.get("calendar_year")
    if raw_calendar_year is not None:
        try:
            requested_calendar_year = int(raw_calendar_year)
            if not 1 <= requested_calendar_year <= 9999:
                raise ValueError
        except ValueError:
            message = "Choose a valid calendar year."
            message_is_error = True
            status_code = 400
        else:
            calendar_year = requested_calendar_year

    if request.method == "POST" and status_code == 200:
        action = request.form.get("action", "save")
        raw_amount = request.form.get("add_amount" if action == "add" else "budget", "")
        try:
            if action not in {"save", "edit", "add"}:
                raise ValueError("Choose Save, Edit, or Add money.")
            amount = Decimal(raw_amount)
            if (
                not amount.is_finite()
                or amount < 0
                or amount > MAX_BUDGET_AMOUNT
                or (action == "add" and amount == 0)
            ):
                raise ValueError("Budget must be between 0 and 9999999999.99.")
            rounded_amount = amount.quantize(Decimal("0.01"))
            if amount != rounded_amount:
                raise ValueError("Budget can have at most two decimal places.")
            amount_cents = int(rounded_amount * 100)
        except (InvalidOperation, ValueError):
            if action == "add":
                add_amount = raw_amount
                message = "Enter an amount between 0.01 and 9999999999.99 with no more than two decimal places."
            else:
                budget_amount = raw_amount
                message = "Enter a valid budget amount with no more than two decimal places."
            message_is_error = True
            status_code = 400
        else:
            with get_budget_db() as connection:
                if action == "edit":
                    cursor = connection.execute(
                        """
                        UPDATE monthly_budgets
                        SET amount_cents = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE month = ?
                        """,
                        (amount_cents, selected_month),
                    )
                    if cursor.rowcount == 0:
                        budget_amount = raw_amount
                        message = "No budget is saved for this month yet. Use Save budget to create one."
                        message_is_error = True
                        status_code = 404
                    else:
                        message = "Budget updated."
                        editing_budget = False
                elif action == "add":
                    cursor = connection.execute(
                        """
                        INSERT INTO monthly_budgets (month, amount_cents)
                        VALUES (?, ?)
                        ON CONFLICT(month) DO UPDATE SET
                            amount_cents = monthly_budgets.amount_cents + excluded.amount_cents,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE monthly_budgets.amount_cents <= ?
                        """,
                        (selected_month, amount_cents, MAX_BUDGET_CENTS - amount_cents),
                    )
                    if cursor.rowcount == 0:
                        add_amount = raw_amount
                        message = "Adding this amount would exceed the maximum budget of 9999999999.99."
                        message_is_error = True
                        status_code = 400
                    else:
                        message = "Money added to the budget."
                else:
                    connection.execute(
                        """
                        INSERT INTO monthly_budgets (month, amount_cents)
                        VALUES (?, ?)
                        ON CONFLICT(month) DO UPDATE SET
                            amount_cents = excluded.amount_cents,
                            updated_at = CURRENT_TIMESTAMP
                        """,
                        (selected_month, amount_cents),
                    )
                    message = "Budget saved."

    with get_budget_db() as connection:
        selected_budget = connection.execute(
            "SELECT amount_cents FROM monthly_budgets WHERE month = ?",
            (selected_month,),
        ).fetchone()
        saved_budgets = connection.execute(
            "SELECT month, amount_cents FROM monthly_budgets ORDER BY month DESC"
        ).fetchall()

    budget_amounts = {
        row["month"]: f"{row['amount_cents'] // 100}.{row['amount_cents'] % 100:02d}"
        for row in saved_budgets
    }
    calendar_months = [
        {
            "key": f"{calendar_year:04d}-{month:02d}",
            "name": calendar.month_name[month],
            "amount": budget_amounts.get(f"{calendar_year:04d}-{month:02d}"),
        }
        for month in range(1, 13)
    ]

    preserve_budget_input = (
        request.method == "POST"
        and message_is_error
        and request.form.get("action") in {"save", "edit"}
    )
    if selected_budget is not None and not preserve_budget_input:
        cents = selected_budget["amount_cents"]
        budget_amount = f"{cents // 100}.{cents % 100:02d}"

    return fl.render_template(
        "budget.html",
        calendar_year=calendar_year,
        calendar_months=calendar_months,
        show_budget_form=show_budget_form,
        selected_budget_exists=selected_budget is not None,
        editing_budget=editing_budget and selected_budget is not None,
        selected_month=selected_month,
        budget_amount=budget_amount,
        add_amount=add_amount,
        budgets=[
            {
                "month": row["month"],
                "amount": budget_amounts[row["month"]],
            }
            for row in saved_budgets
        ],
        message=message,
        message_is_error=message_is_error,
    ), status_code

@app.route("/expenses/<int:expense_id>", methods=["PATCH"])
def update_expense(expense_id):
    data = request.get_json(silent=True)
    try:
        description, amount, expense_date = validate_expense_payload(data)
    except ValueError:
        return jsonify({"error": "Invalid expense data"}), 400

    with get_db() as connection:
        cursor = connection.execute(
            """
            UPDATE expenses
            SET description = ?, amount = ?, date = ?
            WHERE id = ?
            """,
            (description, amount, expense_date, expense_id),
        )
        if cursor.rowcount == 0:
            return jsonify({"error": "Expense not found"}), 404

    return jsonify({"message": "Expense updated"}), 200


@app.route("/expenses/date/<expense_date>", methods=["PUT"])
def save_expenses_for_date(expense_date):
    try:
        parsed_date = date.fromisoformat(expense_date)
    except ValueError:
        return jsonify({"error": "Invalid expense date"}), 400
    if parsed_date.isoformat() != expense_date:
        return jsonify({"error": "Invalid expense date"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("expenses"), list):
        return jsonify({"error": "Invalid expense data"}), 400

    try:
        validated_expenses = []
        submitted_ids = set()
        for expense in data["expenses"]:
            description, amount, item_date = validate_expense_payload(expense, expense_date)
            expense_id = expense.get("id")
            if expense_id is not None:
                if not isinstance(expense_id, int) or isinstance(expense_id, bool) or expense_id <= 0:
                    raise ValueError("Invalid expense ID")
                if expense_id in submitted_ids:
                    raise ValueError("Duplicate expense ID")
                submitted_ids.add(expense_id)
            validated_expenses.append({
                "id": expense_id,
                "description": description,
                "amount": amount,
                "date": item_date,
            })
    except ValueError:
        return jsonify({"error": "Invalid expense data"}), 400

    saved_expenses = []
    with get_db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing_ids = {
            row["id"]
            for row in connection.execute(
                "SELECT id FROM expenses WHERE date = ?",
                (expense_date,),
            ).fetchall()
        }
        if not submitted_ids.issubset(existing_ids):
            return jsonify({"error": "Expenses changed; reload and try again"}), 409

        removed_ids = existing_ids - submitted_ids
        for removed_id in removed_ids:
            connection.execute(
                "DELETE FROM expenses WHERE id = ? AND date = ?",
                (removed_id, expense_date),
            )

        for expense in validated_expenses:
            values = (
                expense["description"],
                expense["amount"],
                expense["date"],
            )
            if expense["id"] is None:
                cursor = connection.execute(
                    """
                    INSERT INTO expenses (description, amount, date)
                    VALUES (?, ?, ?)
                    """,
                    values,
                )
                expense["id"] = cursor.lastrowid
            else:
                connection.execute(
                    """
                    UPDATE expenses
                    SET description = ?, amount = ?, date = ?
                    WHERE id = ? AND date = ?
                    """,
                    (*values, expense["id"], expense_date),
                )
            saved_expenses.append(expense)

    return jsonify({
        "message": "Expenses saved",
        "expenses": saved_expenses,
    }), 200


@app.route("/show_expenses")
def show_expenses():
    with get_db() as connection:
        rows = connection.execute(
            """
            SELECT id, description, amount, date
            FROM expenses
            ORDER BY id DESC
            """
        ).fetchall()

    expenses = [dict(row) for row in rows]
    return fl.render_template("show_expenses.html", expenses=expenses)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
