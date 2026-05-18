require('dotenv').config();

const express = require('express');
const multer = require('multer');
const path = require('path');
const fs = require('fs');
const crypto = require('crypto');

const app = express();
const PORT = process.env.PORT || 3000;
const PASSWORD = process.env.PASSWORD || 'ourlove2024';
const DATA_DIR = path.join(__dirname, 'data');
const PHOTOS_DIR = path.join(DATA_DIR, 'photos');
const RECORDS_FILE = path.join(DATA_DIR, 'records.json');
const TOKEN_EXPIRY_MS = 30 * 24 * 60 * 60 * 1000; // 30 days

// Ensure directories exist
[DATA_DIR, PHOTOS_DIR].forEach(dir => {
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
});

// In-memory token store (survives until server restart)
const tokens = new Map();

// ==================== Data Helpers ====================
function readData() {
  try {
    if (!fs.existsSync(RECORDS_FILE)) {
      return { title: '我们的日记', records: [] };
    }
    const raw = fs.readFileSync(RECORDS_FILE, 'utf-8');
    return JSON.parse(raw);
  } catch (e) {
    return { title: '我们的日记', records: [] };
  }
}

function writeData(data) {
  fs.writeFileSync(RECORDS_FILE, JSON.stringify(data, null, 2), 'utf-8');
}

// ==================== Multer Config ====================
const storage = multer.diskStorage({
  destination: PHOTOS_DIR,
  filename: (req, file, cb) => {
    const ext = path.extname(file.originalname) || '.jpg';
    const name = crypto.randomBytes(12).toString('hex') + ext;
    cb(null, name);
  }
});

const upload = multer({
  storage,
  limits: { fileSize: 10 * 1024 * 1024 }, // 10MB per file
  fileFilter: (req, file, cb) => {
    if (file.mimetype.startsWith('image/')) {
      cb(null, true);
    } else {
      cb(new Error('只允许上传图片文件'));
    }
  }
});

// ==================== Auth Middleware ====================
function authMiddleware(req, res, next) {
  const token = req.headers['x-auth-token'] || req.query.token;
  if (!token) return res.status(401).json({ error: '未登录' });

  const tokenData = tokens.get(token);
  if (!tokenData) return res.status(401).json({ error: '登录已过期，请重新登录' });

  if (Date.now() - tokenData.createdAt > TOKEN_EXPIRY_MS) {
    tokens.delete(token);
    return res.status(401).json({ error: '登录已过期，请重新登录' });
  }

  req.tokenData = tokenData;
  next();
}

// ==================== Static Files ====================
app.use(express.static(path.join(__dirname, 'public')));
app.use('/api/photos', express.static(PHOTOS_DIR));

// ==================== Auth Routes ====================
app.post('/api/login', express.json(), (req, res) => {
  const { password } = req.body;
  if (!password) return res.status(400).json({ error: '请输入密码' });

  if (password !== PASSWORD) {
    return res.status(403).json({ error: '密码错误' });
  }

  const token = crypto.randomUUID();
  tokens.set(token, { createdAt: Date.now() });

  res.json({ token });
});

app.post('/api/logout', authMiddleware, (req, res) => {
  const token = req.headers['x-auth-token'];
  tokens.delete(token);
  res.json({ ok: true });
});

// ==================== Title Routes ====================
app.get('/api/title', authMiddleware, (req, res) => {
  const data = readData();
  res.json({ title: data.title });
});

app.put('/api/title', authMiddleware, express.json(), (req, res) => {
  const { title } = req.body;
  if (!title || !title.trim()) return res.status(400).json({ error: '标题不能为空' });

  const data = readData();
  data.title = title.trim();
  writeData(data);
  res.json({ title: data.title });
});

// ==================== Records Routes ====================
app.get('/api/records', authMiddleware, (req, res) => {
  const data = readData();
  const records = data.records.sort((a, b) => {
    if (a.date !== b.date) return b.date.localeCompare(a.date);
    return b.createdAt.localeCompare(a.createdAt);
  });
  res.json({ records });
});

app.post('/api/records', authMiddleware, express.json(), (req, res) => {
  const { id, date, text, photos } = req.body;

  if (!id || !date) return res.status(400).json({ error: '缺少必填字段' });

  const data = readData();
  const record = {
    id,
    date,
    text: text || '',
    photos: photos || [],
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString()
  };

  data.records.push(record);
  writeData(data);

  res.json({ record });
});

