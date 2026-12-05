from app import create_app
from app.extensions import db
from app.models import FoodItem, Profile, User, WorkoutRoutine

FOODS = [

    ("White rice, cooked", "cup (158g)", 205),
    ("Brown rice, cooked", "cup (195g)", 216),
    ("Baladi bread", "loaf (60g)", 160),
    ("Pasta, cooked", "cup (140g)", 220),
    ("Chicken breast, grilled", "100g", 165),
    ("Beef, cooked", "100g", 250),
    ("Eggs, boiled", "piece (50g)", 78),
    ("Foul medames", "cup (170g)", 187),
    ("Falafel (taameya)", "piece (17g)", 57),
    ("Lentil soup", "cup (240g)", 140),
    ("Potatoes, boiled", "100g", 87),
    ("French fries", "100g", 312),
    ("Tomatoes", "piece (123g)", 22),
    ("Cucumber", "piece (200g)", 30),
    ("Banana", "piece (118g)", 105),
    ("Apple", "piece (182g)", 95),
    ("Orange", "piece (131g)", 62),
    ("Dates", "piece (7g)", 20),
    ("Milk, whole", "cup (244g)", 149),
    ("Yogurt, plain", "cup (245g)", 154),
    ("White cheese, light", "30g", 70),
    ("Feta cheese", "30g", 75),
    ("Honey", "tablespoon (21g)", 64),
    ("Olive oil", "tablespoon (14g)", 119),
    ("Koshari", "plate (300g)", 550),
    ("Shawarma, chicken", "sandwich (200g)", 400),
    ("Pizza, cheese", "slice (107g)", 285),
    ("Orange juice", "cup (248g)", 112),
]

DEMO_EMAIL = "demo@nexus.local"
DEMO_PASSWORD = "demo1234"
COACH_EMAIL = "coach@nexus.local"
COACH_PASSWORD = "coach1234"
ADMIN_EMAIL = "admin@nexus.local"
ADMIN_PASSWORD = "admin1234"

DEMO_ROUTINE_STEPS = [
    "Warm-up walk - 5 minutes",
    "Bodyweight squats - 3 sets of 12",
    "Push-ups - 3 sets of 10",
    "Plank - 3 x 30 seconds",
    "Stretching - 5 minutes",
]

COACH_ROUTINE_STEPS = [
    "Treadmill intervals - 6 x 2 minutes",
    "Goblet squats - 3 sets of 15",
    "Dumbbell rows - 3 sets of 12",
    "Cool-down walk - 8 minutes",
]


def _make_user(email, password, display_name, role="member",
               calorie_target=None):
    account = User(email=email, role=role, status="active")
    account.set_password(password)
    account.profile = Profile(display_name=display_name,
                              daily_calorie_target=calorie_target)
    db.session.add(account)
    db.session.flush()
    return account


def _make_routine(owner, title, description, steps, published):
    routine = WorkoutRoutine(owner_id=owner.id, title=title,
                             description=description, published=published,
                             moderation="visible")
    routine.set_steps(steps)
    db.session.add(routine)
    return routine


def seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        added = 0
        for name, unit, kcal in FOODS:
            exists = FoodItem.query.filter_by(name=name).first()
            if not exists:
                db.session.add(FoodItem(name=name, serving_unit=unit,
                                        calories_per_unit=kcal,
                                        is_active=True))
                added += 1

        if not User.query.filter_by(email=DEMO_EMAIL).first():
            demo = _make_user(DEMO_EMAIL, DEMO_PASSWORD, "Demo Member",
                              calorie_target=2200)
            _make_routine(demo, "Beginner full body",
                          "A short routine for home, no equipment needed.",
                          DEMO_ROUTINE_STEPS, published=True)

        if not User.query.filter_by(email=COACH_EMAIL).first():
            coach = _make_user(COACH_EMAIL, COACH_PASSWORD, "Coach Salma",
                               calorie_target=2000)
            _make_routine(coach, "Cardio and strength circuit",
                          "Alternate cardio bursts with light strength work.",
                          COACH_ROUTINE_STEPS, published=True)

        if not User.query.filter_by(email=ADMIN_EMAIL).first():
            _make_user(ADMIN_EMAIL, ADMIN_PASSWORD, "Site Administrator",
                       role="admin")

        db.session.commit()
        print("Seeded %d new food items." % added)
        print("Member account: %s / %s" % (DEMO_EMAIL, DEMO_PASSWORD))
        print("Second member: %s / %s" % (COACH_EMAIL, COACH_PASSWORD))
        print("Administrator: %s / %s" % (ADMIN_EMAIL, ADMIN_PASSWORD))


if __name__ == "__main__":
    seed()
