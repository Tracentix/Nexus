from conftest import csrf, login, register

from app.extensions import db
from app.models import (AdminAction, FoodItem, Profile, RoutineReport, User,
                        WorkoutRoutine)


def make_user(app, email, password="password123", role="member",
              status="active", name="Test Member"):
    with app.app_context():
        user = User(email=email, role=role, status=status)
        user.set_password(password)
        user.profile = Profile(display_name=name)
        db.session.add(user)
        db.session.commit()
        return user.id


def make_routine(app, owner_id, title="Shared plan"):
    with app.app_context():
        routine = WorkoutRoutine(owner_id=owner_id, title=title,
                                 description="A shared routine.",
                                 published=True, moderation="visible")
        routine.set_steps(["Push-ups - 3 sets of 10"])
        db.session.add(routine)
        db.session.commit()
        return routine.id


def make_report(app, routine_id, reporter_id, reason="spam",
                comment="Looks like spam"):
    with app.app_context():
        report = RoutineReport(routine_id=routine_id, reporter_id=reporter_id,
                               reason=reason, comment=comment)
        db.session.add(report)
        db.session.commit()
        return report.id


def admin_login(client, app):
    make_user(app, "admin@example.com", role="admin", name="Admin")
    login(client, email="admin@example.com")


def member_login(client):
    register(client)
    login(client)


def test_member_cannot_open_admin_pages(client):
    member_login(client)
    assert client.get("/admin/users").status_code == 403
    assert client.get("/admin/catalogue").status_code == 403
    assert client.get("/admin/reports").status_code == 403


def test_anonymous_is_redirected_to_login(client):
    res = client.get("/admin/users")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_admin_adds_food_entry(client, app):
    admin_login(client, app)
    token = csrf(client, "/admin/catalogue/new")
    res = client.post("/admin/catalogue/new", data={
        "csrf_token": token,
        "name": "Oats, cooked",
        "serving_unit": "cup",
        "calories_per_unit": "166",
    }, follow_redirects=True)

    assert b"Food entry added" in res.data
    assert b"Oats, cooked" in res.data
    assert b"Oats, cooked" in client.get("/foods/search?q=Oats").data


def test_admin_food_validation(client, app):
    admin_login(client, app)
    token = csrf(client, "/admin/catalogue/new")
    res = client.post("/admin/catalogue/new", data={
        "csrf_token": token,
        "name": "",
        "serving_unit": "cup",
        "calories_per_unit": "abc",
    }, follow_redirects=True)

    assert b"Enter the food name" in res.data
    assert b"must be a number" in res.data
    with app.app_context():
        assert FoodItem.query.filter_by(name="").count() == 0


def test_deactivated_food_keeps_history(client, app):
    admin_login(client, app)
    with app.app_context():
        apple = FoodItem.query.filter_by(name="Apple").first()
        apple_id = apple.id

    token = csrf(client, "/meals/new")
    client.post("/meals/new", data={
        "csrf_token": token,
        "food_id": apple_id,
        "meal_label": "lunch",
        "quantity": "2",
        "eaten_on": "2026-11-01",
    }, follow_redirects=True)

    token = csrf(client, "/admin/catalogue")
    res = client.post("/admin/catalogue/%d/toggle" % apple_id,
                      data={"csrf_token": token}, follow_redirects=True)

    assert b"deactivated" in res.data
    assert b"food_id=%d" % apple_id not in client.get(
        "/foods/search?q=Apple").data
    assert b"Apple" in client.get("/meals?date=2026-11-01").data


def test_account_list_hides_password_hashes(client, app):
    admin_login(client, app)
    res = client.get("/admin/users")

    assert b"admin@example.com" in res.data
    assert b"password_hash" not in res.data
    assert b"scrypt" not in res.data


def test_disabled_account_cannot_sign_in(client, app):
    member_login(client)
    with app.app_context():
        member_id = User.query.filter_by(email="user@example.com").first().id

    admin_login(client, app)
    token = csrf(client, "/admin/users")
    res = client.post("/admin/users/%d/status" % member_id, data={
        "csrf_token": token,
        "action": "disable",
    }, follow_redirects=True)
    assert b"Account disabled" in res.data

    fresh = app.test_client()
    blocked = login(fresh, email="user@example.com")
    assert b"Invalid email or password" in blocked.data

    with app.app_context():
        assert User.query.get(member_id).status == "disabled"
        assert AdminAction.query.filter_by(action="account_disabled").count() == 1


def test_admin_cannot_disable_own_account(client, app):
    admin_login(client, app)
    with app.app_context():
        admin_id = User.query.filter_by(email="admin@example.com").first().id

    token = csrf(client, "/admin/users")
    res = client.post("/admin/users/%d/status" % admin_id, data={
        "csrf_token": token,
        "action": "disable",
    }, follow_redirects=True)

    assert b"cannot change the status of your own account" in res.data
    with app.app_context():
        assert User.query.get(admin_id).status == "active"


def test_hiding_reported_routine_removes_it_from_discovery(client, app):
    owner = make_user(app, "owner@example.com")
    routine_id = make_routine(app, owner, title="Reported plan")
    reporter = make_user(app, "reporter@example.com")
    report_id = make_report(app, routine_id, reporter)

    admin_login(client, app)
    token = csrf(client, "/admin/reports")
    res = client.post("/admin/reports/%d/hide" % report_id, data={
        "csrf_token": token,
    }, follow_redirects=True)
    assert b"Routine hidden" in res.data

    member_client = app.test_client()
    login(member_client, email="reporter@example.com")
    assert b"Reported plan" not in member_client.get("/discover").data

    with app.app_context():
        assert WorkoutRoutine.query.get(routine_id).moderation == "hidden"
        assert RoutineReport.query.get(report_id).status == "resolved"
        assert AdminAction.query.filter_by(action="routine_hidden").count() == 1


def test_dismissing_report_keeps_routine_visible(client, app):
    owner = make_user(app, "owner2@example.com")
    routine_id = make_routine(app, owner, title="Innocent plan")
    reporter = make_user(app, "reporter2@example.com")
    report_id = make_report(app, routine_id, reporter)

    admin_login(client, app)
    token = csrf(client, "/admin/reports")
    res = client.post("/admin/reports/%d/dismiss" % report_id, data={
        "csrf_token": token,
    }, follow_redirects=True)
    assert b"Report dismissed" in res.data

    member_client = app.test_client()
    login(member_client, email="reporter2@example.com")
    assert b"Innocent plan" in member_client.get("/discover").data

    with app.app_context():
        assert WorkoutRoutine.query.get(routine_id).moderation == "visible"
        assert RoutineReport.query.get(report_id).status == "dismissed"


def test_restored_routine_returns_to_discovery(client, app):
    owner = make_user(app, "owner3@example.com")
    routine_id = make_routine(app, owner, title="Restored plan")
    reporter = make_user(app, "reporter3@example.com")
    report_id = make_report(app, routine_id, reporter)

    admin_login(client, app)
    token = csrf(client, "/admin/reports")
    client.post("/admin/reports/%d/hide" % report_id,
                data={"csrf_token": token}, follow_redirects=True)

    token = csrf(client, "/admin/reports")
    res = client.post("/admin/routines/%d/restore" % routine_id, data={
        "csrf_token": token,
    }, follow_redirects=True)
    assert b"Routine restored" in res.data

    member_client = app.test_client()
    login(member_client, email="reporter3@example.com")
    assert b"Restored plan" in member_client.get("/discover").data

    with app.app_context():
        assert WorkoutRoutine.query.get(routine_id).moderation == "restored"
