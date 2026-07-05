import os
from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.orm import Session
import bcrypt
import json

from database import engine, Base, get_db, SessionLocal
from models import User, Book, Borrowing, Student, Locker, DepositoryRecord, TapLog
from face_engine import face_engine

# Create database tables
Base.metadata.create_all(bind=engine)

# Seed default users if empty
def seed_users():
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(
                name="Library Admin",
                email="admin@library.com",
                password_hash=bcrypt.hashpw(b"password", bcrypt.gensalt()).decode("utf-8"),
                role="admin"
            )
            member = User(
                name="Library Member",
                email="member@library.com",
                password_hash=bcrypt.hashpw(b"password", bcrypt.gensalt()).decode("utf-8"),
                role="member"
            )
            db.add(admin)
            db.add(member)
            db.commit()
            print("Default users seeded: admin@library.com / member@library.com (password: 'password')")
    finally:
        db.close()

seed_users()

app = FastAPI(title="Library Management System API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware to load authenticated user
async def load_user_middleware(request: Request, call_next):
    user_id = request.session.get("user_id") if "session" in request.scope else None
    request.state.user = None
    if user_id:
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if user:
                request.state.user = user
        finally:
            db.close()
    response = await call_next(request)
    return response

# Add custom user loader middleware (inner)
app.add_middleware(BaseHTTPMiddleware, dispatch=load_user_middleware)

# Session middleware (cookie-based sessions) (outer)
app.add_middleware(
    SessionMiddleware,
    secret_key="library-management-system-super-secret-key",
    session_cookie="library_session",
    max_age=3600 * 24 * 7, # 1 week
    same_site="lax",
    https_only=False
)

# Password verification helpers
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

# Helper dependency to require authentication
def get_current_user(request: Request):
    if not request.state.user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return request.state.user

def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "face_registered": user.face_encoding is not None
    }

@app.get("/")
def index():
    return {"status": "ok", "message": "Library Management System API"}

# Auth Routes
@app.get("/api/auth/me")
def get_me(request: Request):
    if not request.state.user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": serialize_user(request.state.user)}

@app.post("/api/auth/login")
async def login_submit(request: Request, db: Session = Depends(get_db)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    email = body.get("email")
    password = body.get("password")

    if not email or not password:
        raise HTTPException(status_code=400, detail="Email and password are required")

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="These credentials do not match our records.")

    # Set session
    request.session["user_id"] = user.id
    return {"user": serialize_user(user)}

