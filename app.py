from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
import os
import random
import hashlib

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///campus.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Simple authentication without Flask-Login
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    if 'user_id' in session:
        return User.query.get(session['user_id'])
    return None

# User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # student, coordinator, admin
    branch = db.Column(db.String(100), nullable=True)
    phone_number = db.Column(db.String(15), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# OTP Model for password reset
class OTP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phone_number = db.Column(db.String(15), nullable=False)
    otp_code = db.Column(db.String(6), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)

# Opportunity Model
class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    type = db.Column(db.String(50), nullable=False)  # hackathon, workshop, internship, job
    organizer = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    deadline = db.Column(db.String(100), nullable=False)
    is_urgent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Announcement Model
class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default='medium')  # low, medium, high, urgent
    target_audience = db.Column(db.String(50), default='all')
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# Application Model
class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    opportunity_id = db.Column(db.Integer, db.ForeignKey('opportunity.id'), nullable=False)
    application_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    student_notes = db.Column(db.Text, nullable=True)
    
    # Relationship
    student = db.relationship('User', backref=db.backref('applications', lazy=True))
    opportunity = db.relationship('Opportunity', backref=db.backref('applications', lazy=True))

# Application Notification Model
class ApplicationNotification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    coordinator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    application_id = db.Column(db.Integer, db.ForeignKey('application.id'), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    coordinator = db.relationship('User', backref=db.backref('notifications', lazy=True))
    application = db.relationship('Application', backref=db.backref('notifications', lazy=True))

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username, password=password).first()
        
        if user:
            session['user_id'] = user.id
            session['username'] = user.username
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    user = get_current_user()
    
    opportunities = Opportunity.query.filter(
        Opportunity.deadline >= datetime.utcnow().date()
    ).order_by(Opportunity.created_at.desc()).all()
    
    announcements = Announcement.query.filter(
        Announcement.expires_at >= datetime.utcnow()
    ).order_by(Announcement.created_at.desc()).all()
    
    # Get application stats for coordinator/admin
    application_stats = {}
    if user.role in ['coordinator', 'admin']:
        pending_applications = Application.query.filter_by(status='pending').count()
        application_stats = {
            'pending': pending_applications,
            'total': Application.query.count()
        }
    
    return render_template('dashboard.html',
                         opportunities=opportunities,
                         announcements=announcements,
                         application_stats=application_stats,
                         username=user.username,
                         role=user.role,
                         user=user)

@app.route('/opportunities')
@login_required
def opportunities():
    user = get_current_user()
    all_opportunities = Opportunity.query.order_by(Opportunity.created_at.desc()).all()
    return render_template('opportunities.html', opportunities=all_opportunities, username=user.username, role=user.role)

@app.route('/announcements')
@login_required
def announcements():
    user = get_current_user()
    all_announcements = Announcement.query.order_by(Announcement.created_at.desc()).all()
    return render_template('announcements.html', announcements=all_announcements, username=user.username, role=user.role)

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    user = get_current_user()
    if user.role != 'admin':
        return redirect(url_for('dashboard'))
    
    users = User.query.all()
    opportunities = Opportunity.query.all()
    announcements = Announcement.query.all()
    
    return render_template('admin_dashboard.html',
                         users=users,
                         opportunities=opportunities,
                         announcements=announcements,
                         username=user.username,
                         role=user.role)

# Profile Management Routes
@app.route('/profile')
@login_required
def profile():
    user = get_current_user()
    return render_template('profile.html', user=user, username=user.username, role=user.role)

@app.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    user = get_current_user()
    data = request.get_json()
    
    new_username = data.get('username')
    new_phone = data.get('phone_number')
    
    # Check if username already exists (excluding current user)
    existing_user = User.query.filter(User.username == new_username, User.id != user.id).first()
    if existing_user:
        return jsonify({'error': 'Username already exists'}), 400
    
    user.username = new_username
    user.phone_number = new_phone
    
    db.session.commit()
    
    # Update session
    session['username'] = new_username
    
    return jsonify({'message': 'Profile updated successfully!'})

@app.route('/change_password', methods=['POST'])
@login_required
def change_password():
    user = get_current_user()
    data = request.get_json()
    
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if user.password != current_password:
        return jsonify({'error': 'Current password is incorrect'}), 400
    
    user.password = new_password
    db.session.commit()
    
    return jsonify({'message': 'Password changed successfully!'})

