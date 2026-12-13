"""Manual club dues ledger. Money is recorded here, never transferred."""
from datetime import datetime, timezone
from decimal import Decimal
from secrets import token_urlsafe

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError
from wtforms import DateField, DecimalField, HiddenField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectChoice
from wtforms.validators import DataRequired, InputRequired, Length, Regexp, ValidationError

from .auth import club_required, officer_required
from .events import strip
from .extensions import db
from .forms import ClubScopedForm
from .models import DuesAssessment, DuesCharge, DuesPayment, Membership, User
from .timeutils import LOCAL_TZ

dues = Blueprint("dues", __name__, url_prefix="/dues")
CURRENCIES = ["USD", "CAD", "EUR", "GBP", "AUD"]
METHODS = [("cash", "Cash"), ("transfer", "Bank or app transfer"), ("check", "Check"), ("other", "Other")]
ZERO = Decimal("0.00")


def today():
    return datetime.now(LOCAL_TZ).date()


class AmountForm(ClubScopedForm):
    amount = DecimalField("Amount", places=None, validators=[InputRequired()])
    submission_key = HiddenField(default=lambda: token_urlsafe(24), validators=[
        DataRequired(), Regexp(r"[A-Za-z0-9_-]{32,64}\Z")])

    def validate_amount(self, field):
        value = field.data
        if value is None:
            return
        if not value.is_finite() or not Decimal("0.01") <= value <= Decimal("9999999999.99"):
            raise ValidationError("Enter an amount from 0.01 to 9,999,999,999.99.")
        if value != value.quantize(Decimal("0.01")):
            raise ValidationError("Enter an amount with no fractional cents.")


class ChargeForm(AmountForm):
    title = StringField("Charge name", filters=[strip], validators=[DataRequired(), Length(max=150)])
    description = TextAreaField("Details (optional)", filters=[strip], validators=[Length(max=2000)])
    currency = SelectField("Currency", choices=[SelectChoice(c, c) for c in CURRENCIES], default="USD")
    due_date = DateField("Due date", validators=[InputRequired()])
    member = SelectField("Charge to", coerce=int, default=0)
    submit = SubmitField("Create charge")


class PaymentForm(AmountForm):
    received_on = DateField("Payment date", default=today, validators=[InputRequired()])
    method = SelectField("Payment method", choices=[SelectChoice(v,l) for v,l in METHODS])
    note = StringField("Note (optional)", filters=[strip], validators=[Length(max=500)])
    submit = SubmitField("Record payment")

    def validate_received_on(self, field):
        if field.data and field.data > today():
            raise ValidationError("A received payment cannot have a future date.")


class CorrectionForm(ClubScopedForm):
    reason = TextAreaField("Reason", filters=[strip], validators=[DataRequired(), Length(max=500)])
    submit = SubmitField("Confirm correction")


def ledger_query():
    paid = db.select(DuesPayment.assessment_id, db.func.sum(DuesPayment.amount).label("paid")).where(
        DuesPayment.voided_at.is_(None)).group_by(DuesPayment.assessment_id).subquery()
    collected = db.func.coalesce(paid.c.paid, ZERO)
    balance = db.case((DuesCharge.voided_at.is_not(None), ZERO), else_=DuesCharge.amount-collected)
    query = db.select(DuesAssessment, DuesCharge, User, collected.label("paid"), balance.label("balance")).join(
        DuesCharge, DuesCharge.id == DuesAssessment.charge_id).join(User, User.id == DuesAssessment.user_id).outerjoin(
        paid, paid.c.assessment_id == DuesAssessment.id).where(DuesAssessment.club_id == g.club.id)
    if g.membership.role != "officer":
        query = query.where(DuesAssessment.user_id == g.user.id)
    return query, collected, balance


def find_assessment(assessment_id):
    query, _, _ = ledger_query()
    row = db.session.execute(query.where(DuesAssessment.id == assessment_id)).first()
    if row is None:
        abort(404)
    return row


def state(charge, paid, balance):
    if charge.voided_at:
        return "Canceled"
    if balance == 0:
        return "Paid"
    if charge.due_date < today():
        return "Overdue"
    return "Partial" if paid else "Unpaid"


@dues.after_request
def private_ledger(response):
    response.headers["Cache-Control"] = "private, no-store"
    return response


