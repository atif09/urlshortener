import pytest
import json
import uuid
from app import app, db
from models import User, URL, Click

@pytest.fixture
def client():
  app.config['TESTING'] = True
  app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
  with app.app_context():
    db.create_all()
    yield app.test_client()
    db.session.remove()
    db.drop_all()


@pytest.fixture
def auth_token(client):
  email = f'test{uuid.uuid4()}@example.com'
  password=f'password{uuid.uuid4()}'

  signup_response = client.post('/signup', json = {
    'email': email,
    'password': password
  })

  assert signup_response.status_code == 201

  login_response = client.post('/login', json = {
    'email': email,
    'password': password
  })

  assert login_response.status_code == 200

  login_data = login_response.get_json()
  token = login_data['access_token']

  return token

@pytest.fixture
def second_user_token(client):
  email = f'email{uuid.uuid4()}@example.com'
  password = f'password{uuid.uuid4()}'

  signup_response = client.post('/signup', json = {
    'email': email,
    'password': password
  })
  assert signup_response.status_code == 200

  login_response = client.post('/login', json = {
    'email': email,
    'password': password
  })

  assert login_response.status_code == 200

  login_data = login_response.get_json()
  return  login_data['access_token']


def test_signup_success(client):
  email = f'test{uuid.uuid4()}@example.com'
  password = f'password{uuid.uuid4()}'

  response = client.post('/signup', json = {
    'email': email,
    'password': password
  })

  assert response.status_code == 200

  data = response.get_json()

  assert 'message' in data

  assert 'successfully' in data['message'].lower()

def test_signup_existing_email(client):
  email = f'test{uuid.uuid4()}@example.com'
  password = f'password{uuid.uuid4()}'

  response = client.post('/signup', json = {
    'email': email,
    'password': f'newpassword{uuid.uuid4()}' # diff password because mail already exists
  })

  assert response.status_code == 409

def test_signup_missing_email(client):
  response = client.post('/signup', json = {
    'password': 'somepassword'
  })

  assert response.status_code == 400

def test_signup_missing_password(client):
  response = client.post('/signup', json = {
    'email': f'test{uuid.uuid4()}@example.com'
  })

  assert response.status_code == 400


def test_login_success(client, auth_token):

  assert isinstance(auth_token, str)
  assert len(auth_token) > 0

def test_login_invalid_password(client):

  email = f'test{uuid.uuid4()}@example.com'

  correct_password = f'password{uuid.uuid4()}'

  client.post('/auth/signup', json = {
    'email': email,
    'password': correct_password
  })

  response = client.post('/login', json = {
    'email': email,
    'password': f'wrongpassword{uuid.uuid4()}'
  })

  assert response.status_code == 401

def test_login_nonexistent_user(client):
  response = client.post('/auth/login', json = {
    'email': f'nonexistent{uuid.uuid4()}@example.com',
    'password': 'somepassword'
  })

  assert response.status_code == 401

def test_login_missing_email(client):

  response = client.post('/auth/login', json = {
    'password': 'somepassword'
  })

  assert response.status_code == 400


def test_create_url_success(client, auth_token):

  original_url = f'https://example.com/{uuid.uuid4()}'

  response = client.post('/urls',
                         json = {'url': original_url},
                         headers = {'Authorization': f'Bearer {auth_token}'})
  
  assert response.status_code == 201
  data = response.get_json()

  assert 'short_url' in data
  assert 'short_code' in data
  
  assert len(data['short_code']) > 0

def test_create_url_no_auth(client):
  response = client.post('/urls', json = {
    'url': 'https://ex.com'
  })
  assert response.status_code == 401

def test_create_url_invalid_token(client):
  response = client.post('/urls', 
                         json = {'url': 'https://ex.com'},
                         headers={"Authorization": "Bearer invalid_token"})
  
  assert response.status_code == 401

def test_create_url_no_scheme(client, auth_token):
  response = client.post('/urls', 
                         json = {'url': 'ex.com'},
                         headers={'Authorization': f'Bearer {auth_token}'})
  
  assert response.status_code == 400

def test_create_url_invalid_scheme(client, auth_token):
  response = client.post('/urls', 
                         json = {'url': 'www.ex.com'},
                         headers={'Authorization': f'Bearer {auth_token}'})

  assert response.status_code == 400

def test_create_url_missing_field(client, auth_token):
  response = client.post('/urls',
                         json = {},
                         headers = {'Authorization': f'Bearer {auth_token}'})
  
  assert response.status_code == 400

def test_create_url_empty_string(client, auth_token):
  response = client.post('/urls', 
                         json = {'url': ''},
                         headers = {'Authorization': f'Bearer {auth_token}'})
  
  assert response.status_code == 400

def test_create_url_short_code_format(client, auth_token):
  response = client.post('/urls', 
                         json = {'url': 'https://example.com'},
                         headers = {'Authorization': f'Bearer {auth_token}'})
  
  assert response.status_code == 201

  data = response.get_json()

  short_code = data['short_code']

  assert len(short_code) == 6

  assert short_code.isalnum()

