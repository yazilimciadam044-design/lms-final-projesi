import subprocess
import sys
import time
import os
import socket

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def main():
    print("="*50)
    print("Yapay Zeka Destekli LMS Baslatiliyor...")
    print("="*50)

    # Port kontrolü
    if is_port_in_use(8000):
        print("UYARI: 8000 portu su anda kullanimda! Baska bir FastAPI servisi calisiyor olabilir.")
        print("Lutfen once eski islemleri sonlandirin.")
        sys.exit(1)

    if is_port_in_use(8501):
        print("UYARI: 8501 portu su anda kullanimda! Baska bir Streamlit servisi calisiyor olabilir.")
        print("Lutfen once eski islemleri sonlandirin.")
        sys.exit(1)

    print("\n[1/2] FastAPI AI Servisi baslatiliyor (Port 8000)...")
    fastapi_process = subprocess.Popen([sys.executable, "-m", "uvicorn", "ai_service:app", "--reload"])

    print("FastAPI'nin hazir olmasi bekleniyor...")
    time.sleep(3) 

    print("\n[2/2] Streamlit arayuzu baslatiliyor (Port 8501)...")
    streamlit_process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py"])

    print("\nSistem basariyla baslatildi!")
    print("Ogretmen ve Ogrenci paneli icin tarayicinizda acilan sekmeyi kullanin.")
    print("Swagger API dokumantasyonu: http://127.0.0.1:8000/docs")
    print("\nKapatmak icin CTRL+C tuslarina basin.")
    print("="*50)

    try:
        fastapi_process.wait()
        streamlit_process.wait()
    except KeyboardInterrupt:
        print("\n\nSistem kapatiliyor...")
        fastapi_process.terminate()
        streamlit_process.terminate()
        fastapi_process.wait()
        streamlit_process.wait()
        print("Sistem basariyla kapatildi.")

if __name__ == "__main__":
    main()
