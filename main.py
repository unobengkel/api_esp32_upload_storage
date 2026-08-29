from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import requests
import time
import uuid
import os
from dotenv import load_dotenv

# Memuat variabel environment dari file .env
load_dotenv()

app = FastAPI(title="KameraTamu Middleware Server")

# Konfigurasi CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# KONFIGURASI ENVIRONMENT & CONSTANTS
# ==========================================
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
TARGET_BUCKET = os.getenv("TARGET_BUCKET", "photos")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL dan SUPABASE_KEY wajib dikonfigurasi pada file .env")

HEADERS_SUPA = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
}


# ==========================================
# HELPER FUNCTION: STORAGE UPLOAD
# ==========================================

def upload_to_supabase_storage(image_bytes: bytes, custom_filename: str = None) -> str:
    """
    Mengunggah byte gambar langsung ke Supabase Storage Bucket.
    """
    file_name = custom_filename or f"photo_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
    storage_url = f"{SUPABASE_URL}/storage/v1/object/{TARGET_BUCKET}/{file_name}"
    
    headers = HEADERS_SUPA.copy()
    headers["Content-Type"] = "image/jpeg"
    
    res = requests.post(storage_url, headers=headers, data=image_bytes)
    
    if res.status_code in [200, 201]:
        return file_name
    else:
        raise HTTPException(status_code=500, detail=f"Gagal upload ke Supabase Storage: {res.text}")


# ==========================================
# ENDPOINT UTAMA (2 STEPS)
# ==========================================

@app.post("/upload-image/{slug}")
async def process_camera_image(slug: str, image: UploadFile = File(...)):
    try:
        # ---------------------------------------------------------
        # LANGKAH 1: TERIMA GAMBAR (RECEIVE IMAGE)
        # ---------------------------------------------------------
        image_bytes = await image.read()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="File gambar kosong atau tidak valid.")
        
        print(f"[LANGKAH 1] Gambar diterima untuk slug '{slug}' (Ukuran: {len(image_bytes)} bytes)")

        # ---------------------------------------------------------
        # LANGKAH 2: UPLOAD KE STORAGE (UPLOAD TO STORAGE)
        # ---------------------------------------------------------
        uploaded_file_name = upload_to_supabase_storage(image_bytes)
        print(f"[LANGKAH 2] Gambar berhasil diunggah ke Supabase Storage dengan nama: {uploaded_file_name}")

        return JSONResponse(content={
            "status": "success",
            "message": "Gambar berhasil diterima dan diunggah ke storage.",
            "slug": slug,
            "file_name": uploaded_file_name
        })

    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content={"error": e.detail})
    except Exception as e:
        print(f"[FATAL ERROR] {str(e)}")
        return JSONResponse(status_code=500, content={"error": f"Internal Server Error: {str(e)}"})