app.put('/api/records/:id', authMiddleware, express.json(), (req, res) => {
  const { id } = req.params;
  const { date, text, photos } = req.body;
  const data = readData();

  const idx = data.records.findIndex(r => r.id === id);
  if (idx === -1) return res.status(404).json({ error: '记录不存在' });

  if (date) data.records[idx].date = date;
  if (text !== undefined) data.records[idx].text = text;
  if (photos !== undefined) data.records[idx].photos = photos;
  data.records[idx].updatedAt = new Date().toISOString();

  writeData(data);
  res.json({ record: data.records[idx] });
});

app.delete('/api/records/:id', authMiddleware, (req, res) => {
  const { id } = req.params;
  const data = readData();

  const record = data.records.find(r => r.id === id);
  if (!record) return res.status(404).json({ error: '记录不存在' });

  // Delete associated photo files
  if (record.photos && record.photos.length > 0) {
    for (const photoUrl of record.photos) {
      const filename = path.basename(photoUrl);
      const filepath = path.join(PHOTOS_DIR, filename);
      if (fs.existsSync(filepath)) {
        try { fs.unlinkSync(filepath); } catch (e) { /* ignore */ }
      }
    }
  }

  data.records = data.records.filter(r => r.id !== id);
  writeData(data);
  res.json({ ok: true });
});

// ==================== Photo Upload ====================
app.post('/api/photos/upload', authMiddleware, upload.array('photos', 20), (req, res) => {
  const files = req.files || [];
  const urls = files.map(f => '/api/photos/' + f.filename);
  res.json({ urls });
});

// Clean up orphaned photos (on any photo, remove unreferenced)
app.post('/api/photos/cleanup', authMiddleware, express.json(), (req, res) => {
  const data = readData();
  const usedFilenames = new Set();

  for (const record of data.records) {
    if (record.photos) {
      for (const url of record.photos) {
        usedFilenames.add(path.basename(url));
      }
    }
  }

  let deleted = 0;
  const existingFiles = fs.readdirSync(PHOTOS_DIR);
  for (const file of existingFiles) {
    if (!usedFilenames.has(file)) {
      try {
        fs.unlinkSync(path.join(PHOTOS_DIR, file));
        deleted++;
      } catch (e) { /* ignore */ }
    }
  }

  res.json({ deleted });
});

// ==================== Export / Import (no auth required — user provides own security) ====================
app.get('/api/export', authMiddleware, (req, res) => {
  const data = readData();
  const exportData = {
    title: data.title,
    exportedAt: new Date().toISOString(),
    schemaVersion: 1,
    records: data.records
  };
  res.setHeader('Content-Disposition', 'attachment; filename=journal-backup.json');
  res.json(exportData);
});

app.post('/api/import', authMiddleware, express.json({ limit: '50mb' }), (req, res) => {
  const imported = req.body;
  if (!imported.records || !Array.isArray(imported.records)) {
    return res.status(400).json({ error: '无效的备份文件格式' });
  }

  const data = readData();
  let newCount = 0;
  let updatedCount = 0;

  for (const importedRecord of imported.records) {
    if (!importedRecord.id || !importedRecord.date) continue;

    const existingIdx = data.records.findIndex(r => r.id === importedRecord.id);
    if (existingIdx === -1) {
      data.records.push(importedRecord);
      newCount++;
    } else {
      const existingUpdated = data.records[existingIdx].updatedAt || data.records[existingIdx].createdAt;
      const importedUpdated = importedRecord.updatedAt || importedRecord.createdAt;
      if (importedUpdated > existingUpdated) {
        data.records[existingIdx] = importedRecord;
        updatedCount++;
      }
    }
  }

  if (imported.title) {
    data.title = imported.title;
  }

  writeData(data);
  res.json({ newCount, updatedCount, totalRecords: data.records.length });
});

// ==================== Error Handler ====================
app.use((err, req, res, next) => {
  if (err instanceof multer.MulterError) {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(413).json({ error: '文件过大，单张照片不能超过10MB' });
    }
    return res.status(400).json({ error: '文件上传错误: ' + err.message });
  }
  console.error(err);
  res.status(500).json({ error: '服务器内部错误' });
});

// ==================== Start ====================
app.listen(PORT, () => {
  console.log(`服务器已启动: http://localhost:${PORT}`);
  console.log(`密码: ${PASSWORD}`);
  console.log(`数据目录: ${DATA_DIR}`);
});
