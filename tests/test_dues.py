import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from threading import Barrier

import pytest

from clubhub.dues import today
from clubhub.extensions import db
from clubhub.models import Club, DuesAssessment, DuesCharge, DuesPayment, Membership, User
from test_events import csrf, login


def form_data(client, path):
    page = client.get(path)
    assert page.status_code == 200, page.text
    return {name: re.search(fr'name="{name}"[^>]*value="([^"]+)"', page.text).group(1)
            for name in ('csrf_token', 'submission_key', 'club_context')}


def charge(client, app, **changes):
    data = dict(title='Spring dues', amount='100.00', currency='USD', due_date='2027-02-01',
                description='Club membership', member='0', **form_data(client, '/dues/new'))
    data.update(changes)
    result = client.post('/dues/new', data=data)
    assert result.status_code == 303, result.text
    with app.app_context():
        assessment = db.session.scalar(db.select(DuesAssessment).where(DuesAssessment.user_id == 1).order_by(DuesAssessment.id.desc()))
        return assessment.id


def payment(client, assessment_id, **changes):
    path = f'/dues/{assessment_id}/payments/new'
    data = dict(amount='40.10', received_on=today().isoformat(), method='cash', note='Received at practice',
                **form_data(client, path))
    data.update(changes)
    return client.post(path, data=data), data


def test_charge_roster_snapshot_and_idempotent_submission(client,app):
    login(client,'officer')
    inactive = User(name='Inactive',username='inactive',password_hash='unused')
    with app.app_context():
        db.session.add(inactive);db.session.flush()
        db.session.add(Membership(club_id=1,user_id=inactive.id,role='member',active=False));db.session.commit()
    tokens = form_data(client,'/dues/new')
    data=dict(title='Roster dues',amount='25.00',currency='USD',due_date='2027-02-01',member='0',**tokens)
    for _ in range(2):
        assert client.post('/dues/new',data=data).status_code==303
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(DuesCharge.id)))==1
        assert db.session.scalar(db.select(db.func.count(DuesAssessment.id)))==2
        late=User(name='Later joiner',username='later',password_hash='unused')
        db.session.add(late);db.session.flush()
        db.session.add(Membership(club_id=1,user_id=late.id,role='member'));db.session.commit()
        assert db.session.scalar(db.select(db.func.count(DuesAssessment.id)))==2


def test_partial_and_full_payments_persist_exact_totals_and_replay_once(client,app):
    login(client,'officer')
    assessment_id=charge(client,app,amount='100.00',member='1')
    result,data=payment(client,assessment_id)
    assert result.status_code==303
    assert client.post(f'/dues/{assessment_id}/payments/new',data=data).status_code==303
    result,_=payment(client,assessment_id,amount='59.90')
    assert result.status_code==303
    with app.app_context():
        records=db.session.scalars(db.select(DuesPayment)).all()
        assert len(records)==2 and sum((p.amount for p in records),Decimal('0'))==Decimal('100.00')
    login(client,'member')
    page=client.get(f'/dues/{assessment_id}')
    assert page.status_code==200 and '100.00' in page.text and 'Paid' in page.text
    assert 'Record payment' not in page.text
    assert 'Spring dues' in client.get('/dues?status=paid').text
    assert 'No matching dues' in client.get('/dues?status=unpaid').text


@pytest.mark.parametrize('changes',[
    {'amount':'0'}, {'amount':'-1'}, {'amount':'0.001'}, {'amount':'NaN'}, {'amount':'Infinity'},
    {'amount':'10000000000.00'}, {'amount':'abc'}, {'amount':'100.01'},
    {'received_on':'2099-01-01'}, {'received_on':'2026-02-30'}, {'method':'invalid'},
])
def test_invalid_and_excess_payments_never_write(client,app,changes):
    login(client,'officer')
    assessment_id=charge(client,app,member='1')
    result,_=payment(client,assessment_id,**changes)
    assert result.status_code==422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(DuesPayment.id)))==0


def test_corrections_preserve_history_and_cancel_requires_no_payments(client,app):
    login(client,'officer')
    assessment_id=charge(client,app)
    payment(client,assessment_id)
    with app.app_context():
        p=db.session.scalar(db.select(DuesPayment));payment_id=p.id
        charge_id=db.session.scalar(db.select(DuesCharge.id))
    cancel=f'/dues/charges/{charge_id}/cancel'
    assert client.post(cancel,data={'reason':'Wrong charge','csrf_token':csrf(client,cancel)}).status_code==422
    correction=f'/dues/payments/{payment_id}/void'
    assert client.get(correction).status_code==200
    with app.app_context():
        assert db.session.get(DuesPayment,payment_id).voided_at is None
    assert client.post(correction,data={'reason':'','csrf_token':csrf(client,correction)}).status_code==422
    assert client.post(correction,data={'reason':'Duplicate receipt','csrf_token':csrf(client,correction)}).status_code==303
    with app.app_context():
        p=db.session.get(DuesPayment,payment_id)
        assert p.amount==Decimal('40.10') and p.void_reason=='Duplicate receipt' and p.voided_by==2
    assert client.post(cancel,data={'reason':'Wrong charge','csrf_token':csrf(client,cancel)}).status_code==303
    assert 'Canceled' in client.get(f'/dues/{assessment_id}').text
    result,_=payment(client,assessment_id)
    assert result.status_code==409
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(DuesPayment.id)))==1
        assert db.session.scalar(db.select(db.func.count(DuesAssessment.id)))==2


