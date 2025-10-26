from backend import app
from flask import Blueprint, Flask, jsonify, request, current_app
from models import User, URL, Click, db, bcrypt
from datetime import datetime, timedelta
import jwt
from functools import wraps

auth_bp = Blueprint('auth', __name__)

def token_required(f):
  @wraps(f)
  def decorated(*args, **kwargs):
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
      return jsonify({'message': 'Token is missing!'}), 401
    
    token = auth_header.split(' ')[1]
    try:
      payload = jwt.decode(token, current_app.config['SECRET_KEY'], algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
      return jsonify({'message': 'Token has expired'}), 401
    except jwt.InvalidTokenError:
      return jsonify({'message': 'Invalid token'}), 401
    
    user_id = payload.get('user_id')
    if not user_id:
      return jsonify({'message': 'Invalid token payload'}), 401
    
    user = User.query.get(user_id)
    if not user:
      return jsonify({'message': 'User not found'}), 404
    return f(user_id, *args, **kwargs)
  return decorated

@auth_bp.route('/signup', methods=['POST'])
def signup():
  data = request.get_json()

  if not data or not data.get('email') or not data.get('password'):
    return jsonify({'message': 'Email and password are required'}), 400
  
  existing_user = User.query.filter_by(email=data['email']).first()
  if existing_user:
    return jsonify({'message': 'User already exists'}), 409
  
  hashed_password = bcrypt.generate_password_hash(data['password']).decode('utf-8')

  new_user = User(email=data['email'], password_hash=hashed_password)

  db.session.add(new_user)
  db.session.commit()
  return jsonify({'message': 'User created successfully'}), 201

@auth_bp.route('/login', methods=['POST'])
def login():
  data = request.get_json()

  if not data or not data.get('email') or not data.get('password'):
    return jsonify({'message': 'Email and password are required'}), 400
  
  existing_user = User.query.filter_by(email=data['email']).first()
  if not existing_user or not bcrypt.check_password_hash(existing_user.password_hash, data['password']):
    return jsonify({'message': 'Invalid email or password'}), 401
  
  created_at = datetime.utcnow()
  created_at = datetime.utcnow()
  expiration_seconds = current_app.config.get('TOKEN_EXPIRATION_SECONDS', 36000)
  expiration = created_at + timedelta(seconds=expiration_seconds)
  payload = {
    'user_id': existing_user.id,
    'exp': expiration,
    'iat': created_at
  }
  token = jwt.encode(payload, current_app.config['SECRET_KEY'], algorithm='HS256')
  if isinstance(token, bytes):
    token = token.decode('utf-8')

  return jsonify({
    'access_token': token,
    'token_type': 'Bearer',
    'expires_in': expiration_seconds
  }), 200


  