from fastapi import FastAPI, HTTPException
import os
import logging
from google import genai
from groq import Groq
from dotenv import load_dotenv
from models import TextAnalysisRequest, SummarizeRequest, QuizGenerateRequest, AIResponse

load_dotenv()

# Logging ayarları
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="LMS AI Service API", version="2.0")

# API Anahtarlarını Al
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Gemini Ayarları
gemini_client = None
if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
        logger.info("Gemini API baglantisi hazir.")
    except Exception as e:
        logger.error(f"Gemini API baglanti hatasi: {e}")

# Groq Ayarları
groq_client = None
if GROQ_API_KEY:
    try:
        groq_client = Groq(api_key=GROQ_API_KEY)
        logger.info("Groq API baglantisi hazir.")
    except Exception as e:
        logger.error(f"Groq API baglanti hatasi: {e}")


def get_gemini_response(prompt: str) -> str:
    if not gemini_client:
        raise ValueError("Gemini API anahtari ayarlanmamis veya gecersiz. .env dosyanizi kontrol edin.")
    response = gemini_client.models.generate_content(model='gemini-2.5-flash', contents=prompt)
    return response.text


def get_groq_response(prompt: str) -> str:
    if not groq_client:
        raise ValueError("Groq API anahtari ayarlanmamis veya gecersiz. .env dosyanizi kontrol edin.")
    chat_completion = groq_client.chat.completions.create(
        messages=[{"role": "user", "content": prompt}],
        model="llama-3.1-8b-instant",
    )
    return chat_completion.choices[0].message.content


def get_ai_response(prompt: str, model: str) -> tuple:
    """AI yanıtı al. (result, model_used) döner."""
    if model.lower() == "gemini":
        return get_gemini_response(prompt), "Gemini"
    elif model.lower() == "groq":
        return get_groq_response(prompt), "Groq"
    else:
        raise ValueError("Gecersiz model secimi. 'gemini' veya 'groq' kullanin.")


@app.get("/")
def read_root():
    return {"message": "LMS AI Servisine Hos Geldiniz!", "version": "2.0", "docs": "/docs"}


@app.get("/health")
def health_check():
    """Servis sağlık kontrolü."""
    return {
        "status": "healthy",
        "gemini_available": gemini_client is not None,
        "groq_available": groq_client is not None,
    }


@app.post("/api/summarize", response_model=AIResponse)
def summarize_text(req: SummarizeRequest):
    prompt = f"Lutfen asagidaki metni egitim amacli, madde madde ve anlasilir sekilde ozetle:\n\n{req.text}"
    try:
        result, model_used = get_ai_response(prompt, req.model)
        logger.info(f"Ozetleme basarili. Model: {model_used}")
        return AIResponse(result=result, model_used=model_used)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Ozetleme hatasi: {e}")
        raise HTTPException(status_code=500, detail=f"AI servisi hatasi: {str(e)}")


@app.post("/api/analyze", response_model=AIResponse)
def analyze_text(req: TextAnalysisRequest):
    prompt = (
        "Bir ogretmen gibi davranarak, asagidaki ogrenci metnini analiz et. "
        "Guclu yonlerini, zayif yonlerini ve gelisim alanlarini belirterek "
        "yapici geri bildirim ver. Markdown formatinda yanit ver:\n\n"
        f"{req.text}"
    )
    try:
        result, model_used = get_ai_response(prompt, req.model)
        logger.info(f"Analiz basarili. Model: {model_used}")
        return AIResponse(result=result, model_used=model_used)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Analiz hatasi: {e}")
        raise HTTPException(status_code=500, detail=f"AI servisi hatasi: {str(e)}")


@app.post("/api/generate-quiz")
def generate_quiz(req: QuizGenerateRequest):
    """Kurs içeriğinden otomatik quiz soruları üret."""
    prompt = f"""Asagidaki egitim iceriginden {req.num_questions} adet coktan secmeli soru olustur.
Her soru icin 4 secenek (A, B, C, D) ve dogru cevabi belirt.

Yanitini KESINLIKLE sadece asagidaki JSON formatinda ver, baska hicbir aciklama veya metin ekleme:
[
  {{
    "question": "Soru metni buraya",
    "option_a": "A sikki",
    "option_b": "B sikki",
    "option_c": "C sikki",
    "option_d": "D sikki",
    "correct": "A"
  }}
]

Icerik:
{req.text}"""

    try:
        result, model_used = get_ai_response(prompt, req.model)
        logger.info(f"Quiz uretimi basarili. Model: {model_used}")
        return {"result": result, "model_used": model_used}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Quiz uretim hatasi: {e}")
        raise HTTPException(status_code=500, detail=f"AI servisi hatasi: {str(e)}")