@dues.get("")
@club_required
def index():
    query, paid, balance = ledger_query()
    all_rows = query.subquery()
    totals = db.session.execute(db.select(all_rows.c.currency,
        db.func.sum(all_rows.c.paid).label("paid"), db.func.sum(all_rows.c.balance).label("balance")
    ).group_by(all_rows.c.currency).order_by(all_rows.c.currency)).all()
    status = request.args.get("status", "all")
    statuses = {"all": "All statuses", "unpaid": "Unpaid", "partial": "Partial", "paid": "Paid", "overdue": "Overdue", "canceled": "Canceled"}
    if status not in statuses:
        abort(400)
    search = request.args.get("q", "").strip()[:150]
    if search:
        query = query.where(db.or_(User.name.icontains(search, autoescape=True),
                                   DuesCharge.title.icontains(search, autoescape=True)))
    charge_filter = request.args.get("charge", "")
    charges_query = db.select(DuesCharge.id, DuesCharge.title).where(DuesCharge.club_id == g.club.id)
    if g.membership.role != "officer":
        charges_query = charges_query.where(db.select(DuesAssessment.id).where(
            DuesAssessment.charge_id == DuesCharge.id, DuesAssessment.user_id == g.user.id).exists())
    charges = db.session.execute(charges_query.order_by(DuesCharge.due_date.desc(), DuesCharge.id.desc())).all()
    if charge_filter:
        try:
            charge_id = int(charge_filter)
        except ValueError:
            abort(400)
        if charge_id not in {c.id for c in charges}:
            abort(404)
        query = query.where(DuesCharge.id == charge_id)
    if status == "canceled":
        query = query.where(DuesCharge.voided_at.is_not(None))
    elif status != "all":
        query = query.where(DuesCharge.voided_at.is_(None))
        if status == "paid":
            query = query.where(balance == 0)
        elif status == "overdue":
            query = query.where(balance > 0, DuesCharge.due_date < today())
        elif status == "partial":
            query = query.where(balance > 0, paid > 0)
        else:
            query = query.where(paid == 0)
    query = query.order_by(DuesCharge.due_date, DuesCharge.id, User.name, User.id)
    page = db.paginate(query.with_only_columns(DuesAssessment.id), per_page=20, max_per_page=20)
    rows = db.session.execute(query.where(DuesAssessment.id.in_(page.items))).all() if page.items else []
    return render_template("dues/index.html", rows=rows, page=page, totals=totals, state=state,
        status=status, statuses=statuses, search=search, charges=charges, charge_filter=charge_filter)


@dues.route("/new", methods=["GET", "POST"])
@officer_required
def create():
    members = db.session.execute(db.select(User.id, User.name, User.username).join(
        Membership, Membership.user_id == User.id).where(Membership.club_id == g.club.id,
            Membership.active.is_(True)).order_by(User.name, User.id)).all()
    form = ChargeForm()
    form.member.choices = [SelectChoice(0, f"All active members ({len(members)})"),
        *[SelectChoice(m.id, f"{m.name} (@{m.username})") for m in members]]
    if form.validate_on_submit():
        existing = db.session.scalar(db.select(DuesCharge).where(DuesCharge.submission_key == form.submission_key.data))
        if existing:
            if existing.club_id != g.club.id or existing.created_by != g.user.id:
                abort(409, description="Reopen the form before creating this charge.")
            return redirect(url_for("dues.index", charge=existing.id), code=303)
        charge = DuesCharge(club_id=g.club.id, title=form.title.data, description=form.description.data,
            amount=form.amount.data, currency=form.currency.data, due_date=form.due_date.data,
            created_by=g.user.id, submission_key=form.submission_key.data)
        targets = [m.id for m in members] if form.member.data == 0 else [form.member.data]
        try:
            db.session.add(charge)
            db.session.flush()
            for user_id in targets:
                db.session.add(DuesAssessment(club_id=g.club.id, charge_id=charge.id, user_id=user_id))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            abort(409, description="The roster or charge changed. Check existing charges before trying again.")
        flash(f"Charge created for {len(targets)} member(s).", "success")
        return redirect(url_for("dues.index", charge=charge.id), code=303)
    return render_template("dues/form.html", form=form), 422 if request.method == "POST" else 200


