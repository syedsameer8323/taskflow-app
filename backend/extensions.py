"""
extensions.py — Shared Flask extensions (avoids circular imports)
"""
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager

db = SQLAlchemy()
jwt = JWTManager()