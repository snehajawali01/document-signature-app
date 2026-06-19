from fastapi import FastAPI , UploadFile, File, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from fastapi_mail import (
    FastMail,
    MessageSchema,
    MessageType
)

from database import Base, engine, SessionLocal
from email_config import conf

import models
import schemas
import auth
import os
import shutil
import fitz



Base.metadata.create_all(bind=engine)

app = FastAPI()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="login"
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    email = auth.verify_token(token)

    if not email:
        raise HTTPException(
            status_code=401,
            detail="Invalid token"
        )

    user = (
        db.query(models.User)
        .filter(models.User.email == email)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


@app.get("/")
def home():
    return {
        "message": "Document Signature App"
    }


@app.post("/register")
def register(
    user: schemas.UserCreate,
    db: Session = Depends(get_db)
):

    existing_user = (
        db.query(models.User)
        .filter(
            models.User.email == user.email
        )
        .first()
    )

    if existing_user:
        return {
            "message": "Email already exists"
        }

    hashed = auth.hash_password(
        user.password
    )

    new_user = models.User(
        name=user.name,
        email=user.email,
        password=hashed,
        role=user.role
    )

    db.add(new_user)
    db.commit()

    return {
        "message": "User Registered Successfully"
    }
@app.post("/login")
def login(
    user: schemas.UserLogin,
    db: Session = Depends(get_db)
):

    db_user = (
        db.query(models.User)
        .filter(
            models.User.email
            == user.email
        )
        .first()
    )

    if not db_user:
        return {
            "message":
            "Invalid Email"
        }

    valid = auth.verify_password(
        user.password,
        db_user.password
    )

    if not valid:
        return {
            "message":
            "Invalid Password"
        }

    token = (
        auth.create_access_token(
            {
                "sub":
                db_user.email
            }
        )
    )

    return {
        "access_token":
        token
    }
@app.post("/upload")
def upload_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    
):
    # if current_user.role != "ADMIN":
    #     raise HTTPException(
    #         status_code=403,
    #         detail="Only ADMIN can upload PDFs"
    #     )

    os.makedirs("uploads", exist_ok=True)

    filepath = f"uploads/{file.filename}"

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    doc = models.Document(
        filename=file.filename,
        filepath=filepath,
        owner_id=1
    )

    db.add(doc)
    db.commit()

    return {
        "message": "PDF uploaded successfully",
        "filename": file.filename
    }
@app.get("/documents")
def get_documents(
    db: Session = Depends(get_db)
):
    docs = db.query(models.Document).all()
    return docs 
@app.post("/sign/{document_id}")
def sign_document(
    document_id: int,
    signature: str,
    x: int = 100,
    y: int = 700,
    db: Session = Depends(get_db),
    
):
    # if current_user.role != "SIGNER":
    #     raise HTTPException(
    #         status_code=403,
    #         detail="Only SIGNER can sign PDFs"
    #     )

    

    
    document = (
        db.query(models.Document)
        .filter(models.Document.id == document_id)
        .first()
    )

    if not document:
        return {"message": "Document not found"}

    os.makedirs("signed", exist_ok=True)

    pdf = fitz.open(document.filepath)
    page = pdf[0]

    page.insert_text(
        (x, y),
        f"Signed by {signature}"
    )

    signed_path = f"signed/signed_{document.filename}"

    pdf.save(signed_path)
    pdf.close()

    log = models.AuditLog(
        action="Signed PDF",
        filename=document.filename,
        user_email="rahul@gmail.com"
    )

    db.add(log)
    db.commit()

    return {
        "message": "PDF signed successfully",
        "signed_file": signed_path
    }
    
@app.get("/download/{document_id}")
def download_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = (
        db.query(models.Document)
        .filter(models.Document.id == document_id)
        .first()
    )

    if not document:
        return {
            "message": "Document not found"
        }

    signed_path = (
        f"signed/signed_{document.filename}"
    )

    if not os.path.exists(signed_path):
        return {
            "message": "Signed file not found"
        }

    return FileResponse(
        path=signed_path,
        filename=f"signed_{document.filename}",
        media_type="application/pdf"
    )
@app.get("/public/sign/{document_id}")
def public_sign(
    document_id: int,
    db: Session = Depends(get_db)
):
    document = (
        db.query(models.Document)
        .filter(models.Document.id == document_id)
        .first()
    )

    if not document:
        return {
            "message": "Document not found"
        }

    return {
        "document_id": document.id,
        "filename": document.filename,
        "message": "This document is ready for signing"
    }
@app.post("/send-email")
async def send_email(
    email: str,
    document_id: int,
    db: Session = Depends(get_db)
):
    document = (
        db.query(models.Document)
        .filter(models.Document.id == document_id)
        .first()
    )

    if not document:
        return {"message": "Document not found"}

    signed_path = f"signed/signed_{document.filename}"

    if not os.path.exists(signed_path):
        return {"message": "Signed PDF not found"}

    message = MessageSchema(
    subject="Signed PDF Document",
    recipients=[email],
    body="Please find the signed PDF attached.",
    subtype=MessageType.plain,
    attachments=[
        signed_path
    ]
)

    fm = FastMail(conf)
    await fm.send_message(message)

    return {
        "message": "Email sent successfully",
        "to": email
    }
@app.get("/logs")
def get_logs(
    db: Session = Depends(get_db)
):
    logs = db.query(models.AuditLog).all()
    return logs
@app.get("/users")
def get_users(
    db: Session = Depends(get_db)
):
    users = db.query(models.User).all()
    result = []

    for user in users:
        result.append({
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        })

    return result