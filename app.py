from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from models import db, User, Category, Expense # Import models and db instance

# --- App Setup ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'mysecretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///expense.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False 
db.init_app(app)

# --- Login Manager Setup ---
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    """Callback to reload the user object from the user ID stored in the session."""
    return User.query.get(int(user_id))

# Initialize database and default categories
with app.app_context():
    db.create_all()
    # Populate default categories if the table is empty
    if not Category.query.first():
        default_categories = ['Food', 'Travel', 'Shopping', 'Bills', 'Income', 'Other']
        db.session.add_all([Category(name=name) for name in default_categories])
        db.session.commit()

# --- Routes ---

@app.route('/')
def home():
    """Redirects authenticated users to the dashboard, others to login."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

# ---------- Authentication ----------

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Handles user registration."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form.get('confirm_password')

        if password != confirm_password:
            flash('Passwords do not match!', 'error')
            return render_template('register.html')
            
        hashed_password = generate_password_hash(password, method='scrypt')
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists!', 'error')
        else:
            user = User(username=username, password=hashed_password)
            db.session.add(user)
            db.session.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
            
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles user login."""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """Logs out the current user."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ---------- Dashboard and Filtering ----------

@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    """Displays the dashboard, filtered by category and/or month."""
    category_id = request.args.get('category')
    month_year = request.args.get('month') # Format YYYY-MM

    # Base query for user's expenses
    query = Expense.query.filter_by(user_id=current_user.id)

    # 1. Apply Category Filter
    if category_id and category_id.isdigit() and int(category_id) > 0:
        query = query.filter_by(category_id=int(category_id))
    
    # 2. Apply Month/Year Filter
    selected_month_display = "All Time"
    if month_year:
        try:
            year, month = map(int, month_year.split('-'))
            # Filter by both year and month
            query = query.filter(
                db.extract('year', Expense.date) == year,
                db.extract('month', Expense.date) == month
            )
            selected_month_display = datetime(year, month, 1).strftime('%B %Y')
        except ValueError:
            flash("Invalid month format provided. Showing all time.", 'warning')

    # Fetch expenses and calculate total for the filtered view
    expenses = query.order_by(Expense.date.desc()).all()
    total = sum(exp.amount for exp in expenses)

    # --- Monthly Breakdown (for the charts/list on the left, based on the filter) ---
    breakdown_query = db.session.query(
        Category.name,
        db.func.sum(Expense.amount).label('total')
    ).join(Expense).filter(Expense.user_id == current_user.id)
    
    if month_year:
        try:
            year, month = map(int, month_year.split('-'))
            breakdown_query = breakdown_query.filter(
                db.extract('year', Expense.date) == year,
                db.extract('month', Expense.date) == month
            )
        except ValueError:
            pass 

    monthly_summary = breakdown_query.group_by(Category.name).order_by(db.desc('total')).all()
    monthly_total_spent = sum(item.total for item in monthly_summary)


    all_categories = Category.query.all()
    today_date = datetime.now().strftime('%Y-%m-%d')

    return render_template('dashboard.html', 
        expenses=expenses, 
        categories=all_categories, 
        total=total, 
        monthly_summary=monthly_summary,
        monthly_total_spent=monthly_total_spent,
        selected_category_id=category_id,
        selected_month=month_year,
        selected_month_display=selected_month_display,
        today_date=today_date
    )

# ---------- Add and Delete ----------

@app.route('/add', methods=['POST'])
@login_required
def add_expense():
    """Adds a new expense transaction."""
    try:
        title = request.form['title']
        amount = abs(float(request.form['amount']))
        category_id = int(request.form['category'])
        date_str = request.form.get('date')
        
        expense_date = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
        
        expense = Expense(title=title, amount=amount, date=expense_date, user_id=current_user.id, category_id=category_id)
        db.session.add(expense)
        db.session.commit()
        flash(f'Added transaction: {title} (${amount:.2f})', 'success')
    except Exception as e:
        flash(f'Error adding transaction: {e}', 'error')
    
    # Preserve the current month filter when redirecting
    return redirect(url_for('dashboard', month=request.form.get('current_month_filter')))

@app.route('/delete/<int:id>')
@login_required
def delete_expense(id):
    """Deletes an expense transaction by ID if it belongs to the current user."""
    exp = Expense.query.get_or_404(id)
    if exp.user_id == current_user.id:
        db.session.delete(exp)
        db.session.commit()
        flash('Transaction deleted.', 'info')
    else:
        flash('Permission denied.', 'error')
    
    # Preserve the month filter when redirecting
    return redirect(url_for('dashboard', month_filter=request.args.get('month_filter')))

if __name__ == '__main__':
    # Running directly will start the Flask server
    app.run(debug=True,port=4848)
