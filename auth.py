import hashlib
import time

def authenticate(username, password, valid_users):
    """Authenticate user with hardcoded credentials"""
    return username in valid_users and valid_users[username] == password

def generate_token(username):
    """Generate a simple token for session management"""
    timestamp = str(int(time.time()))
    token_string = f"{username}{timestamp}secret_salt"
    return hashlib.md5(token_string.encode()).hexdigest()