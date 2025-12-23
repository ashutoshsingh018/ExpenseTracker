from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

# Initialize SQLAlchemy instance
db = SQLAlchemy()

# --- Database Models ---

class User(UserMixin, db.Model):
    """
    User model for authentication and expense tracking.
    UserMixin adds properties like is_authenticated, is_active, get_id().
    """
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False) # Stores the hashed password
    
    # Relationship to expenses: allows accessing user.expenses
    # expenses = db.relationship('Expense', backref='user', lazy=True)

class Category(db.Model):
    """
    Category model for grouping expenses (e.g., Food, Travel, Bills, Income).
    """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    
    # Relationship to expenses: allows accessing category.expenses

class Expense(db.Model):
    """
    Expense model to record individual transactions.
    """
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)

    # Relationships
    user = db.relationship('User', backref=db.backref('expenses', lazy=True))
    category = db.relationship('Category', backref=db.backref('categorized_expenses', lazy=True))

    def __repr__(self):
        return f"Expense('{self.title}', {self.amount})"
