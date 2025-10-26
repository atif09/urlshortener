from flask import Flask, jsonify, request, redirect
from models import User, URL, Click, db, bcrypt, generate_short_code
from auth import token_required
from datetime import datetime, timedelta
from auth import auth_bp


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///url_shortener.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.config['SECRET_KEY'] = 'your_secret_key'
app.config['TOKEN_EXPIRATION_SECONDS'] = 36000

app.config['BASE_URL'] = 'http://localhost:5000/'
app.config['MAX_GENERATE_ATTEMPTS'] = 5

db.init_app(app)
bcrypt.init_app(app)


@app.route('/urls', methods=['POST'])
@token_required
def create_url(user_id):
  data = request.get_json()

  if 'original_url' not in data:
    return jsonify({'message': 'Original URL is required'}), 400
  
  if not data['original_url'] or data['original_url'].strip() == '':
    return jsonify({'message': 'Original URL cannot be empty'}), 400

  if not data['original_url'].startswith('https://') and not data['original_url'].startswith('http://'):
    return jsonify({'message': 'Original URL must start with http:// or https://'}), 400
  
  max_attempts = 5
  short_code = None
  for attempt in range(max_attempts):
    candidate = generate_short_code()

    existing = URL.query.filter_by(short_code=candidate).first()
    if not existing:
      short_code = candidate
      break

  
  if not short_code:
    return jsonify({'message': 'Could not generate a unique short code, please try again'}), 500
  
  url = URL(
    original_url = data['original_url'],
    short_code = short_code,
    user_id = user_id
  )
  try:

    db.session.add(url)
    db.session.commit()
  except Exception as e:
    db.session.rollback()
    return jsonify({'message': 'Database error: ' + str(e)}), 500

  return jsonify({
    'message': 'URL shortened successfully',
    'url': url.to_dict()
  }), 201

@app.route('/<short_code>')
def redirect_to_url(short_code):

  url = User.query.filter_by(short_code=short_code).first()

  if not url:
    return jsonify({'message': 'Short URL not found'}), 404
  
  if url.expires_at and url.expires_at < datetime.utcnow():
    return jsonify({'message': 'Short URL has expired'}), 410
  
  ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)
  user_agent = request.headers.get('User-Agent', '')
  referer = request.headers.get('Referer', '')

  click = Click(
    url_id = url.id,
    ip_address = ip_address,
    user_agent = user_agent,
    referrer = referer
  )
  try:
    db.session.add(click)
    db.session.commit()

  except Exception as e:
    db.session.rollback()
    return jsonify({'message': 'Database error: ' + str(e)}), 500

  return redirect(url.original_url, code=302)


@app.route('/urls', methods=['GET'])
@token_required
def list_urls(user_id):
  try:
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))

  except ValueError:
    return jsonify({'message': 'Invalid pagination parameters'}), 400
  
  if page < 1 or per_page < 1:
    return jsonify({'message': 'Page and per_page must be positive integers'}), 400
  per_page = min(per_page, 100)

  pagination = URL.query.filter_by(user_id=user_id).order_by(URL.created_at.desc()).paginate(page, per_page, error_out=False)

  base = app.config.get('BASE_URL', 'https://localhost:5000/').rstrip('/')

  urls = []
  for u in pagination.items:
    urls.append({
      'id': u.id,
      'original_url': u.original_url,
      'short_code': u.short_code,
      'short_url': f"{base}/{u.short_code}",
      'created_at': u.created_at.isoformat(), 
      'expires_at': u.expires_at.isoformat() if u.expires_at else None,
      'user_id': u.user_id
    })

  return jsonify({
    'total': pagination.total,
    'pages': pagination.pages,
    'page': pagination.page,
    'per_page': pagination.per_page,
    'has_next': pagination.has_next,
    'has_prev': pagination.has_prev,
    'urls': urls
  }), 200

@app.route('/urls/<int:url_id>/clicks', methods=['GET'])
@token_required
def get_clicks(user_id, url_id):

  url = URL.query.filter_by(id=url_id, user_id=user_id).first()
  if not url:
    return jsonify({'message': 'URL not found'}), 404
  
  try:
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 10))

  except ValueError:
    return jsonify({'message': 'Invalid pagination parameters'}), 400
  
  if page < 1 or per_page < 1:
    return jsonify({'message': 'Page and per_page must be positive integers'}), 400
  
  per_page = min(per_page, 100)

  pagination = Click.query.filter_by(url_id=url_id).order_by(Click.clicked_at.desc()).paginate(page=page, per_page=per_page, error_out = False)

  clicks = []
  for c in pagination.items:
    clicks.append({
      'id': c.id,
      'clicked_at': c.clicked_at.isoformat() if c.clicked_at else None,
      'ip_address': c.ip_address,
      'user_agent': c.user_agent,
      'referrer': c.referrer,
    })

  return jsonify({
    'url_id': url_id,
    'total': pagination.total,
    'page': pagination.page,
    'per_page': pagination.per_page,
    'clicks': clicks
  }), 200

@app.route('/urls/<int:url_id>/stats', methods=['GET'])
@token_required
def get_url_stats(user_id, url_id):

  url = URL.query.filter_by(id=url_id, user_id=user_id).first()
  if not url:
    return jsonify({'message': 'URL not found'}), 404
  
  total_clicks = Click.query.filter_by(url_id=url_id).count()

  first_click = Click.query.filter_by(url_id=url_id).order_by(Click.clicked_at.asc()).first()
  last_click = Click.query.filter_by(url_id=url_id).order_by(Click.clicked_at.desc()).first()

  from sqlalchemy import func
  top_referrers = db.session.query(Click.referrer, func.count(Click.id).label('count')) \
                  .filter_by(url_id=url_id) \
                  .group_by(Click.referrer) \
                  .order_by(func.count(Click.id).desc()) \
                  .limit(10) \
                  .all()

  referrer_data = [{'referrer': r[0], 'count': r[1]} for r in top_referrers]

  return jsonify({
    'url_id': url_id,
    'total_clicks': total_clicks,
    'first_click': first_click.clicked_at.isoformat() if first_click else None,
    'last_click': last_click.clicked_at.isoformat() if last_click else None,
    'top_referrers': referrer_data
  }), 200


@app.route('/urls/<int:url_id>', methods=['DELETE'])
@token_required
def delete_url(user_id, url_id):
  url = URL.query.filter_by(id=url_id, user_id=user_id).first

  if not url:
    return jsonify({'message': 'URL not found'}), 404
  
  try:
    db.session.delete(url)
    db.session.commit()

  except Exception as e:
    db.session.rollback()
    return jsonify({'message': 'Database error: ' + str(e)}), 500
  
  return jsonify({'message': 'URL deleted successfully'}), 200

@app.errorhandler(400)
def bad_request(error):
  return jsonify({'message': 'Bad Request'}), 400

@app.errorhandler(401)
def unauthorized(error):
  return jsonify({'message': 'Unauthorized'}), 401

@app.errorhandler(403)
def forbidden(error):
  return jsonify({'message': 'Forbidden'}), 403

@app.errorhandler(404)
def not_found(error):
  return jsonify({'message': 'Not Found'}), 404

@app.errorhandler(500)
def internal_server_error(error):
  return jsonify({'message': 'Internal Server Error'}), 500

@app.errorhandler(Exception)
def handle_exception(error):
  return jsonify({
    'message': 'An unexpected error occurred: ',
    'error': str(error) if app.config.get('DEBUG') else 'Internal Server Error'
  }), 500

if __name__ == '__main__':
  app.run(debug=True, host='0.0.0.0', port=5000)