def test_dues_permissions_isolation_csrf_and_stale_club(client,app):
    assert client.get('/dues').status_code==302
    login(client,'officer')
    assessment_id=charge(client,app)
    tokens=form_data(client,f'/dues/{assessment_id}/payments/new')
    assert client.post(f'/dues/{assessment_id}/payments/new',data={'amount':'20.00'}).status_code==400
    with app.app_context():
        officer_assessment=db.session.scalar(db.select(DuesAssessment.id).where(DuesAssessment.user_id==2))
        other=Club(name='Other team');db.session.add(other);db.session.flush();other_id=other.id
        db.session.add(Membership(club_id=other.id,user_id=2,role='officer'));db.session.commit()
    login(client,'member')
    assert client.get(f'/dues/{assessment_id}').status_code==200
    assert client.get(f'/dues/{officer_assessment}').status_code==404
    assert '@officer' not in client.get('/dues').text
    for path in ('/dues/new',f'/dues/{assessment_id}/payments/new','/dues/payments/1/void','/dues/charges/1/cancel'):
        assert client.get(path).status_code==403
        assert client.post(path,data={'csrf_token':csrf(client,'/')}).status_code==403
    login(client,'officer')
    assert client.post(f'/clubs/{other_id}/switch',data={'csrf_token':csrf(client,'/clubs')}).status_code==303
    assert client.get(f'/dues/{assessment_id}').status_code==404
    assert 'Spring dues' not in client.get('/dues').text
    assert client.post(f'/dues/{assessment_id}/payments/new',data={**tokens,'csrf_token':csrf(client,'/'),'amount':'20.00','method':'cash','received_on':today().isoformat()}).status_code==409
    assert client.get('/dues?charge=1').status_code==404


def test_currency_totals_filters_and_pagination(client,app):
    login(client,'officer')
    for currency in ('USD','EUR'):
        charge(client,app,currency=currency,amount='0.10',member='1',due_date='2020-01-01')
    page=client.get('/dues?status=overdue')
    assert 'USD' in page.text and 'EUR' in page.text and 'Overdue' in page.text
    assert 'No matching dues' in client.get('/dues?q=unknown').text
    assert client.get('/dues?status=unknown').status_code==400
    assert client.get('/dues?charge=invalid').status_code==400
    with app.app_context():
        charge_id=db.session.scalar(db.select(DuesCharge.id).where(DuesCharge.currency=='USD'))
        for index in range(22):
            user=User(name=f'Player {index:02}',username=f'player{index}',password_hash='unused')
            db.session.add(user);db.session.flush()
            db.session.add(Membership(club_id=1,user_id=user.id,role='member'));db.session.flush()
            db.session.add(DuesAssessment(club_id=1,user_id=user.id,charge_id=charge_id))
        db.session.commit()
    page=client.get('/dues?page=2')
    assert 'Page 2 of 2' in page.text and '2.30' in page.text and '0.10' in page.text


@pytest.mark.parametrize('changes', [
    {'amount':'0.001'}, {'amount':'NaN'}, {'amount':'-1'}, {'amount':'10000000000.00'},
    {'currency':'XXX'}, {'due_date':'2027-02-30'}, {'title':' '}, {'member':'9999'},
])
def test_invalid_charges_are_atomic(client,app,changes):
    login(client,'officer')
    data=dict(title='Dues',amount='20.00',currency='USD',due_date='2027-02-01',member='0',
              **form_data(client,'/dues/new'))
    data.update(changes)
    assert client.post('/dues/new',data=data).status_code==422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(DuesCharge.id)))==0
        assert db.session.scalar(db.select(db.func.count(DuesAssessment.id)))==0


def test_deactivated_members_remain_in_ledger_but_lose_access(client,app):
    login(client,'officer')
    assessment_id=charge(client,app,member='1')
    with app.app_context():
        db.session.get(Membership,(1,1)).active=False;db.session.commit()
    assert 'Member' in client.get('/dues').text
    payment(client,assessment_id)
    login(client,'member')
    assert client.get(f'/dues/{assessment_id}').status_code==302


def test_database_rejects_cross_club_assessments_and_duplicate_assignments(client,app):
    from sqlalchemy.exc import IntegrityError
    login(client,'officer')
    charge(client,app,member='1')
    with app.app_context():
        charge_id=db.session.scalar(db.select(DuesCharge.id))
        club=Club(name='Unrelated');db.session.add(club);db.session.flush();club_id=club.id
        db.session.add(Membership(club_id=club_id,user_id=1,role='member'));db.session.commit()
        for club_id in (club_id,1):
            db.session.add(DuesAssessment(club_id=club_id,charge_id=charge_id,user_id=1))
            with pytest.raises(IntegrityError):
                db.session.commit()
            db.session.rollback()


@pytest.mark.parametrize('same_submission',[False,True])
def test_postgresql_serializes_payments_and_repeated_submissions(app,same_submission):
    with app.app_context():
        if db.engine.dialect.name!='postgresql':
            pytest.skip('Requires PostgreSQL row locks and separate connections')
    setup=app.test_client();login(setup,'officer')
    assessment_id=charge(setup,app,member='1')
    path=f'/dues/{assessment_id}/payments/new'
    shared=form_data(setup,path)['submission_key']
    ready=Barrier(2,timeout=15)
    def submit():
        browser=app.test_client();login(browser,'officer')
        tokens=form_data(browser,path)
        if same_submission:
            tokens['submission_key']=shared
        ready.wait()
        return browser.post(path,data={**tokens,'amount':'75.00','method':'cash','received_on':today().isoformat()}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(submit) for _ in range(2)]
        results=sorted(f.result(timeout=20) for f in futures)
    assert results==([303,303] if same_submission else [303,422])
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(DuesPayment.id)))==1
        assert db.session.scalar(db.select(DuesPayment.amount))==Decimal('75.00')
