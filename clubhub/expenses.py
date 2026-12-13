"""Officer expense records and totals for the single-team MVP."""
from decimal import Decimal

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from flask_wtf import FlaskForm
from sqlalchemy.exc import IntegrityError
from wtforms import DateField, DecimalField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length, ValidationError

from .auth import officer_required
from .events import ConfirmForm, strip
from .extensions import db
from .forms import ClubScopedForm
from .models import Event, Expense
from .timeutils import as_local

expenses = Blueprint("expenses", __name__, url_prefix="/expenses")
MAX_AMOUNT = Decimal("9999999999.99")


class ExpenseForm(ClubScopedForm):
    amount = DecimalField("Amount", places=None, validators=[InputRequired()])
    category = StringField("Category", filters=[strip], validators=[DataRequired(), Length(max=80)])
    date = DateField("Date", validators=[InputRequired()])
    description = TextAreaField("Description", filters=[strip], validators=[DataRequired(), Length(max=5000)])
    event_id = SelectField("Event (optional)", coerce=int, default=0)
    submit = SubmitField("Save expense")

    def validate_amount(self, field):
        amount = field.data
        if amount is None:
            return  # DecimalField already reports unparseable input.
        if not amount.is_finite() or not Decimal("0.01") <= amount <= MAX_AMOUNT:
            raise ValidationError("Enter an amount from 0.01 to 9,999,999,999.99.")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValidationError("Enter an amount with no fractional cents.")


class ExpenseFilters(FlaskForm):
    category = SelectField("Category", default="")
    event = SelectField("Event", coerce=int, default=0)


def event_choices():
    events = db.session.execute(db.select(Event.id, Event.title, Event.starts_at).where(Event.club_id == g.club.id).order_by(
        Event.starts_at.desc(), Event.id.desc()
    ))
    return [SelectChoice(event.id, f"{event.title} ({as_local(event.starts_at):%Y-%m-%d})") for event in events]


def find_expense(expense_id):
    query = db.select(Expense).where(Expense.id == expense_id, Expense.club_id == g.club.id)
    if request.method == "POST":
        query = query.with_for_update()
    expense = db.session.scalar(query)
    if expense is None:
        abort(404)
    return expense


@expenses.get("")
@officer_required
def index():
    filters = ExpenseFilters(request.args, meta={"csrf": False})
    categories = db.session.scalars(db.select(Expense.category).where(Expense.club_id == g.club.id).distinct().order_by(Expense.category))
    filters.category.choices = [SelectChoice("", "All categories"), *[SelectChoice(name, name) for name in categories]]
    filters.event.choices = [SelectChoice(0, "All events"), SelectChoice(-1, "No linked event"), *event_choices()]
    if not filters.validate():
        abort(400, description="Choose a category and event from the available expense filters.")

    conditions = [Expense.club_id == g.club.id]
    if filters.category.data:
        conditions.append(Expense.category == filters.category.data)
    if filters.event.data == -1:
        conditions.append(Expense.event_id.is_(None))
    elif filters.event.data:
        conditions.append(Expense.event_id == filters.event.data)

    query = db.select(Expense).where(*conditions).order_by(Expense.date.desc(), Expense.id.desc())
    page = db.paginate(query, per_page=20, max_per_page=20)
    titles = dict(db.session.execute(db.select(Event.id, Event.title).where(
        Event.id.in_({expense.event_id for expense in page.items if expense.event_id is not None})
    )).all())
    subtotal = db.func.sum(Expense.amount).label("subtotal")
    by_category = db.session.execute(db.select(Expense.category, subtotal).where(*conditions)
                                    .group_by(Expense.category).order_by(Expense.category)).all()
    by_event = db.session.execute(db.select(Expense.event_id, Event.title, subtotal)
                                 .outerjoin(Event, Event.id == Expense.event_id).where(*conditions)
                                 .group_by(Expense.event_id, Event.title).order_by(Event.title, Expense.event_id)).all()
    total = sum((row.subtotal for row in by_category), Decimal("0.00"))
    return render_template("expenses/index.html", filters=filters, page=page, titles=titles,
                           total=total, by_category=by_category, by_event=by_event)


@expenses.route("/new", methods=["GET", "POST"])
@expenses.route("/<int:expense_id>/edit", methods=["GET", "POST"])
@officer_required
def save(expense_id=None):
    expense = None
    if expense_id is not None:
        expense = find_expense(expense_id)
    form = ExpenseForm(obj=expense)
    form.event_id.choices = [SelectChoice(0, "No linked event"), *event_choices()]
    if request.method == "GET" and form.event_id.data is None:
        form.event_id.data = 0
    if form.validate_on_submit():
        record = expense if expense is not None else Expense(club_id=g.club.id)
        record.amount = form.amount.data
        record.category = form.category.data
        record.date = form.date.data
        record.description = form.description.data
        record.event_id = form.event_id.data or None
        db.session.add(record)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            form.event_id.choices = [SelectChoice(0, "No linked event"), *event_choices()]
            form.event_id.errors.append("The selected event changed. Choose an available event and try again.")
            return render_template("expenses/form.html", form=form, expense=expense), 409
        flash("Expense updated." if expense is not None else "Expense recorded.", "success")
        return redirect(url_for("expenses.index"))
    return render_template("expenses/form.html", form=form, expense=expense), 422 if request.method == "POST" else 200


@expenses.route("/<int:expense_id>/delete", methods=["GET", "POST"])
@officer_required
def delete(expense_id):
    expense = find_expense(expense_id)
    form = ConfirmForm()
    if form.validate_on_submit():
        db.session.delete(expense)
        db.session.commit()
        flash("Expense deleted.", "success")
        return redirect(url_for("expenses.index"))
    return render_template("expenses/delete.html", expense=expense, form=form)
