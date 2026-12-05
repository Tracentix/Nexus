from conftest import csrf, login, register

from app.extensions import db
from app.models import RoutineStep, WorkoutRoutine

def _member(client, email):
    register(client, email=email, name=email.split("@")[0])
    login(client, email=email)

def _create(client, title="Leg day", steps="Squats - 3 sets of 12\nLunges"):
    token = csrf(client, "/routines/new")
    return client.post("/routines/new", data={
        "csrf_token": token,
        "title": title,
        "description": "Lower body",
        "steps": steps,
    }, follow_redirects=True)

def _set_published(client, routine_id, value):
    token = csrf(client, "/routines/%d" % routine_id)
    return client.post("/routines/%d/visibility" % routine_id, data={
        "csrf_token": token, "published": value,
    }, follow_redirects=True)

def _shared_ids(app):
    with app.app_context():
        return [r.id for r in WorkoutRoutine.shared_query().all()]

def test_create_routine_private_by_default(client, app):
    _member(client, "a@example.com")
    res = _create(client)
    assert b"private until you publish" in res.data
    assert b"Squats" in res.data and b"3 sets of 12" in res.data
    with app.app_context():
        routine = db.session.get(WorkoutRoutine, 1)
        assert routine.owner.email == "a@example.com"
        assert routine.published is False
        assert [s.activity for s in routine.steps] == ["Squats", "Lunges"]
    assert _shared_ids(app) == []

def test_create_requires_title_and_step(client, app):
    _member(client, "a@example.com")
    res = _create(client, title="", steps="  \n")
    assert b"Give the routine a title" in res.data
    assert b"Add at least one step" in res.data
    with app.app_context():
        assert WorkoutRoutine.query.count() == 0

def test_publish_and_unpublish(client, app):
    _member(client, "a@example.com")
    _create(client)
    res = _set_published(client, 1, "1")
    assert b"Routine published" in res.data
    assert _shared_ids(app) == [1]
    res = _set_published(client, 1, "0")
    assert b"Routine unpublished" in res.data
    assert _shared_ids(app) == []

def test_edit_keeps_owner_and_publication(client, app):
    _member(client, "a@example.com")
    _create(client)
    _set_published(client, 1, "1")
    token = csrf(client, "/routines/1/edit")
    res = client.post("/routines/1/edit", data={
        "csrf_token": token,
        "title": "Leg day v2",
        "description": "Lower body",
        "steps": "Deadlift\nSquats\nCalf raises",
    }, follow_redirects=True)
    assert b"Routine updated" in res.data
    with app.app_context():
        routine = db.session.get(WorkoutRoutine, 1)
        assert routine.title == "Leg day v2"
        assert routine.published is True
        assert routine.owner.email == "a@example.com"
        assert [s.activity for s in routine.steps] == [
            "Deadlift", "Squats", "Calf raises"]
        assert RoutineStep.query.count() == 3

    token = csrf(client, "/routines/1/edit")
    client.post("/routines/1/edit", data={
        "csrf_token": token, "title": "Leg day v2", "description": "Lower body",
        "steps": "Rest",
    })
    with app.app_context():
        assert [s.activity for s in RoutineStep.query.all()] == ["Rest"]

def test_other_member_cannot_change_routine(client, app):
    _member(client, "a@example.com")
    _create(client)
    other = app.test_client()
    _member(other, "b@example.com")
    token = csrf(other, "/routines")
    assert other.get("/routines/1").status_code == 403
    assert other.get("/routines/1/edit").status_code == 403
    assert other.post("/routines/1/visibility", data={
        "csrf_token": token, "published": "1"}).status_code == 403
    assert other.post("/routines/1/delete", data={
        "csrf_token": token}).status_code == 403
    assert _shared_ids(app) == []

def test_delete_removes_from_discovery(client, app):
    _member(client, "a@example.com")
    _create(client)
    _set_published(client, 1, "1")
    token = csrf(client, "/routines/1/delete")
    res = client.post("/routines/1/delete", data={"csrf_token": token},
                      follow_redirects=True)
    assert b"Routine deleted" in res.data
    assert _shared_ids(app) == []
    assert client.get("/routines/1").status_code == 404
    with app.app_context():
        assert db.session.get(WorkoutRoutine, 1).deleted_at is not None

def test_hidden_routine_cannot_be_published(client, app):
    _member(client, "a@example.com")
    _create(client)
    with app.app_context():
        db.session.get(WorkoutRoutine, 1).moderation = "hidden"
        db.session.commit()
    res = _set_published(client, 1, "1")
    assert b"cannot be published" in res.data
    assert _shared_ids(app) == []

def test_routines_require_login(client):
    for url in ("/routines", "/routines/new", "/routines/1"):
        assert client.get(url).status_code == 302, url
