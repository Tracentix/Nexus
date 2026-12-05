import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(basedir, "nexus.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MIN_CALORIE_TARGET = 500
    MAX_CALORIE_TARGET = 10000

    RESET_TOKEN_MINUTES = 30

    MAIL_DELIVERY = os.environ.get("MAIL_DELIVERY", "console")
