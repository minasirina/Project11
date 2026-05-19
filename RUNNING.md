# How to Run and Check the RID System

You need two terminals: one for the backend and one for the frontend.

## 1. Install OCR system packages

Run this once on your machine:

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-hye
```

## 2. Start the backend

From the project root:

```bash
bash scripts/run_backend.sh
```

The backend should start on:

```text
http://localhost:8000
```

Check it in your browser:

```text
http://localhost:8000/health
```

You should see JSON similar to:

```json
{
  "status": "healthy",
  "service": "RID System",
  "version": "1.0.0"
}
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

## 3. Start the frontend

Open a second terminal and run:

```bash
bash scripts/run_frontend.sh
```

The frontend should start on:

```text
http://localhost:5173
```

Open that URL in your browser.

## 4. Quick check without real PDFs

Use the **Load demo data** button. This checks that the interface works without
calling the backend.

## 5. Check backend connection from the interface

Set:

```text
Documented monthly income = 500000
Total monthly debt = 200000
```

DTI becomes 40%, so documents are not required. Click **Run backend analysis**.
You should receive:

```text
STANDARD_CREDIT_PROCESSING
```

This confirms the frontend can call the backend.

## 6. Check full RID analysis with PDFs

Set:

```text
Documented monthly income = 250000
Total monthly debt = 180000
```

DTI becomes 72%, so RID activates and asks for:

1. Property ownership certificate PDF
2. Bank statement PDF

Upload both PDFs and click **Run backend analysis**.

## Troubleshooting

### Frontend says backend is not running

Make sure the backend terminal is still running and visit:

```text
http://localhost:8000/health
```

### OCR does not work on scanned PDFs

Install:

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-hye
```

Then restart the backend.

### Port already in use

Stop the old process or change the port in the command. The frontend expects the
backend at `http://localhost:8000` unless you set:

```bash
VITE_API_BASE_URL=http://localhost:8001 npm run dev
```