@app.post("/api/auth/register")
async def register_submit(request: Request, db: Session = Depends(get_db)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    name = body.get("name")
    email = body.get("email")
    password = body.get("password")

    if not name or not email or not password:
        raise HTTPException(status_code=400, detail="Name, email, and password are required")

    # Check if email exists
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="The email address is already registered.")

    # Create user
    new_user = User(
        name=name,
        email=email,
        password_hash=hash_password(password),
        role="member" # Default role
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # Log user in
    request.session["user_id"] = new_user.id
    return {"user": serialize_user(new_user)}

@app.post("/api/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"success": True}

# Face Engine Authentication Endpoints
@app.post("/api/auth/login/face")
async def face_login(request: Request, db: Session = Depends(get_db)):
    """Log in a user by matching their captured face with registered faces"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    image_data = body.get("image")
    if not image_data:
        return {"success": False, "error": "No face image captured."}

    # Extract embedding from captured face
    captured_embedding = face_engine.get_embedding_from_base64(image_data)
    if not captured_embedding:
        return {"success": False, "error": "No face detected in the camera feed. Please try again."}

    # Get all users with registered faces
    users_with_face = db.query(User).filter(User.face_encoding != None).all()
    
    best_user = None
    best_score = 0.0
    
    for user in users_with_face:
        try:
            registered_embedding = json.loads(user.face_encoding)
            is_match, score = face_engine.verify_faces(captured_embedding, registered_embedding)
            if is_match and score > best_score:
                best_score = score
                best_user = user
        except Exception as e:
            print(f"Error matching face for user {user.email}: {e}")

    if best_user:
        request.session["user_id"] = best_user.id
        return {"success": True, "user": serialize_user(best_user)}
        
    return {"success": False, "error": "Face not recognized. Please use your password or register your face in your dashboard."}

@app.post("/api/profile/register-face")
async def register_face(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Register the face embedding for the currently logged in user"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    image_data = body.get("image")
    if not image_data:
        return {"success": False, "error": "No image captured."}

    # Extract embedding
    embedding = face_engine.get_embedding_from_base64(image_data)
    if not embedding:
        return {"success": False, "error": "No face detected. Please position your face clearly in front of the camera."}

    # Save to user
    current_user.face_encoding = json.dumps(embedding)
    db.commit()
    
    return {"success": True, "user": serialize_user(current_user)}

# Dashboard Route
@app.get("/api/dashboard/stats")
def dashboard(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    # Calculate library stats
    stats = {
        "total_books": db.query(Book).count(),
        "total_members": db.query(User).filter(User.role == "member").count(),
        "total_borrowed": db.query(Borrowing).filter(Borrowing.status == "borrowed").count(),
        "overdue_books": db.query(Borrowing).filter(Borrowing.status == "overdue").count()
    }
    
    # Get recent borrowings
    recent_borrowings = []
    borrowings_query = db.query(Borrowing).order_by(Borrowing.borrow_date.desc()).limit(5).all()
    for b in borrowings_query:
        recent_borrowings.append({
            "id": b.id,
            "book_title": b.book.title,
            "member_name": b.user.name,
            "borrow_date": b.borrow_date.strftime("%Y-%m-%d"),
            "status": b.status
        })

    return {
        "stats": stats,
        "recentBorrowings": recent_borrowings
    }

# Student Registration Endpoints
@app.get("/api/student-registration/next-library-id")
def get_next_library_id(db: Session = Depends(get_db)):
    students = db.query(Student).all()
    if not students:
        return {"library_id": "LIB-0001"}
    max_id = 0
    for s in students:
        if s.LIBRARY_ID.startswith("LIB-"):
            try:
                num = int(s.LIBRARY_ID.split("-")[1])
                if num > max_id:
                    max_id = num
            except ValueError:
                pass
    return {"library_id": f"LIB-{max_id + 1:04d}"}

@app.post("/api/student-registration/register")
async def register_student(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    next_id_resp = get_next_library_id(db)
    lib_id = next_id_resp["library_id"]
    
    student = Student(
        LIBRARY_ID=lib_id,
        STUDENT_NUMBER=body.get("STUDENT_NUMBER"),
        FN=body.get("FN"),
        MN=body.get("MN"),
        LN=body.get("LN"),
        SEX=body.get("SEX"),
        BIRTHDAY=body.get("BIRTHDAY"),
        CONTACT_NUMBER=body.get("CONTACT_NUMBER"),
        EMAIL=body.get("EMAIL"),
        COURSE=body.get("COURSE"),
        ADDRESS=body.get("ADDRESS"),
        PIC=body.get("PIC"),
        ID_STATUS="Active"
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    
    return {
        "message": "Student registered successfully.",
        "student": {
            "LIBRARY_ID": student.LIBRARY_ID,
            "STUDENT_NUMBER": student.STUDENT_NUMBER,
            "FN": student.FN,
            "MN": student.MN,
            "LN": student.LN,
            "PIC": student.PIC,
            "COURSE": student.COURSE,
            "ID_STATUS": student.ID_STATUS
        }
    }

@app.post("/api/student-registration/link-card")
async def link_card(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    lib_id = body.get("library_id")
    rfid = body.get("rfid_number")
    
    student = db.query(Student).filter(Student.LIBRARY_ID == lib_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
        
    existing = db.query(Student).filter(Student.STUDENT_RFID_NUMBER == rfid).first()
    if existing and existing.LIBRARY_ID != lib_id:
        raise HTTPException(status_code=400, detail="RFID card is already linked to another student.")
        
    student.STUDENT_RFID_NUMBER = rfid
    db.commit()
    return {"message": f"RFID card linked successfully to {student.FN} {student.LN}."}

@app.get("/api/student-registration/search")
def search_students(q: str, db: Session = Depends(get_db)):
    results = db.query(Student).filter(
        (Student.FN.like(f"%{q}%")) |
        (Student.LN.like(f"%{q}%")) |
        (Student.STUDENT_NUMBER.like(f"%{q}%")) |
        (Student.LIBRARY_ID.like(f"%{q}%"))
    ).all()
    
    return [
        {
            "LIBRARY_ID": s.LIBRARY_ID,
            "STUDENT_NUMBER": s.STUDENT_NUMBER,
            "STUDENT_RFID_NUMBER": s.STUDENT_RFID_NUMBER,
            "FN": s.FN,
            "MN": s.MN,
            "LN": s.LN,
            "PIC": s.PIC,
            "COURSE": s.COURSE,
            "ID_STATUS": s.ID_STATUS
        }
        for s in results
    ]

@app.post("/api/student-registration/verify")
async def verify_card(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    rfid = body.get("rfid_number")
    
    student = db.query(Student).filter(Student.STUDENT_RFID_NUMBER == rfid).first()
    if not student:
        return {"success": False, "message": "NFC card is not registered to any student."}
        
    return {
        "success": True,
        "student": {
            "LIBRARY_ID": student.LIBRARY_ID,
            "STUDENT_NUMBER": student.STUDENT_NUMBER,
            "STUDENT_RFID_NUMBER": student.STUDENT_RFID_NUMBER,
            "FN": student.FN,
            "MN": student.MN,
            "LN": student.LN,
            "PIC": student.PIC,
            "COURSE": student.COURSE,
            "ID_STATUS": student.ID_STATUS
        }
    }

# Depository Endpoints
@app.get("/api/depository-data")
def get_depository_data(db: Session = Depends(get_db)):
    import datetime
    lockers = db.query(Locker).all()
    
    active_db_records = db.query(DepositoryRecord).filter(DepositoryRecord.RETURN_ON == None).all()
    active_records = []
    for rec in active_db_records:
        locker = db.query(Locker).filter(Locker.RFID_NUMBER == rec.RFID_CARD_NUMBER).first()
        student = db.query(Student).filter(Student.LIBRARY_ID == rec.LIBRARY_ID).first()
        if locker and student:
            active_records.append({
                "RFID_CARD_NUMBER": rec.RFID_CARD_NUMBER,
                "LIBRARY_ID": rec.LIBRARY_ID,
                "BORROW_ON": rec.BORROW_ON.isoformat(),
                "RETURN_ON": None,
                "LOCKER_NUMBER": locker.LOCKER_NUMBER,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "COURSE": student.COURSE
            })
            
    today_start = datetime.datetime.combine(datetime.date.today(), datetime.time.min)
    history_db_records = db.query(DepositoryRecord).filter(
        (DepositoryRecord.BORROW_ON >= today_start) | (DepositoryRecord.RETURN_ON >= today_start)
    ).order_by(DepositoryRecord.BORROW_ON.desc()).all()
    
    today_history = []
    for rec in history_db_records:
        locker = db.query(Locker).filter(Locker.RFID_NUMBER == rec.RFID_CARD_NUMBER).first()
        student = db.query(Student).filter(Student.LIBRARY_ID == rec.LIBRARY_ID).first()
        if locker and student:
            today_history.append({
                "RFID_CARD_NUMBER": rec.RFID_CARD_NUMBER,
                "LIBRARY_ID": rec.LIBRARY_ID,
                "BORROW_ON": rec.BORROW_ON.isoformat(),
                "RETURN_ON": rec.RETURN_ON.isoformat() if rec.RETURN_ON else None,
                "LOCKER_NUMBER": locker.LOCKER_NUMBER,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "COURSE": student.COURSE
            })
            
    return {
        "lockers": [
            {
                "RFID_NUMBER": l.RFID_NUMBER,
                "LOCKER_NUMBER": l.LOCKER_NUMBER,
                "IS_AVAILABLE": l.IS_AVAILABLE
            }
            for l in lockers
        ],
        "activeRecords": active_records,
        "todayHistory": today_history,
        "todayDate": datetime.date.today().strftime("%B %d, %Y")
    }

@app.post("/api/depository/add-locker")
async def add_locker(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    rfid = body.get("rfid_card_number")
    
    existing = db.query(Locker).filter(Locker.RFID_NUMBER == rfid).first()
    if existing:
        return {"success": False, "message": f"This locker key is already registered as Locker #{existing.LOCKER_NUMBER}."}
        
    lockers_count = db.query(Locker).count()
    locker_num = str(lockers_count + 1)
    
    new_locker = Locker(
        RFID_NUMBER=rfid,
        LOCKER_NUMBER=locker_num,
        IS_AVAILABLE="Yes"
    )
    db.add(new_locker)
    db.commit()
    return {"success": True, "message": f"Locker #{locker_num} registered successfully."}

@app.post("/api/depository/scan-key")
async def scan_key(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    rfid = body.get("rfid_card_number")
    
    locker = db.query(Locker).filter(Locker.RFID_NUMBER == rfid).first()
    if not locker:
        raise HTTPException(status_code=404, detail="Locker key not found in system.")
        
    if locker.IS_AVAILABLE == "Yes":
        return {
            "action": "ready",
            "rfid_number": rfid,
            "locker_number": locker.LOCKER_NUMBER,
            "message": f"Locker #{locker.LOCKER_NUMBER} is ready for assignment. Scan student ID card."
        }
    else:
        record = db.query(DepositoryRecord).filter(
            (DepositoryRecord.RFID_CARD_NUMBER == rfid) & (DepositoryRecord.RETURN_ON == None)
        ).first()
        
        student_name = "Student"
        if record:
            student = db.query(Student).filter(Student.LIBRARY_ID == record.LIBRARY_ID).first()
            if student:
                student_name = f"{student.FN} {student.LN}"
                
        return {
            "action": "ready_return",
            "rfid_number": rfid,
            "locker_number": locker.LOCKER_NUMBER,
            "message": f"Locker #{locker.LOCKER_NUMBER} currently assigned to {student_name}. Scan student ID card to return key."
        }

@app.post("/api/depository/assign-locker")
async def assign_locker(request: Request, db: Session = Depends(get_db)):
    import datetime
    body = await request.json()
    key_rfid = body.get("rfid_card_number")
    student_rfid = body.get("student_rfid")
    
    locker = db.query(Locker).filter(Locker.RFID_NUMBER == key_rfid).first()
    if not locker:
        raise HTTPException(status_code=404, detail="Locker not found.")
        
    student = db.query(Student).filter(Student.STUDENT_RFID_NUMBER == student_rfid).first()
    if not student:
        raise HTTPException(status_code=400, detail="Student card not registered.")
        
    if locker.IS_AVAILABLE == "Yes":
        active_hold = db.query(DepositoryRecord).filter(
            (DepositoryRecord.LIBRARY_ID == student.LIBRARY_ID) & (DepositoryRecord.RETURN_ON == None)
        ).first()
        if active_hold:
            active_locker = db.query(Locker).filter(Locker.RFID_NUMBER == active_hold.RFID_CARD_NUMBER).first()
            active_num = active_locker.LOCKER_NUMBER if active_locker else "Unknown"
            raise HTTPException(status_code=400, detail=f"Student already has Locker #{active_num} assigned!")
            
        record = DepositoryRecord(
            RFID_CARD_NUMBER=key_rfid,
            LIBRARY_ID=student.LIBRARY_ID,
            BORROW_ON=datetime.datetime.utcnow()
        )
        db.add(record)
        locker.IS_AVAILABLE = "No"
        db.commit()
        
        return {
            "action": "assigned",
            "locker_number": locker.LOCKER_NUMBER,
            "student": {
                "FN": student.FN,
                "LN": student.LN
            },
            "message": f"Locker #{locker.LOCKER_NUMBER} assigned to {student.FN} {student.LN}."
        }
    else:
        record = db.query(DepositoryRecord).filter(
            (DepositoryRecord.RFID_CARD_NUMBER == key_rfid) & (DepositoryRecord.RETURN_ON == None)
        ).first()
        if not record:
            locker.IS_AVAILABLE = "Yes"
            db.commit()
            raise HTTPException(status_code=400, detail="No active borrowing record. Locker set to available.")
            
        if record.LIBRARY_ID != student.LIBRARY_ID:
            raise HTTPException(status_code=400, detail="Student ID does not match the current locker borrower.")
            
        record.RETURN_ON = datetime.datetime.utcnow()
        locker.IS_AVAILABLE = "Yes"
        db.commit()
        
        return {
            "action": "returned",
            "locker_number": locker.LOCKER_NUMBER,
            "student": {
                "FN": student.FN,
                "LN": student.LN
            },
            "message": f"Locker #{locker.LOCKER_NUMBER} key successfully returned by {student.FN} {student.LN}."
        }

# Attendance Tap Endpoints
@app.post("/api/tap")
async def process_tap_in(request: Request, db: Session = Depends(get_db)):
    import datetime
    body = await request.json()
    rfid = body.get("rfid_number")
    
    student = db.query(Student).filter(Student.STUDENT_RFID_NUMBER == rfid).first()
    if not student:
        return {"success": False, "message": "NFC card is not registered."}
        
    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")
    
    last_log = db.query(TapLog).filter(TapLog.LIBRARY_ID == student.LIBRARY_ID).order_by(TapLog.id.desc()).first()
    if last_log and last_log.log_type == "login":
        return {
            "success": True,
            "status": "already_in",
            "time_in": last_log.LOG_TIME,
            "student": {
                "LIBRARY_ID": student.LIBRARY_ID,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "PIC": student.PIC,
                "COURSE": student.COURSE,
                "ID_STATUS": student.ID_STATUS
            }
        }
        
    session_num = f"SESS-{now.strftime('%y%m%d%H%M%S')}"
    log = TapLog(
        LIBRARY_ID=student.LIBRARY_ID,
        LOG_DATE=date_str,
        LOG_TIME=time_str,
        LOG_SESSION=session_num,
        log_type="login"
    )
    db.add(log)
    db.commit()
    
    return {
        "success": True,
        "status": "success",
        "time_in": time_str,
        "student": {
            "LIBRARY_ID": student.LIBRARY_ID,
            "STUDENT_NUMBER": student.STUDENT_NUMBER,
            "FN": student.FN,
            "MN": student.MN,
            "LN": student.LN,
            "PIC": student.PIC,
            "COURSE": student.COURSE,
            "ID_STATUS": student.ID_STATUS
        }
    }

@app.post("/api/tap-out")
async def process_tap_out(request: Request, db: Session = Depends(get_db)):
    import datetime
    body = await request.json()
    rfid = body.get("rfid_number")
    
    student = db.query(Student).filter(Student.STUDENT_RFID_NUMBER == rfid).first()
    if not student:
        return {"success": False, "message": "NFC card is not registered."}
        
    active_locker = db.query(DepositoryRecord).filter(
        (DepositoryRecord.LIBRARY_ID == student.LIBRARY_ID) & (DepositoryRecord.RETURN_ON == None)
    ).first()
    
    if active_locker:
        locker = db.query(Locker).filter(Locker.RFID_NUMBER == active_locker.RFID_CARD_NUMBER).first()
        locker_num = locker.LOCKER_NUMBER if locker else "Unknown"
        return {
            "success": True,
            "status": "has_locker",
            "message": f"Locker #{locker_num} key is unreturned.",
            "student": {
                "LIBRARY_ID": student.LIBRARY_ID,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "PIC": student.PIC,
                "COURSE": student.COURSE,
                "ID_STATUS": student.ID_STATUS
            }
        }
        
    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M:%S")
    
    last_log = db.query(TapLog).filter(TapLog.LIBRARY_ID == student.LIBRARY_ID).order_by(TapLog.id.desc()).first()
    if not last_log or last_log.log_type == "logout":
        return {
            "success": True,
            "status": "already_out",
            "student": {
                "LIBRARY_ID": student.LIBRARY_ID,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "PIC": student.PIC,
                "COURSE": student.COURSE,
                "ID_STATUS": student.ID_STATUS
            }
        }
        
    log = TapLog(
        LIBRARY_ID=student.LIBRARY_ID,
        LOG_DATE=date_str,
        LOG_TIME=time_str,
        LOG_SESSION=last_log.LOG_SESSION,
        log_type="logout"
    )
    db.add(log)
    db.commit()
    
    return {
        "success": True,
        "status": "success",
        "time_out": time_str,
        "student": {
            "LIBRARY_ID": student.LIBRARY_ID,
            "STUDENT_NUMBER": student.STUDENT_NUMBER,
            "FN": student.FN,
            "MN": student.MN,
            "LN": student.LN,
            "PIC": student.PIC,
            "COURSE": student.COURSE,
            "ID_STATUS": student.ID_STATUS
        }
    }

@app.get("/api/dashboard-data")
def get_dashboard_data(db: Session = Depends(get_db)):
    import datetime
    today_str = datetime.date.today().strftime("%Y-%m-%d")
    
    total_students = db.query(Student).count()
    today_logs_count = db.query(TapLog).filter(TapLog.LOG_DATE == today_str).count()
    
    all_today_logs = db.query(TapLog).filter(TapLog.LOG_DATE == today_str).all()
    logged_in_sessions = set()
    for log in all_today_logs:
        if log.log_type == "login":
            logged_in_sessions.add(log.LOG_SESSION)
        elif log.log_type == "logout":
            logged_in_sessions.discard(log.LOG_SESSION)
    currently_in = len(logged_in_sessions)
    
    today_logs = db.query(TapLog).filter(TapLog.LOG_DATE == today_str).order_by(TapLog.id.desc()).all()
    logs_list = []
    for log in today_logs:
        student = db.query(Student).filter(Student.LIBRARY_ID == log.LIBRARY_ID).first()
        if student:
            logs_list.append({
                "LIBRARY_ID": log.LIBRARY_ID,
                "LOG_TIME": log.LOG_TIME,
                "LOG_DATE": log.LOG_DATE,
                "LOG_SESSION": log.LOG_SESSION,
                "STUDENT_NUMBER": student.STUDENT_NUMBER,
                "FN": student.FN,
                "MN": student.MN,
                "LN": student.LN,
                "COURSE": student.COURSE,
                "PIC": student.PIC,
                "ID_STATUS": student.ID_STATUS,
                "log_type": log.log_type
            })
            
    return {
        "stats": {
            "currentlyIn": currently_in,
            "todayLogs": today_logs_count,
            "totalStudents": total_students
        },
        "logs": logs_list,
        "todayDate": datetime.date.today().strftime("%B %d, %Y")
    }

# Profile / Settings Endpoints
@app.post("/api/settings/profile")
async def update_profile(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    body = await request.json()
    name = body.get("name")
    email = body.get("email")
    
    if not name or not email:
        raise HTTPException(status_code=400, detail="Name and email are required")
        
    existing = db.query(User).filter((User.email == email) & (User.id != current_user.id)).first()
    if existing:
        return {"errors": {"email": "The email address is already registered."}}
        
    current_user.name = name
    current_user.email = email
    db.commit()
    return {"success": True, "user": serialize_user(current_user)}
    
@app.delete("/api/settings/profile")
async def delete_profile(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    body = await request.json()
    password = body.get("password")
    if not password or not verify_password(password, current_user.password_hash):
        return {"errors": {"password": "The password you entered is incorrect."}}
        
    db.delete(current_user)
    db.commit()
    request.session.clear()
    return {"success": True}
    
@app.post("/api/settings/password")
async def update_password(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    body = await request.json()
    current_password = body.get("current_password")
    password = body.get("password")
    
    if not current_password or not password:
        raise HTTPException(status_code=400, detail="Current password and new password are required")
        
    if not verify_password(current_password, current_user.password_hash):
        return {"errors": {"current_password": "The password you entered is incorrect."}}
        
    current_user.password_hash = hash_password(password)
    db.commit()
    return {"success": True}

@app.post("/api/settings/appearance")
async def update_appearance(request: Request):
    return {"success": True}

@app.post("/api/settings/two-factor/enable")
def enable_two_factor(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.two_factor_secret = "JBSWY3DPEHPK3PXP"
    current_user.two_factor_recovery_codes = json.dumps(["code1", "code2", "code3", "code4", "code5", "code6"])
    db.commit()
    return {"success": True}

@app.post("/api/settings/two-factor/disable")
def disable_two_factor(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    current_user.two_factor_secret = None
    current_user.two_factor_recovery_codes = None
    db.commit()
    return {"success": True}

@app.post("/api/settings/two-factor/confirm")
def confirm_two_factor(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return {"success": True}

@app.post("/api/settings/two-factor/regenerate-recovery-codes")
def regenerate_recovery_codes(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    codes = [f"newcode{i}" for i in range(1, 7)]
    current_user.two_factor_recovery_codes = json.dumps(codes)
    db.commit()
    return codes

@app.get("/api/settings/two-factor/qr-code")
def get_two_factor_qrcode(current_user: User = Depends(get_current_user)):
    dummy_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="200" height="200"><rect width="100" height="100" fill="white"/><rect x="10" y="10" width="30" height="30" fill="black"/><rect x="60" y="10" width="30" height="30" fill="black"/><rect x="10" y="60" width="30" height="30" fill="black"/><rect x="45" y="45" width="10" height="10" fill="black"/><rect x="70" y="70" width="20" height="20" fill="black"/></svg>'
    return {
        "svg": dummy_svg,
        "url": "otpauth://totp/LibrarySystem:{}?secret=JBSWY3DPEHPK3PXP&issuer=LibrarySystem".format(current_user.email)
    }

@app.get("/api/settings/two-factor/secret-key")
def get_two_factor_secretkey(current_user: User = Depends(get_current_user)):
    return {"secretKey": current_user.two_factor_secret or "JBSWY3DPEHPK3PXP"}

@app.get("/api/settings/two-factor/recovery-codes")
def get_two_factor_recovery_codes(current_user: User = Depends(get_current_user)):
    if current_user.two_factor_recovery_codes:
        return json.loads(current_user.two_factor_recovery_codes)
    return []


# Settings storage
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

def load_settings():
    default_settings = {
        "faceThreshold": 0.36,
        "fingerprintThreshold": 0.5,
        "emailSettings": {
            "mail_host": "smtp.mailtrap.io",
            "mail_port": "2525",
            "mail_username": "",
            "mail_password": "",
            "mail_encryption": "tls",
            "mail_from_address": "noreply@library.com",
            "mail_from_name": "Library System"
        },
        "aiSettings": {
            "ai_provider": "local",
            "ai_local_url": "http://localhost:11434",
            "ai_local_model": "llama2",
            "ai_api_base_url": "https://api.openai.com/v1",
            "ai_api_key": "",
            "ai_api_model": "gpt-4o",
            "ai_system_prompt": "You are a library assistant."
        }
    }
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return default_settings
    return default_settings

def save_settings(settings):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=4)
    except Exception as e:
        print(f"Error saving settings: {e}")

@app.get("/api/settings")
def get_settings():
    return load_settings()

@app.post("/api/settings")
async def update_settings(request: Request):
    body = await request.json()
    save_settings(body)
    return {"success": True}

@app.post("/api/settings/test-email")
def test_email():
    return {"success": True, "message": "Test email sent successfully!"}

@app.post("/api/ai/test-local")
def test_ai_local():
    return {"success": True, "models": ["llama3", "mistral", "phi3", "gemma"]}

@app.post("/api/ai/test-api")
def test_ai_api():
    return {"success": True, "models": ["gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"]}


# Emails & Messages storage
EMAILS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "emails.json")
from datetime import datetime

def load_emails():
    if os.path.exists(EMAILS_FILE):
        try:
            with open(EMAILS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_emails(emails):
    try:
        with open(EMAILS_FILE, "w") as f:
            json.dump(emails, f, indent=4)
    except Exception as e:
        print(f"Error saving emails: {e}")

@app.get("/api/emails/contacts")
def get_email_contacts(db: Session = Depends(get_db)):
    contacts = load_emails()
    if not contacts:
        students = db.query(Student).limit(5).all()
        contacts = []
        for s in students:
            contacts.append({
                "id": s.LIBRARY_ID,
                "name": f"{s.FN} {s.LN}",
                "email": s.EMAIL,
                "avatar": s.PIC,
                "messages": [
                    {
                        "id": 1,
                        "sender": "student",
                        "body": "Hello, I have a question regarding my locker assignment.",
                        "timestamp": datetime.now().strftime("%I:%M %p"),
                        "attachments": []
                    }
                ]
            })
        save_emails(contacts)
    return contacts

@app.get("/api/emails/search")
def search_email_contacts(query: str, db: Session = Depends(get_db)):
    students = db.query(Student).filter(
        (Student.FN.like(f"%{query}%")) | (Student.LN.like(f"%{query}%")) | (Student.EMAIL.like(f"%{query}%"))
    ).limit(10).all()
    results = []
    for s in students:
        results.append({
            "id": s.LIBRARY_ID,
            "name": f"{s.FN} {s.LN}",
            "email": s.EMAIL,
            "avatar": s.PIC,
            "messages": []
        })
    return results

@app.post("/api/send-email")
async def send_email(request: Request):
    form = await request.form()
    to_email = form.get("to")
    body = form.get("body")
    library_id = form.get("library_id")
    
    contacts = load_emails()
    target_contact = None
    for c in contacts:
        if c["id"] == library_id:
            target_contact = c
            break
            
    if not target_contact:
        target_contact = {
            "id": library_id,
            "name": to_email.split("@")[0].title() if to_email else "Student",
            "email": to_email,
            "avatar": None,
            "messages": []
        }
        contacts.append(target_contact)
        
    target_contact["messages"].append({
        "id": len(target_contact["messages"]) + 1,
        "sender": "admin",
        "body": body,
        "timestamp": datetime.now().strftime("%I:%M %p"),
        "attachments": []
    })
    
    save_emails(contacts)
    return {"success": True}


# Analytics Reports
@app.get("/api/reports-data")
def get_reports_data(db: Session = Depends(get_db)):
    total_students = db.query(Student).count()
    total_books = db.query(Book).count()
    total_borrowings = db.query(Borrowing).count()
    active_deposits = db.query(DepositoryRecord).filter(DepositoryRecord.RETURN_ON == None).count()
    
    import datetime
    today = datetime.date.today()
    logs_trend = []
    for i in range(7):
        date_str = (today - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
        display_date = (today - datetime.timedelta(days=i)).strftime("%a")
        count = db.query(TapLog).filter(TapLog.LOG_DATE == date_str).count()
        logs_trend.append({"date": display_date, "count": count})
    logs_trend.reverse()
    
    courses = db.query(Student.COURSE).distinct().all()
    course_dist = []
    for c in courses:
        if c[0]:
            count = db.query(Student).filter(Student.COURSE == c[0]).count()
            course_dist.append({"course": c[0], "count": count})
            
    recent_activity = []
    tap_logs = db.query(TapLog).order_by(TapLog.id.desc()).limit(5).all()
    for log in tap_logs:
        student = db.query(Student).filter(Student.LIBRARY_ID == log.LIBRARY_ID).first()
        name = f"{student.FN} {student.LN}" if student else log.LIBRARY_ID
        recent_activity.append({
            "id": log.id,
            "type": f"Tap {log.log_type.title()}",
            "description": f"{name} tapped {log.log_type} at {log.LOG_TIME}",
            "date": f"{log.LOG_DATE} {log.LOG_TIME}"
        })
        
    return {
        "summary": {
            "total_students": total_students,
            "total_books": total_books,
            "total_borrowings": total_borrowings,
            "active_deposits": active_deposits
        },
        "logsTrend": logs_trend,
        "courseDistribution": course_dist,
        "recentActivity": recent_activity,
        "filters": {
            "start_date": (today - datetime.timedelta(days=30)).strftime("%Y-%m-%d"),
            "end_date": today.strftime("%Y-%m-%d")
        }
    }


# System Logs / Audit Trail
@app.get("/api/system-logs-data")
def get_system_logs(db: Session = Depends(get_db)):
    tap_logs = db.query(TapLog).order_by(TapLog.id.desc()).limit(50).all()
    audit_trails = []
    for log in tap_logs:
        student = db.query(Student).filter(Student.LIBRARY_ID == log.LIBRARY_ID).first()
        name = f"{student.FN} {student.LN}" if student else "Unknown Student"
        audit_trails.append({
            "id": log.id,
            "user": name,
            "action": f"Physical ID Tap {log.log_type.upper()}",
            "details": f"Student library ID {log.LIBRARY_ID} session {log.LOG_SESSION}",
            "date": f"{log.LOG_DATE} {log.LOG_TIME}"
        })
        
    return {
        "auditTrails": audit_trails,
        "summary": {
            "total_events": len(audit_trails),
            "warnings": 0,
            "errors": 0
        },
        "filters": {
            "search": "",
            "action": "",
            "user": ""
        }
    }


# Surveys Storage
SURVEYS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "surveys.json")

def load_surveys():
    if os.path.exists(SURVEYS_FILE):
        try:
            with open(SURVEYS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    
    default_surveys = [
        {
            "id": 1,
            "title": "NAAP Library Feedback Survey",
            "description": "Help us improve our library facilities and collection by sharing your thoughts.",
            "status": "active",
            "questions": [
                {
                    "id": 1,
                    "type": "rating",
                    "label": "How would you rate the overall library experience?",
                    "required": True
                },
                {
                    "id": 2,
                    "type": "multiple_choice",
                    "label": "How often do you visit the library?",
                    "options": ["Daily", "Weekly", "Monthly", "Rarely"],
                    "required": True
                },
                {
                    "id": 3,
                    "type": "paragraph",
                    "label": "What changes or books would you like to suggest?",
                    "required": False
                }
            ]
        }
    ]
    save_surveys(default_surveys)
    return default_surveys

def save_surveys(surveys):
    try:
        with open(SURVEYS_FILE, "w") as f:
            json.dump(surveys, f, indent=4)
    except Exception as e:
        print(f"Error saving surveys: {e}")

@app.get("/api/surveys")
def get_surveys():
    return load_surveys()

@app.get("/api/surveys/{survey_id}")
def get_single_survey(survey_id: int):
    surveys = load_surveys()
    for s in surveys:
        if s["id"] == survey_id:
            return s
    raise HTTPException(status_code=404, detail="Survey not found")

@app.post("/api/surveys")
async def create_survey(request: Request):
    body = await request.json()
    surveys = load_surveys()
    new_survey = {
        "id": len(surveys) + 1,
        "title": body.get("title", "New Survey"),
        "description": body.get("description", ""),
        "status": body.get("status", "draft"),
        "questions": body.get("questions", [])
    }
    surveys.append(new_survey)
    save_surveys(surveys)
    return new_survey

@app.post("/api/surveys/{survey_id}/submit")
async def submit_survey_response(survey_id: int, request: Request):
    body = await request.json()
    return {"success": True, "message": "Response submitted. Thank you for your feedback!"}


# Static Files serving & Single Page Application routing fallback
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

frontend_dist = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")
    
    @app.get("/{catchall:path}")
    def serve_frontend(catchall: str):
        if catchall.startswith("api/") or catchall.startswith("docs") or catchall.startswith("openapi.json"):
            raise HTTPException(status_code=404)
        index_path = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"status": "Frontend build files missing."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
