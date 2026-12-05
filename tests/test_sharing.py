from conftest import csrf, login, register

from app.extensions import db
from app.models import Profile, SavedRoutine, User, WorkoutRoutine


def make_user(app, email, password="password123", role="member",
              status="active", name="Other Member"):
    with app.app_context():
        user = User(email=email, role=role, status=status)
        user.set_password(password)
        user.profile = Profile(display_name=name)
        db.session.add(user)
        db.session.commit()
        return user.id


def make_routine(app, owner_id, title="Shared plan", published=True,
                 moderation="visible", deleted=False):
    with app.app_context():
        routine = WorkoutRoutine(owner_id=owner_id, title=title,
                                 description="A shared routine.",
                                 published=published,
                                 moderation=moderation)
        routine.set_steps(["Push-ups - 3 sets of 10",
                           "Squats - 3 sets of 15"])
        if deleted:
            routine.soft_delete()
        db.session.add(routine)
        db.session.commit()
        return routine.id


def signed_in_member(client):
    register(client)
    login(client)


def test_discover_lists_only_visible_shared_routines(app, client):
    owner = make_user(app, "owner@example.com")
    make_routine(app, owner, title="Visible plan")
    make_routine(app, owner, title="Private plan", published=False)
    make_routine(app, owner, title="Hidden plan", moderation="hidden")
    make_routine(app, owner, title="Deleted plan", deleted=True)

    signed_in_member(client)
    res = client.get("/discover")

    assert b"Visible plan" in res.data
    assert b"Private plan" not in res.data
    assert b"Hidden plan" not in res.data
    assert b"Deleted plan" not in res.data


def test_discover_excludes_own_routines(app, client):
    signed_in_member(client)
    with app.app_context():
        me = User.query.filter_by(email="user@example.com").first()
    make_routine(app, me.id, title="My own plan")
    res = client.get("/discover")
    assert b"My own plan" not in res.data


def test_discover_filters_by_title(app, client):
    owner = make_user(app, "owner2@example.com")
    make_routine(app, owner, title="Morning mobility")
    make_routine(app, owner, title="Evening strength")

    signed_in_member(client)
    res = client.get("/discover?q=mobility")

    assert b"Morning mobility" in res.data
    assert b"Evening strength" not in res.data


def test_save_routine_is_idempotent(app, client):
    owner = make_user(app, "owner3@example.com")
    routine_id = make_routine(app, owner, title="Save me")

    signed_in_member(client)
    token = csrf(client, "/discover/%d" % routine_id)
    client.post("/discover/%d/save" % routine_id,
                data={"csrf_token": token}, follow_redirects=True)
    client.post("/discover/%d/save" % routine_id,
                data={"csrf_token": token}, follow_redirects=True)

    with app.app_context():
        me = User.query.filter_by(email="user@example.com").first()
        assert SavedRoutine.query.filter_by(user_id=me.id,
                                            routine_id=routine_id).count() == 1
    res = client.get("/saved")
    assert res.data.count(b"Save me") == 1


def test_unsave_keeps_original_routine(app, client):
    owner = make_user(app, "owner4@example.com")
    routine_id = make_routine(app, owner, title="Remove me")

    signed_in_member(client)
    token = csrf(client, "/discover/%d" % routine_id)
    client.post("/discover/%d/save" % routine_id,
                data={"csrf_token": token}, follow_redirects=True)
    client.post("/discover/%d/unsave" % routine_id,
                data={"csrf_token": token}, follow_redirects=True)

    with app.app_context():
        me = User.query.filter_by(email="user@example.com").first()
        assert SavedRoutine.query.filter_by(user_id=me.id).count() == 0
        assert WorkoutRoutine.query.get(routine_id) is not None
    res = client.get("/saved")
    assert b"Remove me" not in res.data


def test_saved_list_marks_unpublished_routine(app, client):
    owner = make_user(app, "owner5@example.com")
    routine_id = make_routine(app, owner, title="Soon private")

    signed_in_member(client)
    token = csrf(client, "/discover/%d" % routine_id)
    client.post("/discover/%d/save" % routine_id,
                data={"csrf_token": token}, follow_redirects=True)

    with app.app_context():
        WorkoutRoutine.query.get(routine_id).published = False
        db.session.commit()

    assert b"no longer shared" in client.get("/saved").data


def test_report_rejects_unknown_reason(app, client):
    owner = make_user(app, "owner6@example.com")
    routine_id = make_routine(app, owner, title="Report target")

    signed_in_member(client)
    token = csrf(client, "/discover/%d/report" % routine_id)
    res = client.post("/discover/%d/report" % routine_id, data={
        "csrf_token": token,
        "reason": "not-a-reason",
        "comment": "",
    }, follow_redirects=True)

    assert b"Choose one of the listed reasons" in res.data


def test_duplicate_report_is_not_created(app, client):
    from app.models import RoutineReport

    owner = make_user(app, "owner7@example.com")
    routine_id = make_routine(app, owner, title="Duplicate target")

    signed_in_member(client)
    token = csrf(client, "/discover/%d/report" % routine_id)
    data = {"csrf_token": token, "reason": "spam", "comment": "junk"}
    client.post("/discover/%d/report" % routine_id, data=data,
                follow_redirects=True)
    res = client.post("/discover/%d/report" % routine_id, data=data,
                      follow_redirects=True)

    assert b"already reported" in res.data
    with app.app_context():
        assert RoutineReport.query.count() == 1


def test_report_is_not_shown_to_members(app, client):
    from app.models import RoutineReport

    owner = make_user(app, "owner8@example.com")
    routine_id = make_routine(app, owner, title="Anon target")

    signed_in_member(client)
    token = csrf(client, "/discover/%d/report" % routine_id)
    client.post("/discover/%d/report" % routine_id, data={
        "csrf_token": token, "reason": "unsafe", "comment": "danger",
    }, follow_redirects=True)

    res = client.get("/discover/%d" % routine_id)
    assert b"user@example.com" not in res.data
    assert b"Reporter" not in res.data

    with app.app_context():
        assert RoutineReport.query.count() == 1


def test_hidden_routine_cannot_be_opened(app, client):
    owner = make_user(app, "owner9@example.com")
    routine_id = make_routine(app, owner, title="Gone", moderation="hidden")

    signed_in_member(client)
    assert client.get("/discover/%d" % routine_id).status_code == 404