# OTP Routes for Password Reset
@app.route('/send_otp', methods=['POST'])
def send_otp():
    data = request.get_json()
    phone_number = data.get('phone_number')
    
    # Find user by phone number
    user = User.query.filter_by(phone_number=phone_number).first()
    if not user:
        return jsonify({'error': 'No account found with this phone number'}), 404
    
    # Generate 6-digit OTP
    otp_code = str(random.randint(100000, 999999))
    
    # In a real application, you would send this OTP via SMS service
    # For demo purposes, we'll just store it and log it
    print(f"📱 OTP for {phone_number}: {otp_code}")
    
    # Delete any existing OTPs for this phone
    OTP.query.filter_by(phone_number=phone_number).delete()
    
    # Create new OTP
    otp = OTP(
        phone_number=phone_number,
        otp_code=otp_code,
        expires_at=datetime.utcnow() + timedelta(minutes=10)
    )
    
    db.session.add(otp)
    db.session.commit()
    
    return jsonify({'message': 'OTP sent successfully!', 'demo_otp': otp_code})

@app.route('/verify_otp', methods=['POST'])
def verify_otp():
    data = request.get_json()
    phone_number = data.get('phone_number')
    otp_code = data.get('otp_code')
    new_password = data.get('new_password')
    
    # Find valid OTP
    otp = OTP.query.filter_by(
        phone_number=phone_number,
        otp_code=otp_code,
        used=False
    ).first()
    
    if not otp:
        return jsonify({'error': 'Invalid OTP'}), 400
    
    if otp.expires_at < datetime.utcnow():
        return jsonify({'error': 'OTP has expired'}), 400
    
    # Find user and update password
    user = User.query.filter_by(phone_number=phone_number).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    user.password = new_password
    otp.used = True
    
    db.session.commit()
    
    return jsonify({'message': 'Password reset successfully!'})

@app.route('/forgot_password')
def forgot_password():
    return render_template('forgot_password.html')

# AI Search Route
@app.route('/ai_search')
@login_required
def ai_search():
    query = request.args.get('q', '').lower()
    all_opportunities = Opportunity.query.all()
    
    # Simple AI-like filtering based on keywords
    filtered_opportunities = []
    for opp in all_opportunities:
        if any(keyword in opp.title.lower() or 
               keyword in opp.description.lower() or 
               keyword in opp.type.lower() or
               keyword in opp.organizer.lower() 
               for keyword in query.split()):
            filtered_opportunities.append({
                'id': opp.id,
                'title': opp.title,
                'type': opp.type,
                'organizer': opp.organizer,
                'description': opp.description,
                'deadline': opp.deadline,
                'is_urgent': opp.is_urgent
            })
    
    return jsonify(filtered_opportunities)

# Create Announcement Route
@app.route('/create_announcement', methods=['POST'])
@login_required
def create_announcement():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'error': 'Access denied'}), 403
    
    data = request.get_json()
    
    announcement = Announcement(
        title=data['title'],
        message=data['message'],
        priority=data['priority'],
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    
    db.session.add(announcement)
    db.session.commit()
    
    return jsonify({'message': 'Announcement created successfully!'})

# Create Opportunity Route
@app.route('/create_opportunity', methods=['POST'])
@login_required
def create_opportunity():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'error': 'Access denied'}), 403
    
    data = request.get_json()
    
    opportunity = Opportunity(
        title=data['title'],
        type=data['type'],
        organizer=data['organizer'],
        description=data['description'],
        deadline=data['deadline'],
        is_urgent=data.get('is_urgent', False)
    )
    
    db.session.add(opportunity)
    db.session.commit()
    
    return jsonify({'message': 'Opportunity created successfully!'})

# Application Routes
@app.route('/apply_opportunity', methods=['POST'])
@login_required
def apply_opportunity():
    user = get_current_user()
    if user.role != 'student':
        return jsonify({'error': 'Only students can apply'}), 403
    
    data = request.get_json()
    opportunity_id = data.get('opportunity_id')
    student_notes = data.get('notes', '')
    
    # Check if already applied
    existing_application = Application.query.filter_by(
        student_id=user.id,
        opportunity_id=opportunity_id
    ).first()
    
    if existing_application:
        return jsonify({'error': 'You have already applied to this opportunity'}), 400
    
    # Create application
    application = Application(
        student_id=user.id,
        opportunity_id=opportunity_id,
        student_notes=student_notes,
        status='pending'
    )
    
    db.session.add(application)
    db.session.commit()
    
    # Create notifications for all coordinators
    coordinators = User.query.filter_by(role='coordinator').all()
    for coordinator in coordinators:
        notification = ApplicationNotification(
            coordinator_id=coordinator.id,
            application_id=application.id
        )
        db.session.add(notification)
    
    db.session.commit()
    
    return jsonify({
        'message': 'Application submitted successfully!',
        'application_id': application.id
    })