def test_create_url_uniqueness(client, auth_token):
  url = 'https://example.com'

  response1 = client.post('/urls',
                          json = {'url': url},
                          headers = {'Authorization': f'Bearer {auth_token}'}) 
  assert response1.status_code == 201
  data1 = response1.get_json()


  short_code1=data1['short_code']

  response2 = client.post('/urls', 
                          json = {'url': url},
                          headers = {'Authorization': f'Bearer {auth_token}'}) 

  assert response2.status_code == 201
  data2 = response2.get_json()

  short_code2 = data2['short_code']

  assert short_code1 != short_code2


def test_list_urls_empty(client, auth_token):
  response = client.get('/urls', 
                        headers = {'Authorization': f'Bearer {auth_token}'})

  assert response.status_code == 200
  data = response.get_json()
  assert 'urls' in data
  assert len(data['urls']) == 0


def test_list_urls_with_data(client, auth_token):
  client.post('/urls',
              json = {'url': 'https://example1/com'},
              headers = {'Authorization': f'Bearer {auth_token}'})

  client.post('/urls',
              json = {'url': 'https://example2/com'},
              headers = {'Authorization': f'Bearer {auth_token}'})
  response = client.get('/urls',
                        headers = {'Authorization': f'Bearer {auth_token}'})
  assert response.status_code == 200
  data = response.get_json()

  assert len(data['urls']) == 2

def test_list_urls_no_auth(client):
  response = client.get('/urls')

  assert response.status_code == 401

def test_list_urls_pagination(client, auth_token):
  for _ in range(5):
    client.post('/urls',
                json={'url': f'https://example{_}/com'},
                headers =   {'Authorization': f'Bearer {auth_token}'}
                )

  response = client.get('/urls?page=1&per_page=2',
                        headers = {'Authorization': f'Bearer {auth_token}'}
                        )
  assert response.status_code == 200
  data = response.get_json()

  assert len(data['urls']) == 2
  assert 'has_next' in data


def test_list_urls_page_two(client, auth_token):
  for _ in range(5):
    client.post('/urls', 
                json = {'url': f'https://example{_}/com'},
                headers = {'Authorization': f'Bearer {auth_token}'}
                )
    response = client.get('/urls?page=2&per_page=2',
                          headers = {'Authorization': f'Bearer {auth_token}'}
                          )
    assert response.status_code == 200
    data = response.get_json()

    assert len(data['urls']) > 0

def test_list_urls_invalid_page(client, auth_token):
  client.psot('/urls',
              json = {'url': 'https://example.com'},
              headers = {'Authorization': f'Bearer {auth_token}'}
              )
  
  response = client.get('/urls?page=999&per_page=10',
                        headers = {'Authorization': f'Bearer {auth_token}'}
                        )
  
  assert response.status_code == 200
  data = response.get_json()

  assert len(data['urls']) == 0


def test_list_urls_isolation(client, auth_token, second_user_token):
  client.post('/urls',
              json = {'url': 'https://example1/com'},
              headers = {'Authorization': f'Bearer {auth_token}'}
              )
  
  client.post('/urls',
              json = {'url': 'https://example2/com'},
              headers = {'Authorization': f'Bearer {second_user_token}'}
              )
  

  response = client.get('/urls',
                        headers = {'Authorization': f'Bearer {auth_token}'}
                        )
  
  assert response.status_code == 200
  data = response.get_json()

  assert len(data['urls']) == 1
  assert 'user1-example.com' in data['urls'][0]['original_url']


def test_redirect_success(client, auth_token):
  create_response = client.post('/urls',
                                json = {'url': 'https://example.com'},
                                headers = {'Authorization': f'Bearer {auth_token}'}
                                
                                )
  
  short_code = create_response.get_json()['short_code']
  
  response = client.get(f'{short_code}')

  assert response.status_code == 302
  assert 'Location' in response.headers
  assert 'example.com' in response.headers['Location']


def test_redirect_nonexistent_code(client):
  response = client.get('/nonexistentshortcode')

  assert response.status_code == 404

def test_redirect_records_click(client, auth_token):
  create_response = client.post('/urls',
                                json = {'url': 'https://example.com'},
                                headers = {'Authorization': f'Bearer {auth_token}'}
                                
                                
                                )

  short_code = create_response.get_json()['short_code']

  response = client.get(f'/{short_code}')

  assert response.status_code == 302

  assert response.status_code == 302

def test_full_workflow(client, auth_token):
  
  create_response = client.post('/urls',
                                json = {'url': 'https://example.com'},
                                headers = {'Authorization': f'Bearer {auth_token}'}
                                
                                
                                )
  assert create_response.status_code == 201
  short_code = create_response.get_json()['short_code']

  for _ in range(3):
    redirect_response = client.get(f'/{short_code}')
    assert redirect_response.status_code == 302

  list_response = client.get('/urls',
                             headers = {'Authorization': f'Bearer {auth_token}'}
                              )
  assert list_response.status_code == 200
  data = list_response.get_json()
  assert len(data['urls']) >= 1

  created_url = data['urls'][0]
  assert 'github.com' in created_url['original_url']
  assert created_url['short_code'] == short_code