@dues.get("/<int:assessment_id>")
@club_required
def detail(assessment_id):
    assessment, charge, member, paid, balance = find_assessment(assessment_id)
    payments = db.session.execute(db.select(DuesPayment, User.name).join(
        User, User.id == DuesPayment.recorded_by).where(DuesPayment.assessment_id == assessment.id)
        .order_by(DuesPayment.recorded_at.desc(), DuesPayment.id.desc())).all()
    return render_template("dues/detail.html", assessment=assessment, charge=charge, member=member,
        paid=paid, balance=balance, payments=payments, state=state, methods=dict(METHODS))


@dues.route("/<int:assessment_id>/payments/new", methods=["GET", "POST"])
@officer_required
def payment(assessment_id):
    assessment, charge, member, paid, balance = find_assessment(assessment_id)
    form = PaymentForm()
    if request.method == "GET":
        form.amount.data = balance
    if form.validate_on_submit():
        existing = db.session.scalar(db.select(DuesPayment).where(DuesPayment.submission_key == form.submission_key.data))
        if existing:
            if existing.assessment_id != assessment.id or existing.recorded_by != g.user.id:
                abort(409, description="Reopen the payment form before recording this payment.")
            return redirect(url_for("dues.detail", assessment_id=assessment.id), code=303)
        if charge.voided_at:
            abort(409, description="This charge was canceled. No payment was recorded.")
        if form.amount.data > balance:
            form.amount.errors.append("The payment exceeds the remaining balance. Reload to check recent payments.")
        else:
            db.session.add(DuesPayment(assessment_id=assessment.id, amount=form.amount.data,
                received_on=form.received_on.data, method=form.method.data, note=form.note.data,
                recorded_by=g.user.id, submission_key=form.submission_key.data))
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                abort(409, description="This payment changed or was already submitted. Check the ledger before trying again.")
            flash("Payment recorded.", "success")
            return redirect(url_for("dues.detail", assessment_id=assessment.id), code=303)
    return render_template("dues/payment.html", form=form, assessment=assessment, charge=charge,
        member=member, balance=balance), 422 if request.method == "POST" else 200


@dues.route("/payments/<int:payment_id>/void", methods=["GET", "POST"])
@officer_required
def void_payment(payment_id):
    payment = db.session.scalar(db.select(DuesPayment).join(DuesAssessment,
        DuesAssessment.id == DuesPayment.assessment_id).where(DuesPayment.id == payment_id,
            DuesAssessment.club_id == g.club.id))
    if payment is None:
        abort(404)
    assessment, charge, member, _, _ = find_assessment(payment.assessment_id)
    form = CorrectionForm()
    if form.validate_on_submit():
        if payment.voided_at is None:
            payment.voided_at, payment.voided_by = datetime.now(timezone.utc), g.user.id
            payment.void_reason = form.reason.data
            db.session.commit()
        flash("Payment entry voided. The balance was updated.", "success")
        return redirect(url_for("dues.detail", assessment_id=assessment.id), code=303)
    return render_template("dues/correction.html", form=form, charge=charge, payment=payment,
        member=member, assessment=assessment), 422 if request.method == "POST" else 200


@dues.route("/charges/<int:charge_id>/cancel", methods=["GET", "POST"])
@officer_required
def cancel_charge(charge_id):
    charge = db.session.scalar(db.select(DuesCharge).where(DuesCharge.id == charge_id, DuesCharge.club_id == g.club.id))
    if charge is None:
        abort(404)
    form = CorrectionForm()
    if form.validate_on_submit():
        active_payment = db.session.scalar(db.select(DuesPayment.id).join(DuesAssessment,
            DuesAssessment.id == DuesPayment.assessment_id).where(DuesAssessment.charge_id == charge.id,
                DuesPayment.voided_at.is_(None)).limit(1))
        if active_payment:
            form.reason.errors.append("This charge has recorded payments. Correct those entries before canceling it.")
        else:
            if charge.voided_at is None:
                charge.voided_at, charge.voided_by = datetime.now(timezone.utc), g.user.id
                charge.void_reason = form.reason.data
                db.session.commit()
            flash("Charge canceled for all assigned members. History was retained.", "success")
            return redirect(url_for("dues.index", charge=charge.id), code=303)
    return render_template("dues/correction.html", form=form, charge=charge, payment=None), 422 if request.method == "POST" else 200
