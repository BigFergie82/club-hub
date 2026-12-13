from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from clubhub.extensions import db
from clubhub.models import Club, Event, EventSeries, Expense, Membership, RSVP, User
from clubhub.timeutils import as_local
from test_events import csrf, event_data, login


def create_series(client, **changes):
    login(client, "officer")
    data = event_data(csrf_token=csrf(client, '/events/new'), repeat='weekly', repeat_until='2027-02-05')
    data.update(changes)
    response = client.post('/events/new', data=data)
    assert response.status_code == 302
    return int(response.location.rsplit('/', 1)[-1])


@pytest.mark.parametrize('frequency,end,dates', [
    ('daily', '2027-01-17', [15,16,17]),
    ('weekly', '2027-01-29', [15,22,29]),
    ('biweekly', '2027-02-12', [15,29,12]),
    ('monthly', '2027-03-31', [31,28,31]),
])
def test_series_dates_and_independent_rsvps(client, app, frequency, end, dates):
    first = create_series(client, repeat=frequency, repeat_until=end,
                          start_date='2027-01-31' if frequency == 'monthly' else '2027-01-15')
    with app.app_context():
        events = db.session.scalars(db.select(Event).order_by(Event.series_position)).all()
        assert [as_local(e.starts_at).day for e in events] == dates
        assert all(as_local(e.starts_at).hour == 13 for e in events)
        assert len({e.series_id for e in events}) == 1
    login(client, 'member')
    assert client.post(f'/events/{first}/rsvp', data={'response':'attending', 'csrf_token':csrf(client,f'/events/{first}')}).status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(RSVP.id))) == 1


@pytest.mark.parametrize('changes', [
    {'repeat':'unknown'}, {'repeat_until':''}, {'repeat_until':'invalid'},
    {'repeat_until':'2027-01-14'}, {'repeat_until':'2030-01-01'},
    {'repeat':'daily', 'repeat_until':'2027-12-31'}, {'repeat_until':'2027-01-15'},
])
def test_invalid_series_is_atomic(client, app, changes):
    login(client,'officer')
    data = event_data(repeat='weekly', repeat_until='2027-02-05', csrf_token=csrf(client,'/events/new'))
    data.update(changes)
    assert client.post('/events/new', data=data).status_code == 422
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Event.id))) == 0
        assert db.session.scalar(db.select(db.func.count(EventSeries.id))) == 0


def test_single_then_following_edits_preserve_ids_responses_and_earlier_dates(client,app):
    first = create_series(client)
    with app.app_context():
        ids = list(db.session.scalars(db.select(Event.id).order_by(Event.series_position)))
        member = db.session.scalar(db.select(User.id).where(User.username=='member'))
        db.session.add(RSVP(user_id=member,event_id=ids[2],response='unsure'))
        db.session.commit()
    path=f'/events/{ids[1]}/edit'
    assert client.post(path,data=event_data(start_date='2027-01-23',scope='single',csrf_token=csrf(client,path))).status_code==302
    with app.app_context():
        assert as_local(db.session.get(Event,ids[1]).starts_at).day==23
        assert as_local(db.session.get(Event,ids[2]).starts_at).day==29
    assert client.post(path,data=event_data(title='Updated series',start_date='2027-01-24',scope='following',csrf_token=csrf(client,path))).status_code==302
    with app.app_context():
        assert db.session.get(Event, first).title=='Tournament'
        assert as_local(db.session.get(Event,ids[2]).starts_at).day==31
        assert db.session.get(Event,ids[3]).title=='Updated series'
        assert db.session.scalar(db.select(RSVP)).event_id==ids[2]


def test_delete_following_removes_only_selected_dates_and_preserves_expenses(client,app):
    create_series(client)
    with app.app_context():
        ids=list(db.session.scalars(db.select(Event.id).order_by(Event.series_position)))
        db.session.add(Expense(club_id=1,event_id=ids[2],amount=Decimal('20.00'),category='Travel',date=date(2027,1,29),description='Keep this'))
        db.session.commit()
    path=f'/events/{ids[1]}/delete'
    assert client.get(path).status_code==200
    assert client.post(path,data={'scope':'following','csrf_token':csrf(client,path)}).status_code==302
    with app.app_context():
        assert list(db.session.scalars(db.select(Event.id)))==[ids[0]]
        assert db.session.scalar(db.select(Expense)).event_id is None


def test_schedule_filters_and_context_switch_require_active_membership(client,app):
    first=create_series(client)
    with app.app_context():
        officer=db.session.scalar(db.select(User.id).where(User.username=='officer'))
        club=Club(name='Other team')
        private=Club(name='Private team')
        db.session.add_all([club,private]); db.session.flush()
        db.session.add(Membership(club_id=club.id,user_id=officer,role='member'))
        other=Event(club_id=club.id,title='Other practice',starts_at=datetime(2027,1,20,tzinfo=timezone.utc),location='Gym',description='Other')
        secret=Event(club_id=private.id,title='Secret practice',starts_at=datetime(2027,1,20,tzinfo=timezone.utc),location='Gym',description='Secret')
        db.session.add_all([other,secret]);db.session.commit()
        other_id,secret_id=other.id,secret.id
    page=client.get('/events/schedule?month=2027-01')
    assert page.status_code==200 and 'Tournament' in page.text and 'Other practice' not in page.text
    page=client.get('/events/schedule?month=2027-01&scope=all')
    assert 'Other practice' in page.text and 'Secret practice' not in page.text
    assert client.post(f'/events/{other_id}/open').status_code==400
    token=csrf(client,'/')
    assert client.post(f'/events/{secret_id}/open',data={'csrf_token':token}).status_code==404
    assert client.post(f'/events/{other_id}/open',data={'csrf_token':token}).status_code==303
    assert client.get(f'/events/{other_id}').status_code==200
    assert client.get(f'/events/{first}').status_code==404
    assert client.get('/events/schedule?month=invalid').status_code==400
    assert client.get('/events/schedule?scope=unknown').status_code==400
