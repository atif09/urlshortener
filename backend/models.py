from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import string
import random
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt()

db = SQLAlchemy()

def generate_short_code():
    characters = string.ascii_letters + string.digits
    return ''.join(random.choice(characters) for _ in range(6))

def check_password(hashed_password, password):
  return bcrypt.check_password_hash(hashed_password, password)

def hash_password(password):
  return bcrypt.generate_password_hash(password).decode('utf-8')

class User(db.Model):
  __tablename__='users'
  id = db.Column(db.Integer, primary_key=True)
  email = db.Column(db.String(120), unique=True, nullable=False)
  password_hash = db.Column(db.String(248), nullable=False)
  created_at = db.Column(db.DateTime, default=datetime.utcnow)

  urls = db.relationship('URL', backref='user', lazy=True, cascade='all, delete-orphan')

  def to_dict(self):
    return {
      'id': self.id,
      'email': self.email,
      'created_at': self.created_at.isoformat()
    }
  
class URL(db.Model):
  __tablename__='urls'
  id = db.Column(db.Integer, primary_key=True)
  original_url = db.Column(db.String(2048), nullable=False)
  short_code = db.Column(db.String(24), unique=True, nullable=False)
  created_at = db.Column(db.DateTime, default=datetime.utcnow)
  expires_at = db.Column(db.DateTime, nullable=True)
  
  user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

  clicks = db.relationship('Click', backref='url', lazy=True, cascade='all, delete-orphan')

  def to_dict(self):
    return {
      'id': self.id,
      'original_url': self.original_url,
      'short_code': self.short_code,
      'created_at': self.created_at.isoformat(),
      'expires_at': self.expires_at.isoformat() if self.expires_at else None,
      'user_id': self.user_id
    }
  
class Click(db.Model):
  __tablename__='clicks'
  id = db.Column(db.Integer, primary_key = True)
  clicked_at = db.Column(db.DateTime, default=datetime.utcnow)
  ip_address = db.Column(db.String(45), nullable=False)
  user_agent = db.Column(db.String(512), nullable=False)
  referrer = db.Column(db.String(2048), nullable=True)
  
  url_id = db.Column(db.Integer, db.ForeignKey('urls.id'), nullable=False)


  def to_dict(self):
    return {
      'id': self.id,
      'clicked_at': self.clicked_at.isoformat(),
      'ip_address': self.ip_address,
      'user_agent': self.user_agent,
      'referrer': self.referrer,
      'url_id': self.url_id
    }
  