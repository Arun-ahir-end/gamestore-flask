import os
from flask import Flask, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, 
    UserMixin, 
    login_user, 
    current_user, 
    login_required, 
    logout_user
)
from werkzeug.security import generate_password_hash, check_password_hash

# Initialize extensions globally without binding to app yet (good practice)
db = SQLAlchemy()
login_manager = LoginManager()

# --- 1. USER MODEL (Database Table Structure) ---
class User(db.Model, UserMixin):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

# --- 2. HELPER FUNCTIONS ---

def get_flashed_messages():
    """Extracts and formats flash messages for the simple HTML string templates."""
    messages = session.pop('_flashes', [])
    return '<br>'.join([msg[1] for msg in messages])

@login_manager.user_loader
def load_user(user_id):
    """Callback for Flask-Login to load user from session ID."""
    return db.session.get(User, int(user_id))

# --- 3. APPLICATION FACTORY ---

def create_app():
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'default_dev_secret_key')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
        'DATABASE_URL', 
        'sqlite:///site.db'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Initialize Extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'login'
    login_manager.login_message_category = 'warning'

    # Register Routes
    # We define the routes as nested functions or blueprints here for a cleaner structure
    
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            status = f"Logged in as: {current_user.username}"
            action = '<a href="/logout" class="text-red-500 hover:text-red-700">Logout</a>'
        else:
            status = "You are not logged in."
            action = ('<a href="/login" class="text-blue-500 hover:text-blue-700">Login</a> | '
                      '<a href="/signup" class="text-green-500 hover:text-green-700">Signup</a>')

        return f"""
        <div style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
            <h1 style="color: #333;">Welcome to the Persistent Flask App!</h1>
            <p style="font-size: 1.2em;">{status}</p>
            <p style="margin-top: 20px;">{action}</p>
            <div style="margin-top: 30px; padding: 15px; background-color: #f4f4f4; border-radius: 8px;">
                <p>DB Connection: <strong>{ 'PostgreSQL (Render)' if 'postgres' in app.config['SQLALCHEMY_DATABASE_URI'] else 'SQLite (Local)' }</strong></p>
                <p>Data will persist via SQLAlchemy.</p>
            </div>
            <p style="color: red;">{request.args.get('flash', '')}</p>
        </div>
        """

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():
        messages = get_flashed_messages()
        
        if request.method == 'POST':
            username = request.form.get('username')
            email = request.form.get('email')
            password = request.form.get('password')

            if not username or not email or not password:
                flash('All fields are required.', 'danger')
                return redirect(url_for('signup'))
            
            # Query the database for an existing user with the same username
            existing_user = db.session.execute(db.select(User).filter_by(username=username)).scalar_one_or_none()
            
            if existing_user:
                flash('Username already taken.', 'danger')
                return redirect(url_for('signup'))

            # Create, hash, and save the new user
            new_user = User(username=username, email=email)
            new_user.set_password(password)

            try:
                db.session.add(new_user)
                db.session.commit()
                flash('Account created successfully! Please log in.', 'success')
                return redirect(url_for('login'))
            except Exception as e:
                db.session.rollback()
                # Use logging in a real app, but for simplicity, flash the error
                flash(f'An internal database error occurred.', 'danger')
                return redirect(url_for('signup'))

        return f"""
        <div style="font-family: Arial, sans-serif; max-width: 400px; margin: 50px auto; padding: 20px; border: 1px solid #ccc; border-radius: 8px;">
            <h2 style="text-align: center;">Signup</h2>
            {f'<div style="color: red; text-align: center; margin-bottom: 15px;">{messages}</div>' if messages else ''}
            <form method="POST">
                <label for="username">Username:</label><br>
                <input type="text" id="username" name="username" required style="width: 100%; padding: 8px; margin-bottom: 10px; border: 1px solid #ddd; border-radius: 4px;"><br>
                
                <label for="email">Email:</label><br>
                <input type="email" id="email" name="email" required style="width: 100%; padding: 8px; margin-bottom: 10px; border: 1px solid #ddd; border-radius: 4px;"><br>

                <label for="password">Password:</label><br>
                <input type="password" id="password" name="password" required style="width: 100%; padding: 8px; margin-bottom: 20px; border: 1px solid #ddd; border-radius: 4px;"><br>
                
                <button type="submit" style="width: 100%; padding: 10px; background-color: #4CAF50; color: white; border: none; border-radius: 4px; cursor: pointer;">Register</button>
            </form>
            <p style="text-align: center; margin-top: 15px;">Already have an account? <a href="/login">Login here</a></p>
        </div>
        """

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        messages = get_flashed_messages()
        
        if current_user.is_authenticated:
            return redirect(url_for('index'))

        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')

            user = db.session.execute(db.select(User).filter_by(username=username)).scalar_one_or_none()

            if user and user.check_password(password):
                login_user(user)
                flash('Logged in successfully.', 'success')
                return redirect(url_for('index'))

            else:
                flash('Invalid username or password.', 'danger')
                return redirect(url_for('login'))

        return f"""
        <div style="font-family: Arial, sans-serif; max-width: 400px; margin: 50px auto; padding: 20px; border: 1px solid #ccc; border-radius: 8px;">
            <h2 style="text-align: center;">Login</h2>
            {f'<div style="color: red; text-align: center; margin-bottom: 15px;">{messages}</div>' if messages else ''}
            <form method="POST">
                <label for="username">Username:</label><br>
                <input type="text" id="username" name="username" required style="width: 100%; padding: 8px; margin-bottom: 10px; border: 1px solid #ddd; border-radius: 4px;"><br>
                
                <label for="password">Password:</label><br>
                <input type="password" id="password" name="password" required style="width: 100%; padding: 8px; margin-bottom: 20px; border: 1px solid #ddd; border-radius: 4px;"><br>
                
                <button type="submit" style="width: 100%; padding: 10px; background-color: #007BFF; color: white; border: none; border-radius: 4px; cursor: pointer;">Log In</button>
            </form>
            <p style="text-align: center; margin-top: 15px;">Don't have an account? <a href="/signup">Sign up here</a></p>
        </div>
        """

    @app.route('/logout')
    @login_required 
    def logout():
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('index', flash='You have been logged out.'))
        
    return app

# --- 4. EXECUTION ---

# Create the application instance
app = create_app()

if __name__ == '__main__':
    # Context required to access app configuration for local testing
    with app.app_context():
        # NOTE: You only need to run db.create_all() the first time 
        # to set up your tables on the database.
        # db.create_all() 
        pass
    app.run(debug=True)