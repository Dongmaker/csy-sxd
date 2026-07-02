"""
情侣生活记录 - Web 版
FastAPI 后端 + SQLite 数据库 + 单页面前端
"""

import uuid
import time
import os
import hashlib
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from database import init_db, get_session, Record, Photo

PASSWORD = "csysxd"
TOKEN = hashlib.sha256(PASSWORD.encode()).hexdigest()


def check_token(request: Request):
    """验证请求中的 token，无效则返回 401"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or auth[7:] != TOKEN:
        raise HTTPException(status_code=401, detail="未登录或密码错误")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


# ==================== API 路由 ====================

@app.post("/api/login")
def login(password: str = Form(...)):
    """验证密码，返回 token"""
    if password != PASSWORD:
        raise HTTPException(status_code=401, detail="密码错误")
    return {"token": TOKEN}


@app.get("/api/check-login")
def check_login(request: Request):
    """检查 token 是否有效"""
    check_token(request)
    return {"ok": True}


# ==================== API 路由 ====================

@app.get("/api/records")
def get_records(request: Request):
    """获取所有记录，按 create_time 倒序"""
    check_token(request)
    session = get_session()
    try:
        records = session.query(Record).order_by(Record.create_time.desc()).all()
        return [r.to_dict() for r in records]
    finally:
        session.close()


@app.post("/api/records")
def create_record(request: Request, content: str = Form(""), create_time: int = Form(None)):
    """创建新记录"""
    check_token(request)
    if create_time is None:
        create_time = int(time.time() * 1000)
    now = int(time.time() * 1000)

    session = get_session()
    try:
        record = Record(
            id=str(uuid.uuid4()),
            content=content.strip(),
            create_time=create_time,
            update_time=now,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record.to_dict()
    finally:
        session.close()


@app.post("/api/records/{record_id}/photos")
async def add_photos(record_id: str, request: Request, files: list[UploadFile] = File(...)):
    check_token(request)
    """为记录添加照片"""
    session = get_session()
    try:
        record = session.query(Record).filter(Record.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")

        filenames = []
        for file in files:
            ext = Path(file.filename).suffix or ".jpg"
            saved_name = f"{uuid.uuid4().hex}{ext}"
            file_path = UPLOAD_DIR / saved_name

            content = await file.read()
            with open(file_path, "wb") as f:
                f.write(content)

            photo = Photo(id=str(uuid.uuid4()), record_id=record_id, filename=saved_name)
            session.add(photo)
            filenames.append(saved_name)

        record.update_time = int(time.time() * 1000)
        session.commit()
        return {"filenames": filenames}
    finally:
        session.close()


@app.put("/api/records/{record_id}")
def update_record(
    record_id: str,
    request: Request,
    content: str = Form(None),
    create_time: int = Form(None),
):
    """更新记录（内容、日期时间）"""
    check_token(request)
    session = get_session()
    try:
        record = session.query(Record).filter(Record.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")

        if content is not None:
            record.content = content.strip()
        if create_time is not None:
            record.create_time = create_time
        record.update_time = int(time.time() * 1000)

        session.commit()
        session.refresh(record)
        return record.to_dict()
    finally:
        session.close()


@app.delete("/api/records/{record_id}")
def delete_record(record_id: str, request: Request):
    """删除记录及关联照片"""
    check_token(request)
    session = get_session()
    try:
        record = session.query(Record).filter(Record.id == record_id).first()
        if not record:
            raise HTTPException(status_code=404, detail="记录不存在")

        # 删除照片文件
        for photo in record.photos:
            file_path = UPLOAD_DIR / photo.filename
            try:
                os.remove(file_path)
            except OSError:
                pass

        session.delete(record)
        session.commit()
        return {"ok": True}
    finally:
        session.close()


@app.delete("/api/records/{record_id}/photos/{filename}")
def delete_photo(record_id: str, filename: str, request: Request):
    """删除单张照片"""
    check_token(request)
    session = get_session()
    try:
        photo = (
            session.query(Photo)
            .filter(Photo.record_id == record_id, Photo.filename == filename)
            .first()
        )
        if not photo:
            raise HTTPException(status_code=404, detail="照片不存在")

        file_path = UPLOAD_DIR / filename
        try:
            os.remove(file_path)
        except OSError:
            pass

        session.delete(photo)

        record = session.query(Record).filter(Record.id == record_id).first()
        if record:
            record.update_time = int(time.time() * 1000)

        session.commit()
        return {"ok": True}
    finally:
        session.close()


# ==================== 前端页面 ====================

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>我们的时光 - 情侣生活记录</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        :root {
            --pink: #FF6B81;
            --pink-light: #FFF0F3;
            --pink-border: #FFD4DA;
            --pink-dark: #E85D72;
        }

        * { box-sizing: border-box; margin: 0; padding: 0; }

        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #FFF5F7;
            min-height: 100vh;
        }

        /* ===== 导航栏 ===== */
        .navbar {
            background: linear-gradient(135deg, #FF6B81, #FF8E9E);
            padding: 16px 20px;
            color: white;
            display: flex;
            justify-content: space-between;
            align-items: center;
            position: sticky;
            top: 0;
            z-index: 50;
            box-shadow: 0 4px 20px rgba(255,107,129,0.25);
        }
        .navbar-title { font-size: 20px; font-weight: 700; }
        .navbar-subtitle { font-size: 12px; opacity: 0.85; }
        .btn-nav {
            background: rgba(255,255,255,0.2);
            color: white;
            border: 1px solid rgba(255,255,255,0.4);
            padding: 8px 18px;
            border-radius: 24px;
            font-size: 14px;
            cursor: pointer;
            font-weight: 600;
            transition: all 0.2s;
        }
        .btn-nav:hover { background: rgba(255,255,255,0.35); }

        /* ===== 容器 ===== */
        .container {
            max-width: 680px;
            margin: 0 auto;
            padding: 20px 16px 40px;
        }

        /* ===== 空状态 ===== */
        .empty-state {
            text-align: center;
            padding: 80px 20px;
        }
        .empty-icon { font-size: 80px; margin-bottom: 16px; }
        .empty-title { font-size: 22px; color: #666; margin-bottom: 8px; }
        .empty-desc { font-size: 14px; color: #aaa; line-height: 1.8; margin-bottom: 32px; }

        /* ===== 时间轴 ===== */
        .timeline-item {
            display: flex;
            gap: 0;
            align-items: stretch;
        }
        .timeline-item:last-child .timeline-line { display: none; }

        .timeline-left {
            width: 70px;
            display: flex;
            flex-direction: column;
            align-items: center;
            flex-shrink: 0;
        }
        .timeline-date-badge {
            background: #FF6B81;
            border-radius: 10px;
            padding: 6px 0;
            width: 56px;
            text-align: center;
            color: white;
            margin-bottom: 10px;
            font-weight: 700;
        }
        .timeline-date-badge .month { font-size: 12px; display: block; }
        .timeline-date-badge .day { font-size: 22px; display: block; line-height: 1.1; }
        .timeline-line {
            flex: 1;
            width: 3px;
            background: #FFD4DA;
            position: relative;
            min-height: 40px;
        }
        .timeline-dot {
            position: absolute;
            top: 8px;
            left: 50%;
            transform: translateX(-50%);
            width: 14px;
            height: 14px;
            background: #FFB8C6;
            border-radius: 50%;
            border: 3px solid white;
            box-shadow: 0 0 0 3px #FFD4DA;
        }
        .timeline-dot.first {
            background: #FF6B81;
            box-shadow: 0 0 0 3px rgba(255,107,129,0.4);
            animation: pulse 2s infinite;
        }
        @keyframes pulse {
            0%,100% { box-shadow: 0 0 0 3px rgba(255,107,129,0.3); }
            50% { box-shadow: 0 0 0 10px rgba(255,107,129,0.08); }
        }

        .timeline-right {
            flex: 1;
            padding: 0 0 28px 16px;
            min-height: 100px;
        }
        .timeline-card {
            background: white;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 2px 12px rgba(0,0,0,0.04);
            cursor: pointer;
            transition: all 0.2s;
            border: 1px solid #f5f5f5;
        }
        .timeline-card:hover { transform: translateY(-2px); box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        .timeline-card.first-card { border-left: 4px solid #FF6B81; }

        .card-photo {
            width: 100%;
            height: 200px;
            overflow: hidden;
            position: relative;
            background: #f5f5f5;
        }
        .card-photo img {
            width: 100%;
            height: 100%;
            object-fit: cover;
        }
        .photo-count-badge {
            position: absolute;
            right: 10px;
            bottom: 10px;
            background: rgba(0,0,0,0.55);
            color: white;
            font-size: 12px;
            padding: 4px 12px;
            border-radius: 16px;
        }
        .card-body { padding: 16px; }
        .card-text {
            font-size: 15px;
            color: #444;
            line-height: 1.6;
            display: -webkit-box;
            -webkit-line-clamp: 3;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }
        .card-footer {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0 16px 14px;
        }
        .card-time { font-size: 12px; color: #bbb; }
        .card-delete {
            font-size: 18px;
            opacity: 0.5;
            cursor: pointer;
            background: none;
            border: none;
            padding: 4px;
        }
        .card-delete:hover { opacity: 1; }

        /* ===== 模态框遮罩 ===== */
        .modal-overlay {
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.5);
            z-index: 100;
            justify-content: center;
            align-items: flex-start;
            padding: 40px 16px;
            overflow-y: auto;
        }
        .modal-overlay.active { display: flex; }

        .modal {
            background: white;
            border-radius: 20px;
            width: 100%;
            max-width: 560px;
            padding: 28px 24px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.2);
            animation: slideUp 0.25s ease;
        }
        @keyframes slideUp {
            from { transform: translateY(30px); opacity: 0; }
            to { transform: translateY(0); opacity: 1; }
        }

        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }
        .modal-title { font-size: 20px; font-weight: 700; color: #FF6B81; }
        .modal-close {
            width: 32px; height: 32px;
            border-radius: 50%;
            border: none;
            background: #f5f5f5;
            font-size: 18px;
            cursor: pointer;
            color: #999;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .modal-close:hover { background: #eee; color: #666; }

        /* ===== 表单 ===== */
        .form-section { margin-bottom: 20px; }
        .form-label {
            display: block;
            font-size: 14px;
            font-weight: 600;
            color: #666;
            margin-bottom: 8px;
        }

        .photo-upload-area {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
        }
        .photo-thumb {
            width: 90px; height: 90px;
            border-radius: 10px;
            object-fit: cover;
            background: #f5f5f5;
            position: relative;
        }
        .photo-thumb-wrap {
            position: relative;
        }
        .photo-thumb-remove {
            position: absolute;
            top: -6px; right: -6px;
            width: 22px; height: 22px;
            background: rgba(0,0,0,0.6);
            color: white;
            border-radius: 50%;
            border: none;
            font-size: 12px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .photo-add-btn {
            width: 90px; height: 90px;
            border: 2px dashed #ddd;
            border-radius: 10px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            cursor: pointer;
            color: #bbb;
            font-size: 12px;
            background: #fafafa;
            transition: all 0.2s;
        }
        .photo-add-btn:hover { border-color: #FF6B81; color: #FF6B81; background: #FFF5F7; }
        .photo-add-btn .plus { font-size: 32px; font-weight: 300; line-height: 1; }

        .datetime-row {
            display: flex;
            gap: 12px;
        }
        .datetime-row input {
            flex: 1;
            padding: 12px 14px;
            border: 2px solid #FFD4DA;
            border-radius: 12px;
            font-size: 15px;
            color: #FF6B81;
            background: #FFF5F7;
            outline: none;
            font-weight: 600;
        }
        .datetime-row input:focus { border-color: #FF6B81; }

        .form-textarea {
            width: 100%;
            min-height: 140px;
            padding: 14px;
            border: 2px solid #FFD4DA;
            border-radius: 12px;
            font-size: 15px;
            color: #333;
            background: #FFF5F7;
            outline: none;
            resize: vertical;
            line-height: 1.7;
            font-family: inherit;
        }
        .form-textarea:focus { border-color: #FF6B81; }
        .char-count { text-align: right; font-size: 12px; color: #ccc; margin-top: 4px; }
        .char-count.over { color: #f44; }

        .btn {
            padding: 12px 28px;
            border-radius: 24px;
            border: none;
            font-size: 15px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
        }
        .btn-primary {
            background: linear-gradient(135deg, #FF6B81, #FF8E9E);
            color: white;
            box-shadow: 0 4px 16px rgba(255,107,129,0.3);
            width: 100%;
        }
        .btn-primary:hover { transform: translateY(-1px); box-shadow: 0 6px 24px rgba(255,107,129,0.4); }
        .btn-primary:disabled { background: #ccc; box-shadow: none; cursor: not-allowed; transform: none; }
        .btn-reset {
            background: transparent;
            color: #ccc;
            width: 100%;
            margin-top: 8px;
        }
        .btn-reset:hover { color: #999; }

        /* ===== 详情页 ===== */
        .detail-date-card {
            background: linear-gradient(135deg, #FF6B81, #FF8E9E);
            border-radius: 20px;
            padding: 32px 24px;
            color: white;
            text-align: center;
            margin-bottom: 20px;
            box-shadow: 0 8px 30px rgba(255,107,129,0.25);
            position: relative;
        }
        .detail-weekday { font-size: 16px; opacity: 0.85; margin-bottom: 8px; }
        .detail-date-main { font-size: 42px; font-weight: 800; margin-bottom: 4px; }
        .detail-date-sub { font-size: 14px; opacity: 0.7; }
        .detail-edit-date-btn {
            margin-top: 12px;
            background: rgba(255,255,255,0.2);
            border: 1px solid rgba(255,255,255,0.5);
            color: white;
            padding: 6px 20px;
            border-radius: 20px;
            font-size: 13px;
            cursor: pointer;
        }
        .detail-edit-date-btn:hover { background: rgba(255,255,255,0.3); }

        .detail-photo-grid {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 20px;
        }
        .detail-photo-item {
            width: calc((100% - 20px) / 3);
            aspect-ratio: 1;
            border-radius: 10px;
            overflow: hidden;
            cursor: pointer;
            background: #f5f5f5;
        }
        .detail-photo-item img {
            width: 100%; height: 100%;
            object-fit: cover;
        }
        .detail-photo-single {
            width: 100%;
            border-radius: 10px;
            overflow: hidden;
            margin-bottom: 20px;
            cursor: pointer;
        }
        .detail-photo-single img {
            width: 100%;
            display: block;
        }

        .detail-content-card {
            background: white;
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.04);
            margin-bottom: 16px;
            font-size: 15px;
            color: #444;
            line-height: 1.9;
            white-space: pre-wrap;
            word-break: break-word;
        }

        .btn-sm {
            padding: 8px 20px;
            border-radius: 20px;
            border: 2px solid #FFD4DA;
            background: #FFF0F3;
            color: #FF6B81;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
        }
        .btn-sm:hover { background: #FFE8EC; }
        .btn-danger {
            background: linear-gradient(135deg, #999, #aaa);
            color: white;
            border: none;
            font-size: 14px;
            padding: 10px 40px;
            border-radius: 24px;
            cursor: pointer;
        }
        .btn-danger:hover { background: linear-gradient(135deg, #777, #888); }

        /* ===== 照片 lightbox ===== */
        .lightbox {
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.92);
            z-index: 200;
            align-items: center;
            justify-content: center;
        }
        .lightbox.active { display: flex; }
        .lightbox img { max-width: 95%; max-height: 90%; border-radius: 4px; }
        .lightbox-close {
            position: absolute;
            top: 20px; right: 20px;
            color: white;
            font-size: 32px;
            cursor: pointer;
            background: none;
            border: none;
        }

        /* ===== 加载 ===== */
        .spinner {
            width: 36px; height: 36px;
            border: 4px solid #FFE0E5;
            border-top-color: #FF6B81;
            border-radius: 50%;
            animation: spin 0.7s linear infinite;
            margin: 60px auto;
        }
        @keyframes spin { to { transform: rotate(360deg); } }

        /* ===== Toast ===== */
        .toast {
            position: fixed;
            top: 20px;
            left: 50%;
            transform: translateX(-50%);
            background: #333;
            color: white;
            padding: 10px 24px;
            border-radius: 24px;
            font-size: 14px;
            z-index: 300;
            opacity: 0;
            transition: opacity 0.3s;
            pointer-events: none;
        }
        .toast.show { opacity: 1; }

        /* ===== 登录页 ===== */
        .login-wrapper {
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            padding: 20px;
        }
        .login-card {
            background: white;
            border-radius: 24px;
            padding: 48px 32px;
            box-shadow: 0 8px 40px rgba(255,107,129,0.15);
            width: 100%;
            max-width: 380px;
            text-align: center;
        }
        .login-card .lock-icon { font-size: 56px; margin-bottom: 16px; }
        .login-card h2 { font-size: 22px; color: #FF6B81; margin-bottom: 6px; }
        .login-card .hint { font-size: 13px; color: #bbb; margin-bottom: 24px; }
        .login-input {
            width: 100%;
            padding: 14px 18px;
            border: 2px solid #FFD4DA;
            border-radius: 14px;
            font-size: 16px;
            text-align: center;
            letter-spacing: 4px;
            color: #333;
            outline: none;
            background: #FFF5F7;
            transition: 0.2s;
        }
        .login-input:focus { border-color: #FF6B81; }
        .login-error { color: #f44; font-size: 13px; margin-top: 10px; display: none; }
        .login-error.show { display: block; }
    </style>
</head>
<body>

<!-- ===== 登录页面 ===== -->
<div id="loginPage" class="login-wrapper">
    <div class="login-card">
        <div class="lock-icon">🔐</div>
        <h2>请输入密码</h2>
        <p class="hint">密码保护，仅限两人之间的秘密</p>
        <input type="password" id="passwordInput" class="login-input" placeholder="输入密码" maxlength="20"
            onkeydown="if(event.key==='Enter')doLogin()">
        <div class="login-error" id="loginError">密码错误，请重试</div>
        <button class="btn btn-primary" style="margin-top:18px;" onclick="doLogin()">💕 进入</button>
    </div>
</div>

<!-- ===== 主界面（登录后显示） ===== -->
<div id="mainApp" style="display:none;">

<!-- 导航栏 -->
<nav class="navbar">
    <div>
        <div class="navbar-title">💕 我们的时光</div>
        <div class="navbar-subtitle">记录每一个值得纪念的瞬间</div>
    </div>
    <button class="btn-nav" onclick="openAddModal()">+ 添加记录</button>
</nav>

<!-- Toast -->
<div class="toast" id="toast"></div>

<!-- 主容器 -->
<div class="container" id="app">
    <div class="spinner" id="loading"></div>
</div>

<!-- ===== 添加/编辑弹窗 ===== -->
<div class="modal-overlay" id="addModal">
    <div class="modal">
        <div class="modal-header">
            <div class="modal-title" id="addModalTitle">📝 记录美好瞬间</div>
            <button class="modal-close" onclick="closeAddModal()">✕</button>
        </div>

        <!-- 照片区域 -->
        <div class="form-section">
            <div class="form-label">📷 照片</div>
            <div class="photo-upload-area" id="photoPreview"></div>
            <input type="file" id="photoInput" accept="image/*" multiple style="display:none" onchange="onPhotosSelected(this)">
        </div>

        <!-- 日期时间 -->
        <div class="form-section">
            <div class="form-label">📅 日期时间</div>
            <div class="datetime-row">
                <input type="date" id="recordDate">
                <input type="time" id="recordTime">
            </div>
        </div>

        <!-- 留言 -->
        <div class="form-section">
            <div class="form-label">💬 留言</div>
            <textarea class="form-textarea" id="recordContent" placeholder="写下你想说的话..."
                maxlength="500" oninput="updateCharCount()"></textarea>
            <div class="char-count" id="charCount">0/500</div>
        </div>

        <!-- 按钮 -->
        <button class="btn btn-primary" id="submitBtn" onclick="submitRecord()">💕 保存记录</button>
        <button class="btn btn-reset" onclick="resetForm()">清空重写</button>
    </div>
</div>

<!-- ===== 详情弹窗 ===== -->
<div class="modal-overlay" id="detailModal">
    <div class="modal" id="detailContent"></div>
</div>

<!-- ===== 照片大图 ===== -->
<div class="lightbox" id="lightbox" onclick="closeLightbox()">
    <button class="lightbox-close">✕</button>
    <img id="lightboxImg" src="" alt="">
</div>

<script>
// ==================== 全局状态 ====================
let records = [];
let pendingPhotos = [];
let pendingPreviewUrls = [];
let editingRecordId = null;
let isSubmitting = false;
let token = localStorage.getItem('journal_token') || '';

// ==================== 登录 ====================
function doLogin() {
    const pw = document.getElementById('passwordInput').value;
    if (!pw) return;

    const formData = new FormData();
    formData.append('password', pw);
    fetch('/api/login', { method: 'POST', body: formData })
        .then(res => res.json())
        .then(data => {
            if (data.token) {
                token = data.token;
                localStorage.setItem('journal_token', token);
                document.getElementById('loginPage').style.display = 'none';
                document.getElementById('mainApp').style.display = 'block';
                document.getElementById('loginError').classList.remove('show');
                document.getElementById('passwordInput').value = '';
                loadRecords();
            }
        })
        .catch(() => {
            document.getElementById('loginError').classList.add('show');
        });
}

// 检查是否已登录
if (token) {
    fetch('/api/check-login', { headers: { 'Authorization': 'Bearer ' + token } })
        .then(res => {
            if (res.ok) {
                document.getElementById('loginPage').style.display = 'none';
                document.getElementById('mainApp').style.display = 'block';
                loadRecords();
            } else {
                localStorage.removeItem('journal_token');
                token = '';
            }
        });
}

// ==================== 工具函数 ====================
function formatTime(ts) {
    const d = new Date(ts);
    const pad = n => n < 10 ? '0' + n : '' + n;
    return {
        full: `${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日 ${pad(d.getHours())}:${pad(d.getMinutes())}`,
        year: d.getFullYear(),
        month: d.getMonth() + 1,
        day: d.getDate(),
        weekday: '星期' + ['日','一','二','三','四','五','六'][d.getDay()],
    };
}

function toast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 1800);
}

function pad(n) { return n < 10 ? '0' + n : '' + n; }

// ==================== API ====================
async function api(path, options = {}) {
    if (!options.headers) options.headers = {};
    options.headers['Authorization'] = 'Bearer ' + token;
    const res = await fetch(path, options);
    if (res.status === 401) {
        localStorage.removeItem('journal_token');
        location.reload();
        throw new Error('登录已过期');
    }
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: '请求失败' }));
        throw new Error(err.detail || '请求失败');
    }
    return res.json();
}

async function loadRecords() {
    document.getElementById('loading').style.display = 'block';
    try {
        records = await api('/api/records');
        renderTimeline();
    } catch (e) {
        toast('加载失败: ' + e.message);
    }
    document.getElementById('loading').style.display = 'none';
}

// ==================== 时间轴渲染 ====================
function renderTimeline() {
    const app = document.getElementById('app');
    const loading = document.getElementById('loading');

    if (records.length === 0) {
        app.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📸</div>
                <div class="empty-title">还没有记录哦~</div>
                <div class="empty-desc">点击右上角「添加记录」按钮<br>写下你们的第一条甜蜜记录吧</div>
                <button class="btn btn-primary" style="width:200px;margin:0 auto;" onclick="openAddModal()">开始记录</button>
            </div>`;
        return;
    }

    let html = '';
    records.forEach((r, i) => {
        const t = formatTime(r.createTime);
        const preview = r.content ? (r.content.length > 100 ? r.content.substring(0,100)+'...' : r.content) : '（无留言）';
        const hasPhoto = r.photos && r.photos.length > 0;

        html += `
        <div class="timeline-item">
            <div class="timeline-left">
                <div class="timeline-date-badge">
                    <span class="month">${t.month}月</span>
                    <span class="day">${t.day}</span>
                </div>
                <div class="timeline-line">
                    <div class="timeline-dot ${i===0?'first':''}"></div>
                </div>
            </div>
            <div class="timeline-right">
                <div class="timeline-card ${i===0?'first-card':''}" onclick="openDetail('${r.id}')">
                    ${hasPhoto ? `
                    <div class="card-photo">
                        <img src="/uploads/${r.photos[0]}" alt="" loading="lazy">
                        ${r.photos.length > 1 ? `<span class="photo-count-badge">${r.photos.length}张</span>` : ''}
                    </div>` : ''}
                    <div class="card-body">
                        <div class="card-text">${escapeHtml(preview)}</div>
                    </div>
                    <div class="card-footer">
                        <span class="card-time">${t.full}</span>
                        <button class="card-delete" onclick="event.stopPropagation();deleteRecord('${r.id}')" title="删除">🗑️</button>
                    </div>
                </div>
            </div>
        </div>`;
    });

    html += `<div style="text-align:center;padding:20px;color:#ccc;font-size:13px;">—— 已经到底啦 ——</div>`;
    app.innerHTML = html;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// ==================== 添加记录 ====================
function openAddModal() {
    editingRecordId = null;
    document.getElementById('addModalTitle').textContent = '📝 记录美好瞬间';
    document.getElementById('submitBtn').textContent = '💕 保存记录';
    resetForm();
    document.getElementById('addModal').classList.add('active');
}

function closeAddModal() {
    document.getElementById('addModal').classList.remove('active');
    resetForm();
}

function resetForm() {
    pendingPhotos = [];
    pendingPreviewUrls = [];
    document.getElementById('recordContent').value = '';
    document.getElementById('charCount').textContent = '0/500';
    document.getElementById('submitBtn').disabled = false;

    const now = new Date();
    document.getElementById('recordDate').value =
        now.getFullYear() + '-' + pad(now.getMonth()+1) + '-' + pad(now.getDate());
    document.getElementById('recordTime').value =
        pad(now.getHours()) + ':' + pad(now.getMinutes());

    renderPhotoPreviews();
}

function renderPhotoPreviews() {
    const container = document.getElementById('photoPreview');
    let html = '';

    pendingPreviewUrls.forEach((url, i) => {
        html += `
        <div class="photo-thumb-wrap">
            <img class="photo-thumb" src="${url}" alt="">
            <button class="photo-thumb-remove" onclick="removePhoto(${i})">✕</button>
        </div>`;
    });

    if (pendingPhotos.length < 9) {
        html += `
        <div class="photo-add-btn" onclick="document.getElementById('photoInput').click()">
            <span class="plus">+</span>
            <span>添加照片</span>
        </div>`;
    }

    container.innerHTML = html;
}

function onPhotosSelected(input) {
    const files = Array.from(input.files);
    files.forEach(f => {
        if (pendingPhotos.length >= 9) return;
        pendingPhotos.push(f);
        pendingPreviewUrls.push(URL.createObjectURL(f));
    });
    renderPhotoPreviews();
    input.value = '';
}

function removePhoto(index) {
    URL.revokeObjectURL(pendingPreviewUrls[index]);
    pendingPhotos.splice(index, 1);
    pendingPreviewUrls.splice(index, 1);
    renderPhotoPreviews();
}

function updateCharCount() {
    const len = document.getElementById('recordContent').value.length;
    const el = document.getElementById('charCount');
    el.textContent = len + '/500';
    el.className = 'char-count' + (len > 500 ? ' over' : '');
}

async function submitRecord() {
    if (isSubmitting) return;
    const content = document.getElementById('recordContent').value.trim();
    if (pendingPhotos.length === 0 && !content) {
        toast('请至少上传一张照片或写点留言~'); return;
    }
    if (content.length > 500) {
        toast('留言不能超过500字'); return;
    }

    isSubmitting = true;
    const btn = document.getElementById('submitBtn');
    btn.disabled = true;
    btn.textContent = '保存中...';

    try {
        // 1. 计算时间戳
        const dateVal = document.getElementById('recordDate').value;
        const timeVal = document.getElementById('recordTime').value;
        const createTime = new Date(dateVal + 'T' + timeVal + ':00').getTime();

        // 2. 创建记录
        const formData = new FormData();
        formData.append('content', content);
        formData.append('create_time', createTime);
        const record = await api('/api/records', { method: 'POST', body: formData });

        // 3. 上传照片
        if (pendingPhotos.length > 0) {
            const photoForm = new FormData();
            pendingPhotos.forEach(f => photoForm.append('files', f));
            await api(`/api/records/${record.id}/photos`, { method: 'POST', body: photoForm });
        }

        toast('记录成功 💕');
        closeAddModal();
        await loadRecords();
    } catch (e) {
        toast('保存失败: ' + e.message);
    }

    isSubmitting = false;
    btn.disabled = false;
    btn.textContent = '💕 保存记录';
}

// ==================== 详情弹窗 ====================
async function openDetail(id) {
    const record = records.find(r => r.id === id);
    if (!record) return;

    const t = formatTime(record.createTime);
    const hasPhoto = record.photos && record.photos.length > 0;

    let photosHtml = '';
    if (hasPhoto) {
        if (record.photos.length === 1) {
            photosHtml = `
            <div class="detail-photo-single" onclick="openLightbox('/uploads/${record.photos[0]}')">
                <img src="/uploads/${record.photos[0]}" alt="">
            </div>`;
        } else {
            photosHtml = '<div class="detail-photo-grid">';
            record.photos.forEach(p => {
                photosHtml += `
                <div class="detail-photo-item" onclick="openLightbox('/uploads/${p}')">
                    <img src="/uploads/${p}" alt="" loading="lazy">
                </div>`;
            });
            photosHtml += '</div>';
        }
    }

    const content = document.getElementById('detailContent');
    content.innerHTML = `
        <div class="modal-header">
            <div class="modal-title">📖 记录详情</div>
            <button class="modal-close" onclick="closeDetail()">✕</button>
        </div>

        <div class="detail-date-card">
            <div class="detail-weekday">${t.weekday}</div>
            <div class="detail-date-main">${t.month}月 / ${t.day}</div>
            <div class="detail-date-sub">${t.year}年 · ${t.full}</div>
            <button class="detail-edit-date-btn" onclick="toggleDateEdit('${record.id}')">✎ 修改日期</button>
            <div id="dateEditPanel-${record.id}" style="display:none;margin-top:14px;">
                <div class="datetime-row">
                    <input type="date" id="editDate-${record.id}" value="${document.getElementById('recordDate') ? document.getElementById('recordDate').value : new Date(record.createTime).toISOString().split('T')[0]}">
                    <input type="time" id="editTime-${record.id}" value="${pad(new Date(record.createTime).getHours())}:${pad(new Date(record.createTime).getMinutes())}">
                </div>
                <button class="detail-edit-date-btn" style="margin-top:8px;" onclick="saveDateEdit('${record.id}')">💾 保存日期</button>
            </div>
        </div>

        ${photosHtml}
        ${hasPhoto ? `<div style="text-align:center;font-size:12px;color:#bbb;margin-bottom:16px;">共 ${record.photos.length} 张照片，点击可查看大图</div>` : ''}

        ${record.content ? `
        <div class="detail-content-card">${escapeHtml(record.content)}</div>
        <div style="text-align:center;margin-bottom:20px;">
            <button class="btn-sm" onclick="copyContent('${escapeHtml(record.content).replace(/'/g, "\\'")}')">📋 复制文字</button>
        </div>` : ''}

        <div style="text-align:center;padding-top:10px;">
            <button class="btn-danger" onclick="deleteRecord('${record.id}')">🗑️ 删除记录</button>
        </div>
    `;

    // 设置编辑面板的日期默认值
    const d = new Date(record.createTime);
    const editDateEl = document.getElementById('editDate-' + record.id);
    const editTimeEl = document.getElementById('editTime-' + record.id);
    if (editDateEl) editDateEl.value = d.getFullYear() + '-' + pad(d.getMonth()+1) + '-' + pad(d.getDate());
    if (editTimeEl) editTimeEl.value = pad(d.getHours()) + ':' + pad(d.getMinutes());

    document.getElementById('detailModal').classList.add('active');
}

function closeDetail() {
    document.getElementById('detailModal').classList.remove('active');
}

function toggleDateEdit(id) {
    const panel = document.getElementById('dateEditPanel-' + id);
    panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
}

async function saveDateEdit(id) {
    const dateVal = document.getElementById('editDate-' + id).value;
    const timeVal = document.getElementById('editTime-' + id).value;
    const createTime = new Date(dateVal + 'T' + timeVal + ':00').getTime();

    const formData = new FormData();
    formData.append('create_time', createTime);
    await api('/api/records/' + id, { method: 'PUT', body: formData });

    toast('日期已更新');
    closeDetail();
    await loadRecords();
    // 重新打开详情
    setTimeout(() => openDetail(id), 300);
}

// ==================== 删除 ====================
async function deleteRecord(id) {
    if (!confirm('删除后无法恢复，确定吗？')) return;
    try {
        await api('/api/records/' + id, { method: 'DELETE' });
        toast('已删除');
        closeDetail();
        await loadRecords();
    } catch (e) {
        toast('删除失败: ' + e.message);
    }
}

// ==================== 复制 ====================
function copyContent(text) {
    const record = records.find(r => {
        const div = document.createElement('div');
        div.textContent = r.content;
        return div.innerHTML === text;
    });
    const rawText = record ? record.content : text;
    navigator.clipboard.writeText(rawText).then(() => {
        toast('已复制');
    }).catch(() => {
        toast('复制失败');
    });
}

// ==================== 照片大图 ====================
function openLightbox(url) {
    document.getElementById('lightboxImg').src = url;
    document.getElementById('lightbox').classList.add('active');
}

function closeLightbox() {
    document.getElementById('lightbox').classList.remove('active');
}

// ==================== 初始化 ====================
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
        closeAddModal();
        closeDetail();
        closeLightbox();
    }
});

loadRecords();
</script>

</div> <!-- /mainApp -->
</body>
</html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML


# ==================== 启动 ====================
if __name__ == "__main__":
    import uvicorn

    init_db()
    print("数据库已初始化")
    print("访问 http://127.0.0.1:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)
