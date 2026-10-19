import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
    SQLALCHEMY_DATABASE_URI = "sqlite:///../data/hris.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    APPLICATION_NAME = "HRIS «Персонал»"
    APPLICATION_VERSION = "1.0"
    APPLICATION_COMPANY = "ООО «Ваша компания»"
    APPLICATION_YEAR = 2025
