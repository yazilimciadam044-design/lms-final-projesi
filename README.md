# Yapay Zeka Destekli Eğitim Yönetim Sistemi (LMS)

Bu proje, öğretmenlerin kurs ve içerik oluşturabildiği, öğrencilerin ise bu içerikleri görüntüleyip yapay zeka (Gemini ve Groq) desteği ile özetleyebildiği ve kendi yazdıkları metinleri analiz ettirebildiği bir LMS'dir.

## Teknolojiler
- **Arayüz:** Streamlit
- **Arka Uç (AI Servisleri):** FastAPI
- **Veritabanı:** SQLite (SQLAlchemy ORM ile)
- **Yapay Zeka:** Google Gemini API ve Groq API

## Kurulum Adımları

1. **Gereksinimleri Yükleyin**
   ```bash
   pip install -r requirements.txt
   ```

2. **API Anahtarlarını Ayarlayın**
   * `.env.example` dosyasının adını `.env` olarak değiştirin veya yeni bir `.env` dosyası oluşturun.
   * İçerisine API anahtarlarınızı ekleyin:
     ```env
     GEMINI_API_KEY=sizin_gemini_api_anahtariniz
     GROQ_API_KEY=sizin_groq_api_anahtariniz
     ```
   *Not: Hangi modeli kullanacaksanız o API anahtarının olması yeterlidir.*

3. **Uygulamayı Çalıştırın**
   Uygulamanın hem Streamlit arayüzü hem de FastAPI servisleri bulunmaktadır. İkisini birden tek komutla çalıştırmak için:
   ```bash
   python run.py
   ```
   
   Eğer ayrı ayrı çalıştırmak isterseniz:
   * **Terminal 1:** `uvicorn ai_service:app --reload` (FastAPI)
   * **Terminal 2:** `streamlit run app.py` (Streamlit)

## Kullanım
* **Kayıt ve Giriş:** İlk ekranda öğretmen (teacher) veya öğrenci (student) olarak kayıt olabilirsiniz.
* **Öğretmen Paneli:** Yeni kurs oluşturun ve öğrencilerin yazdığı metinlere verilen yapay zeka geri bildirimlerini inceleyin.
* **Öğrenci Paneli:** Kayıtlı kursların içeriklerini okuyun, yapay zeka butonu ile özet çıkartın ve ödev metinlerinizi yapay zekaya analiz ettirin.

## GitHub Deploy İçin Not
Projeyi GitHub'a yüklerken `.env` dosyanızı yoksaymayı unutmayın (zaten `.gitignore` kullanmalısınız). Sadece `.env.example` dosyasını paylaşın.