@app.route('/get_applications')
@login_required
def get_applications():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'error': 'Access denied'}), 403
    
    applications = Application.query.options(
        db.joinedload(Application.student),
        db.joinedload(Application.opportunity)
    ).order_by(Application.application_date.desc()).all()
    
    applications_data = []
    for app in applications:
        applications_data.append({
            'id': app.id,
            'student_name': app.student.username,
            'student_branch': app.student.branch,
            'opportunity_title': app.opportunity.title,
            'opportunity_type': app.opportunity.type,
            'application_date': app.application_date.strftime('%Y-%m-%d %H:%M'),
            'status': app.status,
            'student_notes': app.student_notes,
            'opportunity_organizer': app.opportunity.organizer
        })
    
    return jsonify(applications_data)

@app.route('/update_application_status', methods=['POST'])
@login_required
def update_application_status():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'error': 'Access denied'}), 403
    
    data = request.get_json()
    application_id = data.get('application_id')
    new_status = data.get('status')
    
    application = Application.query.get(application_id)
    if not application:
        return jsonify({'error': 'Application not found'}), 404
    
    application.status = new_status
    db.session.commit()
    
    return jsonify({'message': f'Application {new_status} successfully!'})

@app.route('/get_notification_count')
@login_required
def get_notification_count():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'count': 0})
    
    unread_count = ApplicationNotification.query.filter_by(
        coordinator_id=user.id,
        is_read=False
    ).count()
    
    return jsonify({'count': unread_count})

@app.route('/mark_notifications_read', methods=['POST'])
@login_required
def mark_notifications_read():
    user = get_current_user()
    if user.role not in ['coordinator', 'admin']:
        return jsonify({'error': 'Access denied'}), 403
    
    ApplicationNotification.query.filter_by(
        coordinator_id=user.id,
        is_read=False
    ).update({'is_read': True})
    
    db.session.commit()
    
    return jsonify({'message': 'Notifications marked as read'})

@app.route('/logout')
@login_required
def logout():
    session.clear()
    return redirect(url_for('index'))

# Initialize database
def init_db():
    with app.app_context():
        db.create_all()
        
        # Create default users if they don't exist
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', password='admin123', role='admin', branch='Administration', phone_number='+1234567890')
            db.session.add(admin)
        
        if not User.query.filter_by(username='coordinator').first():
            coordinator = User(username='coordinator', password='coord123', role='coordinator', branch='Coordination', phone_number='+1234567891')
            db.session.add(coordinator)
        
        if not User.query.filter_by(username='student').first():
            student = User(username='student', password='student123', role='student', branch='Computer Science', phone_number='+1234567892')
            db.session.add(student)
        
        # Add sample opportunities
        if Opportunity.query.count() == 0:
            opportunities = [
                Opportunity(
                    title='AI Hackathon 2024',
                    type='hackathon',
                    organizer='Google',
                    description='Build innovative AI solutions for real-world problems.',
                    deadline='30th Nov 2024',
                    is_urgent=True
                ),
                Opportunity(
                    title='Web Development Workshop',
                    type='workshop',
                    organizer='Microsoft',
                    description='Learn modern web development with React and Node.js.',
                    deadline='15th Dec 2024',
                    is_urgent=False
                ),
                Opportunity(
                    title='Summer Internship Program',
                    type='internship',
                    organizer='Amazon',
                    description='Paid internship for software engineering students.',
                    deadline='20th Jan 2025',
                    is_urgent=False
                )
            ]
            db.session.add_all(opportunities)
        
        # Add sample announcements
        if Announcement.query.count() == 0:
            announcements = [
                Announcement(
                    title='Campus Maintenance',
                    message='The campus will be closed this weekend for maintenance.',
                    priority='medium',
                    expires_at=datetime.utcnow() + timedelta(days=5)
                ),
                Announcement(
                    title='Urgent: System Update',
                    message='All systems will be updated tonight at 2 AM.',
                    priority='urgent',
                    expires_at=datetime.utcnow() + timedelta(days=1)
                )
            ]
            db.session.add_all(announcements)
        
        db.session.commit()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)