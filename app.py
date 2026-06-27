import streamlit as st
import json
import datetime
import os
from database import engine, Base, SessionLocal
from models import (User, Course, CourseContent, Submission,
                    Enrollment, Quiz, QuizQuestion, QuizAttempt,
                    Notification, Progress, TextAnalysisRequest, SummarizeRequest, QuizGenerateRequest)
from ai_service import summarize_text, analyze_text, generate_quiz
from werkzeug.security import generate_password_hash, check_password_hash

# ============================================================
# Veritabanı tablolarını oluştur
# ============================================================
Base.metadata.create_all(bind=engine)

st.set_page_config(
    page_title="AI Destekli LMS",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ============================================================
# Özel CSS — Modern ve Premium Tasarım
# ============================================================
st.markdown("""
<style>
    /* Gradient Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white !important;
        border: none;
        border-radius: 10px;
        padding: 0.5rem 1.5rem;
        font-weight: 600;
        letter-spacing: 0.5px;
        transition: all 0.3s ease;
        box-shadow: 0 2px 10px rgba(102, 126, 234, 0.3);
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.5);
        color: white !important;
    }
    /* Sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 50%, #0f0c29 100%);
    }
    /* Progress bar gradient */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #667eea, #764ba2);
    }
    /* Custom card */
    .custom-card {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.08) 0%, rgba(118, 75, 162, 0.08) 100%);
        border: 1px solid rgba(102, 126, 234, 0.2);
        border-radius: 14px;
        padding: 1.2rem 1.5rem;
        margin: 0.5rem 0;
    }
    /* Stat card */
    .stat-card {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.12) 0%, rgba(118, 75, 162, 0.12) 100%);
        border: 1px solid rgba(102, 126, 234, 0.25);
        border-radius: 16px;
        padding: 1.2rem;
        text-align: center;
        min-height: 120px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .stat-card .stat-icon { font-size: 1.8rem; margin-bottom: 0.3rem; }
    .stat-card .stat-value {
        font-size: 2rem; font-weight: 800; margin: 0;
        background: linear-gradient(135deg, #667eea, #764ba2);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .stat-card .stat-label { color: #a0a0b0; font-size: 0.85rem; margin: 0.3rem 0 0 0; }
    /* Gradient header */
    .gradient-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        font-size: 2.2rem; font-weight: 800; margin-bottom: 0.5rem;
    }
    /* Gradient divider */
    .gradient-divider {
        height: 2px;
        background: linear-gradient(90deg, transparent, #667eea, #764ba2, transparent);
        border: none; margin: 1rem 0;
    }
    /* Notification badge */
    .notif-unread {
        background: rgba(231, 76, 60, 0.15);
        border-left: 3px solid #e74c3c;
        padding: 0.8rem 1rem; border-radius: 0 8px 8px 0;
        margin: 0.3rem 0;
    }
    .notif-read {
        background: rgba(255,255,255,0.03);
        border-left: 3px solid rgba(255,255,255,0.1);
        padding: 0.8rem 1rem; border-radius: 0 8px 8px 0;
        margin: 0.3rem 0;
    }
    /* Quiz option styling */
    .quiz-correct { color: #2ecc71; font-weight: bold; }
    .quiz-wrong { color: #e74c3c; font-weight: bold; }
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ============================================================
# Session State
# ============================================================
_defaults = {
    "user_id": None,
    "role": None,
    "username": None,
    "viewing_course_id": None,
    "taking_quiz_id": None,
    "generated_quiz_data": None,
    "quiz_submitted": False,
}
for _k, _v in _defaults.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ============================================================
# Veritabanı oturumu
# ============================================================
db = SessionLocal()

# ============================================================
# Yardımcı Fonksiyonlar
# ============================================================

def send_notification(user_id, message, notif_type="info"):
    """Kullanıcıya bildirim gönder."""
    notif = Notification(user_id=user_id, message=message, notif_type=notif_type)
    db.add(notif)
    db.commit()

def get_unread_count():
    """Okunmamış bildirim sayısı."""
    if st.session_state.user_id is None:
        return 0
    return db.query(Notification).filter(
        Notification.user_id == st.session_state.user_id,
        Notification.is_read == 0
    ).count()

def get_course_progress(student_id, course_id):
    """Kurs ilerleme yüzdesini hesapla."""
    contents = db.query(CourseContent).filter(CourseContent.course_id == course_id).all()
    if not contents:
        return 100
    completed = db.query(Progress).filter(
        Progress.student_id == student_id,
        Progress.content_id.in_([c.id for c in contents])
    ).count()
    return int((completed / len(contents)) * 100)

def is_course_completed(student_id, course_id):
    """Kurs tamamlandı mı?"""
    if get_course_progress(student_id, course_id) < 100:
        return False
    quizzes = db.query(Quiz).filter(Quiz.course_id == course_id).all()
    if not quizzes:
        return True
    for quiz in quizzes:
        best = db.query(QuizAttempt).filter(
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.student_id == student_id
        ).order_by(QuizAttempt.score.desc()).first()
        if best and best.total_questions > 0 and (best.score / best.total_questions) >= 0.6:
            return True
    return False

def generate_certificate_pdf(student_name, course_title, completion_date):
    """PDF sertifika oluştur."""
    from fpdf import FPDF
    pdf = FPDF(orientation='L', unit='mm', format='A4')
    pdf.add_page()

    # Font ayarı — Windows Arial (Türkçe destekli)
    font_name = 'Helvetica'
    try:
        font_dir = os.path.join(os.environ.get('WINDIR', 'C:\\Windows'), 'Fonts')
        arial = os.path.join(font_dir, 'arial.ttf')
        arialbd = os.path.join(font_dir, 'arialbd.ttf')
        ariali = os.path.join(font_dir, 'ariali.ttf')
        if os.path.exists(arial):
            pdf.add_font('TrArial', '', arial)
            font_name = 'TrArial'
        if os.path.exists(arialbd):
            pdf.add_font('TrArial', 'B', arialbd)
        if os.path.exists(ariali):
            pdf.add_font('TrArial', 'I', ariali)
    except Exception:
        font_name = 'Helvetica'

    # Arka plan
    pdf.set_fill_color(250, 250, 255)
    pdf.rect(0, 0, 297, 210, 'F')

    # Çerçeveler
    pdf.set_draw_color(100, 126, 234)
    pdf.set_line_width(3)
    pdf.rect(8, 8, 281, 194)
    pdf.set_draw_color(150, 160, 220)
    pdf.set_line_width(1)
    pdf.rect(14, 14, 269, 182)

    # Başlık
    pdf.set_font(font_name, 'B', 38)
    pdf.set_text_color(100, 126, 234)
    pdf.set_y(32)
    pdf.cell(0, 20, 'BASARI SERTIFIKASI', align='C', new_x="LMARGIN", new_y="NEXT")

    # Dekoratif çizgi
    pdf.set_draw_color(100, 126, 234)
    pdf.set_line_width(1.5)
    pdf.line(80, 57, 217, 57)

    # Alt metin
    pdf.set_font(font_name, '', 14)
    pdf.set_text_color(120, 120, 120)
    pdf.set_y(64)
    pdf.cell(0, 10, 'Bu belge', align='C', new_x="LMARGIN", new_y="NEXT")

    # Öğrenci adı
    pdf.set_font(font_name, 'B', 28)
    pdf.set_text_color(50, 50, 80)
    pdf.set_y(78)
    pdf.cell(0, 14, student_name, align='C', new_x="LMARGIN", new_y="NEXT")

    # Açıklama
    pdf.set_font(font_name, '', 14)
    pdf.set_text_color(120, 120, 120)
    pdf.set_y(98)
    pdf.cell(0, 10, 'adli ogrencinin asagidaki kursu basariyla tamamladigini belgeler:', align='C', new_x="LMARGIN", new_y="NEXT")

    # Kurs adı
    pdf.set_font(font_name, 'B', 24)
    pdf.set_text_color(100, 126, 234)
    pdf.set_y(116)
    pdf.cell(0, 14, course_title, align='C', new_x="LMARGIN", new_y="NEXT")

    # Tarih
    pdf.set_font(font_name, '', 12)
    pdf.set_text_color(150, 150, 150)
    pdf.set_y(152)
    pdf.cell(0, 10, f'Tamamlanma Tarihi: {completion_date}', align='C', new_x="LMARGIN", new_y="NEXT")

    # İmza çizgisi
    pdf.set_draw_color(180, 180, 180)
    pdf.set_line_width(0.5)
    pdf.line(110, 177, 187, 177)
    pdf.set_font(font_name, 'I', 11)
    pdf.set_text_color(150, 150, 150)
    pdf.set_y(179)
    pdf.cell(0, 8, 'AI Destekli LMS Sistemi', align='C')

    return bytes(pdf.output())

def render_stat_card(icon, value, label):
    """İstatistik kartı HTML'i döndür."""
    return f"""
    <div class="stat-card">
        <div class="stat-icon">{icon}</div>
        <div class="stat-value">{value}</div>
        <div class="stat-label">{label}</div>
    </div>
    """


# ============================================================
# GİRİŞ / KAYIT SAYFASI
# ============================================================

def login_register_page():
    col_spacer1, col_main, col_spacer2 = st.columns([1, 2, 1])
    with col_main:
        st.markdown('<div class="gradient-header">🎓 AI Destekli LMS</div>', unsafe_allow_html=True)
        st.markdown("Yapay zeka destekli modern eğitim platformuna hoş geldiniz.")
        st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

        tab1, tab2 = st.tabs(["🔑 Giriş Yap", "📝 Kayıt Ol"])

        with tab1:
            with st.form("login_form"):
                log_username = st.text_input("Kullanıcı Adı", key="login_user")
                log_password = st.text_input("Şifre", type="password", key="login_pass")
                submitted = st.form_submit_button("Giriş Yap")
                if submitted:
                    if not log_username or not log_password:
                        st.error("Lütfen tüm alanları doldurun.")
                    else:
                        user = db.query(User).filter(User.username == log_username).first()
                        if user and check_password_hash(user.password, log_password):
                            st.session_state.user_id = user.id
                            st.session_state.role = user.role
                            st.session_state.username = user.username
                            st.success(f"Hoş geldin, {user.username}! 🎉")
                            st.rerun()
                        else:
                            st.error("Hatalı kullanıcı adı veya şifre!")

        with tab2:
            with st.form("register_form"):
                reg_username = st.text_input("Kullanıcı Adı", key="reg_user")
                reg_password = st.text_input("Şifre", type="password", key="reg_pass")
                reg_password2 = st.text_input("Şifre Tekrar", type="password", key="reg_pass2")
                role = st.selectbox("Rol", ["student", "teacher"], format_func=lambda x: "Öğrenci" if x == "student" else "Öğretmen")
                submitted = st.form_submit_button("Kayıt Ol")
                if submitted:
                    if not reg_username or not reg_password:
                        st.error("Lütfen tüm alanları doldurun.")
                    elif reg_password != reg_password2:
                        st.error("Şifreler eşleşmiyor!")
                    elif len(reg_password) < 4:
                        st.error("Şifre en az 4 karakter olmalı.")
                    elif db.query(User).filter(User.username == reg_username).first():
                        st.error("Bu kullanıcı adı zaten alınmış!")
                    else:
                        hashed = generate_password_hash(reg_password)
                        new_user = User(username=reg_username, password=hashed, role=role)
                        db.add(new_user)
                        db.commit()
                        st.success("Kayıt başarılı! Giriş sekmesinden giriş yapabilirsiniz. ✅")


# ============================================================
# ÖĞRENCİ SAYFALARI
# ============================================================

def student_main():
    # Sidebar
    st.sidebar.markdown("### 🎓 Öğrenci Paneli")
    st.sidebar.markdown(f"Merhaba, **{st.session_state.username}** 👋")
    st.sidebar.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

    unread = get_unread_count()
    notif_label = f"🔔 Bildirimler ({unread})" if unread > 0 else "🔔 Bildirimler"

    page = st.sidebar.radio("Menü", [
        "🏠 Ana Sayfa",
        "🔍 Kurs Keşfet",
        "📚 Kurslarım",
        "🧠 Quizler",
        "✍️ Ödev Teslimi",
        "🏆 Sertifikalarım",
        notif_label,
    ], label_visibility="collapsed")

    st.sidebar.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)
    if st.sidebar.button("🚪 Çıkış Yap", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    # Sayfa yönlendirme
    if page == "🏠 Ana Sayfa":
        student_home()
    elif page == "🔍 Kurs Keşfet":
        student_browse_courses()
    elif page == "📚 Kurslarım":
        student_my_courses()
    elif page == "🧠 Quizler":
        student_quizzes()
    elif page == "✍️ Ödev Teslimi":
        student_submissions()
    elif page == "🏆 Sertifikalarım":
        student_certificates()
    else:
        student_notifications()


def student_home():
    st.markdown('<div class="gradient-header">🏠 Ana Sayfa</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    enrolled_count = db.query(Enrollment).filter(Enrollment.student_id == uid).count()
    quiz_count = db.query(QuizAttempt).filter(QuizAttempt.student_id == uid).count()
    sub_count = db.query(Submission).filter(Submission.student_id == uid).count()

    # Ortalama quiz puanı
    attempts = db.query(QuizAttempt).filter(QuizAttempt.student_id == uid).all()
    if attempts:
        avg_score = sum((a.score / a.total_questions * 100) for a in attempts if a.total_questions > 0) / len(attempts)
    else:
        avg_score = 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(render_stat_card("📚", enrolled_count, "Kayıtlı Kurs"), unsafe_allow_html=True)
    with c2:
        st.markdown(render_stat_card("🧠", quiz_count, "Çözülen Quiz"), unsafe_allow_html=True)
    with c3:
        st.markdown(render_stat_card("✍️", sub_count, "Teslim Edilen"), unsafe_allow_html=True)
    with c4:
        st.markdown(render_stat_card("📊", f"%{avg_score:.0f}", "Ort. Quiz Puanı"), unsafe_allow_html=True)

    st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

    # Son bildirimler
    notifs = db.query(Notification).filter(Notification.user_id == uid).order_by(Notification.created_at.desc()).limit(5).all()
    if notifs:
        st.subheader("🔔 Son Bildirimler")
        for n in notifs:
            css_class = "notif-unread" if n.is_read == 0 else "notif-read"
            st.markdown(f'<div class="{css_class}">📌 {n.message} <br><small style="color:#888">{n.created_at.strftime("%d.%m.%Y %H:%M")}</small></div>', unsafe_allow_html=True)


def handle_enroll(uid, course_id, course_title):
    try:
        session = SessionLocal()
        enrollment = Enrollment(student_id=uid, course_id=course_id)
        session.add(enrollment)
        
        notif = Notification(user_id=uid, message=f"'{course_title}' kursuna başarıyla kayıt oldunuz! 🎉", notif_type="success")
        session.add(notif)
        
        session.commit()
        session.close()
    except Exception as e:
        print(f"Kayıt olma hatası: {e}")

def handle_unenroll(uid, course_id):
    try:
        session = SessionLocal()
        session.query(Enrollment).filter(Enrollment.student_id == uid, Enrollment.course_id == course_id).delete()
        session.commit()
        session.close()
    except Exception as e:
        print(f"Kayıt silme hatası: {e}")

def student_browse_courses():
    st.markdown('<div class="gradient-header">🔍 Kurs Keşfet</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id
    courses = db.query(Course).all()

    if not courses:
        st.info("Henüz sistemde kurs bulunmamaktadır.")
        return

    enrolled_ids = [e.course_id for e in db.query(Enrollment).filter(Enrollment.student_id == uid).all()]

    for course in courses:
        with st.container():
            st.markdown(f'<div class="custom-card">', unsafe_allow_html=True)
            col1, col2 = st.columns([3, 1])
            with col1:
                teacher = db.query(User).filter(User.id == course.teacher_id).first()
                content_count = db.query(CourseContent).filter(CourseContent.course_id == course.id).count()
                quiz_count = db.query(Quiz).filter(Quiz.course_id == course.id).count()
                student_count = db.query(Enrollment).filter(Enrollment.course_id == course.id).count()

                st.markdown(f"### 📘 {course.title}")
                st.write(course.description)
                st.caption(f"👨‍🏫 {teacher.username if teacher else 'Bilinmiyor'} · 📄 {content_count} içerik · 🧠 {quiz_count} quiz · 👥 {student_count} öğrenci")
            with col2:
                if course.id in enrolled_ids:
                    st.success("✅ Kayıtlısınız")
                    st.button("Kayıt Sil", key=f"unenroll_{course.id}", on_click=handle_unenroll, args=(uid, course.id))
                else:
                    st.button("📝 Kayıt Ol", key=f"enroll_{course.id}", on_click=handle_enroll, args=(uid, course.id, course.title))
            st.markdown('</div>', unsafe_allow_html=True)


def student_my_courses():
    st.markdown('<div class="gradient-header">📚 Kurslarım</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    # Alt-sayfa: Kurs detayı
    if st.session_state.viewing_course_id:
        course = db.query(Course).filter(Course.id == st.session_state.viewing_course_id).first()
        if not course:
            st.error("Kurs bulunamadı.")
            st.session_state.viewing_course_id = None
            return

        if st.button("⬅️ Geri Dön"):
            st.session_state.viewing_course_id = None
            st.rerun()

        st.subheader(f"📘 {course.title}")
        st.write(course.description)
        progress = get_course_progress(uid, course.id)
        st.progress(progress / 100, text=f"İlerleme: %{progress}")
        st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

        contents = db.query(CourseContent).filter(CourseContent.course_id == course.id).all()
        if contents:
            for content in contents:
                completed = db.query(Progress).filter(
                    Progress.student_id == uid,
                    Progress.content_id == content.id
                ).first()
                icon = "✅" if completed else "📖"
                with st.expander(f"{icon} {content.title}"):
                    st.write(content.body)
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if not completed:
                            if st.button("✅ Okudum, Tamamla", key=f"complete_{content.id}"):
                                prog = Progress(student_id=uid, content_id=content.id)
                                db.add(prog)
                                db.commit()
                                st.rerun()
                        else:
                            st.caption("✅ Bu içerik tamamlandı.")
                    with col_b:
                        ai_model = st.selectbox("AI Modeli", ["Gemini", "Groq"], key=f"model_s_{content.id}")
                        if st.button("🤖 AI ile Özetle", key=f"sum_{content.id}"):
                            with st.spinner("Özetleniyor..."):
                                try:
                                    req = SummarizeRequest(text=content.body, model=ai_model.lower())
                                    resp = summarize_text(req)
                                    st.info("**📋 Özet:**")
                                    st.write(resp.result)
                                except Exception as e:
                                    st.error(f"Bir hata oluştu: {e}")
        else:
            st.info("Bu kursa henüz içerik eklenmemiş.")
        return

    # Ana sayfa: Kayıtlı kurslar listesi
    enrollments = db.query(Enrollment).filter(Enrollment.student_id == uid).all()
    if not enrollments:
        st.info("Henüz bir kursa kayıt olmadınız. 🔍 Kurs Keşfet sayfasından kurslara göz atın!")
        return

    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        if not course:
            continue
        progress = get_course_progress(uid, course.id)
        completed = is_course_completed(uid, course.id)
        status_icon = "🏆" if completed else "📘"

        with st.container():
            st.markdown(f'<div class="custom-card">', unsafe_allow_html=True)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"### {status_icon} {course.title}")
                st.progress(progress / 100, text=f"İlerleme: %{progress}")
            with col2:
                if st.button("📂 Detay Gör", key=f"detail_{course.id}"):
                    st.session_state.viewing_course_id = course.id
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)


def student_quizzes():
    st.markdown('<div class="gradient-header">🧠 Quizler</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    # Quiz çözme alt sayfası
    if st.session_state.taking_quiz_id:
        quiz = db.query(Quiz).filter(Quiz.id == st.session_state.taking_quiz_id).first()
        if not quiz:
            st.error("Quiz bulunamadı.")
            st.session_state.taking_quiz_id = None
            return

        if st.button("⬅️ Geri Dön"):
            st.session_state.taking_quiz_id = None
            st.session_state.quiz_submitted = False
            st.rerun()

        course = db.query(Course).filter(Course.id == quiz.course_id).first()
        st.subheader(f"📝 {quiz.title}")
        st.caption(f"Kurs: {course.title if course else 'Bilinmiyor'}")
        st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

        questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).all()
        if not questions:
            st.warning("Bu quizde henüz soru yok.")
            return

        with st.form("quiz_form"):
            answers = {}
            for i, q in enumerate(questions):
                st.markdown(f"**Soru {i+1}:** {q.question_text}")
                options = {
                    f"A) {q.option_a}": "A",
                    f"B) {q.option_b}": "B",
                    f"C) {q.option_c}": "C",
                    f"D) {q.option_d}": "D",
                }
                choice = st.radio("Cevabınız:", list(options.keys()), key=f"q_{quiz.id}_{q.id}", index=None)
                if choice:
                    answers[q.id] = options[choice]
                st.markdown("---")

            submitted = st.form_submit_button("📤 Sınavı Gönder")
            if submitted:
                if len(answers) < len(questions):
                    st.warning("Lütfen tüm soruları cevaplayın!")
                else:
                    score = 0
                    for q in questions:
                        if answers.get(q.id) == q.correct_option:
                            score += 1

                    attempt = QuizAttempt(
                        quiz_id=quiz.id,
                        student_id=uid,
                        score=score,
                        total_questions=len(questions)
                    )
                    db.add(attempt)
                    db.commit()

                    pct = (score / len(questions)) * 100
                    if pct >= 60:
                        st.balloons()
                        st.success(f"🎉 Tebrikler! {score}/{len(questions)} doğru — %{pct:.0f}")
                        send_notification(uid, f"'{quiz.title}' quizini %{pct:.0f} başarıyla tamamladınız!", "success")
                    else:
                        st.error(f"😔 {score}/{len(questions)} doğru — %{pct:.0f}. Tekrar deneyin!")

                    # Doğru cevapları göster
                    st.markdown("### 📊 Cevap Anahtarı")
                    for i, q in enumerate(questions):
                        user_ans = answers.get(q.id, "—")
                        correct = q.correct_option
                        icon = "✅" if user_ans == correct else "❌"
                        st.markdown(f"{icon} **Soru {i+1}:** Sizin cevabınız: **{user_ans}** | Doğru: **{correct}**")
        return

    # Ana sayfa: Mevcut quizler
    enrolled_ids = [e.course_id for e in db.query(Enrollment).filter(Enrollment.student_id == uid).all()]
    if not enrolled_ids:
        st.info("Önce bir kursa kayıt olmalısınız.")
        return

    quizzes = db.query(Quiz).filter(Quiz.course_id.in_(enrolled_ids)).all()
    if not quizzes:
        st.info("Kayıtlı olduğunuz kurslarda henüz quiz bulunmuyor.")
        return

    for quiz in quizzes:
        course = db.query(Course).filter(Course.id == quiz.course_id).first()
        q_count = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).count()
        best = db.query(QuizAttempt).filter(
            QuizAttempt.quiz_id == quiz.id,
            QuizAttempt.student_id == uid
        ).order_by(QuizAttempt.score.desc()).first()

        with st.container():
            st.markdown(f'<div class="custom-card">', unsafe_allow_html=True)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"### 🧠 {quiz.title}")
                st.caption(f"📘 {course.title if course else '—'} · 📝 {q_count} soru")
                if best:
                    pct = (best.score / best.total_questions * 100) if best.total_questions > 0 else 0
                    st.caption(f"🏆 En iyi skor: {best.score}/{best.total_questions} (%{pct:.0f})")
            with col2:
                label = "🔄 Tekrar Çöz" if best else "▶️ Quiz Çöz"
                if st.button(label, key=f"take_quiz_{quiz.id}"):
                    st.session_state.taking_quiz_id = quiz.id
                    st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)


def student_submissions():
    st.markdown('<div class="gradient-header">✍️ Ödev Teslimi</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    enrolled_ids = [e.course_id for e in db.query(Enrollment).filter(Enrollment.student_id == uid).all()]
    if not enrolled_ids:
        st.info("Önce bir kursa kayıt olmalısınız.")
        return

    courses = db.query(Course).filter(Course.id.in_(enrolled_ids)).all()
    course_map = {c.title: c for c in courses}

    st.subheader("📤 Yeni Metin Gönder")
    with st.form("submission_form"):
        sel_course_title = st.selectbox("Kurs Seçin:", list(course_map.keys()))
        submission_text = st.text_area("Analiz edilmesini istediğiniz metni buraya yazın:", height=200)
        ai_model = st.selectbox("AI Modeli:", ["Gemini", "Groq"])
        submitted = st.form_submit_button("🚀 Gönder ve Analiz Et")

        if submitted:
            if not submission_text.strip():
                st.warning("Lütfen metin girin.")
            else:
                sel_course = course_map[sel_course_title]
                with st.spinner("AI analiz ediyor..."):
                    try:
                        req = TextAnalysisRequest(text=submission_text, model=ai_model.lower())
                        resp = analyze_text(req)
                        feedback = resp.result
                        new_sub = Submission(
                            student_id=uid,
                            course_id=sel_course.id,
                            text_content=submission_text,
                            ai_feedback=feedback
                        )
                        db.add(new_sub)
                        db.commit()
                        st.success("✅ Geri Bildirim:")
                        st.write(feedback)

                        # Öğretmene bildirim gönder
                        send_notification(sel_course.teacher_id,
                            f"'{st.session_state.username}' öğrencisi '{sel_course.title}' kursuna yeni bir metin teslim etti.", "info")
                    except Exception as e:
                        st.error(f"Bir hata oluştu: {e}")

    st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

    # Geçmiş teslimler
    st.subheader("📋 Geçmiş Teslimlerim")
    subs = db.query(Submission).filter(Submission.student_id == uid).order_by(Submission.submitted_at.desc()).all()
    if subs:
        for sub in subs:
            course = db.query(Course).filter(Course.id == sub.course_id).first()
            grade_text = f" | 📊 Not: {sub.grade}/100" if sub.grade is not None else ""
            with st.expander(f"📄 {course.title if course else '—'} — {sub.submitted_at.strftime('%d.%m.%Y %H:%M')}{grade_text}"):
                st.markdown("**Gönderilen Metin:**")
                st.write(sub.text_content[:500] + ("..." if len(sub.text_content) > 500 else ""))
                if sub.ai_feedback:
                    st.markdown("**🤖 AI Geri Bildirimi:**")
                    st.write(sub.ai_feedback)
                if sub.grade is not None:
                    st.markdown(f"**📊 Öğretmen Notu:** {sub.grade}/100")
                if sub.teacher_comment:
                    st.markdown(f"**💬 Öğretmen Yorumu:** {sub.teacher_comment}")
    else:
        st.info("Henüz bir teslim yapmadınız.")


def student_certificates():
    st.markdown('<div class="gradient-header">🏆 Sertifikalarım</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    enrollments = db.query(Enrollment).filter(Enrollment.student_id == uid).all()
    if not enrollments:
        st.info("Henüz bir kursa kayıt olmadınız.")
        return

    has_certificate = False
    for enrollment in enrollments:
        course = db.query(Course).filter(Course.id == enrollment.course_id).first()
        if not course:
            continue
        if is_course_completed(uid, course.id):
            has_certificate = True
            st.markdown(f'<div class="custom-card">', unsafe_allow_html=True)
            col1, col2 = st.columns([3, 1])
            with col1:
                st.markdown(f"### 🏅 {course.title}")
                st.caption("✅ Kurs başarıyla tamamlandı!")
            with col2:
                try:
                    pdf_bytes = generate_certificate_pdf(
                        st.session_state.username,
                        course.title,
                        datetime.datetime.now().strftime("%d.%m.%Y")
                    )
                    st.download_button(
                        "📥 Sertifika İndir",
                        data=pdf_bytes,
                        file_name=f"sertifika_{course.title.replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        key=f"cert_{course.id}"
                    )
                except Exception as e:
                    st.error(f"Sertifika oluşturulurken hata: {e}")
            st.markdown('</div>', unsafe_allow_html=True)

    if not has_certificate:
        st.info("Henüz tamamladığınız bir kurs bulunmuyor. Tüm içerikleri okuyup quiz'leri geçerek sertifika alabilirsiniz!")
        st.markdown("**Sertifika almak için:**")
        st.markdown("1. Kursun tüm içeriklerini okuyup 'Okudum, Tamamla' butonuna basın")
        st.markdown("2. Kurs quiz'lerini en az %60 başarıyla geçin")


def student_notifications():
    st.markdown('<div class="gradient-header">🔔 Bildirimler</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    notifs = db.query(Notification).filter(Notification.user_id == uid).order_by(Notification.created_at.desc()).all()

    if not notifs:
        st.info("Henüz bildiriminiz yok.")
        return

    # Tümünü okundu yap butonu
    unread = [n for n in notifs if n.is_read == 0]
    if unread:
        if st.button("✅ Tümünü Okundu İşaretle"):
            for n in unread:
                n.is_read = 1
            db.commit()
            st.rerun()

    for n in notifs:
        css_class = "notif-unread" if n.is_read == 0 else "notif-read"
        icon = "🔴" if n.is_read == 0 else "⚪"
        st.markdown(f'<div class="{css_class}">{icon} {n.message}<br><small style="color:#888">{n.created_at.strftime("%d.%m.%Y %H:%M")}</small></div>', unsafe_allow_html=True)


# ============================================================
# ÖĞRETMEN SAYFALARI
# ============================================================

def teacher_main():
    st.sidebar.markdown("### 👨‍🏫 Öğretmen Paneli")
    st.sidebar.markdown(f"Merhaba, **{st.session_state.username}** 👋")
    st.sidebar.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

    unread = get_unread_count()
    notif_label = f"🔔 Bildirimler ({unread})" if unread > 0 else "🔔 Bildirimler"

    page = st.sidebar.radio("Menü", [
        "📊 Dashboard",
        "📚 Kurs Yönetimi",
        "🧠 Quiz Yönetimi",
        "📋 Öğrenci Teslimleri",
        "👥 Öğrenci İlerlemesi",
        notif_label,
    ], label_visibility="collapsed")

    st.sidebar.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)
    if st.sidebar.button("🚪 Çıkış Yap", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

    if page == "📊 Dashboard":
        teacher_home()
    elif page == "📚 Kurs Yönetimi":
        teacher_courses()
    elif page == "🧠 Quiz Yönetimi":
        teacher_quizzes()
    elif page == "📋 Öğrenci Teslimleri":
        teacher_submissions_view()
    elif page == "👥 Öğrenci İlerlemesi":
        teacher_progress_view()
    else:
        teacher_notifications()


def teacher_home():
    st.markdown('<div class="gradient-header">📊 Dashboard</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
    my_course_ids = [c.id for c in my_courses]

    course_count = len(my_courses)
    student_count = db.query(Enrollment).filter(Enrollment.course_id.in_(my_course_ids)).count() if my_course_ids else 0
    sub_count = db.query(Submission).filter(Submission.course_id.in_(my_course_ids)).count() if my_course_ids else 0
    quiz_count = db.query(Quiz).filter(Quiz.course_id.in_(my_course_ids)).count() if my_course_ids else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(render_stat_card("📚", course_count, "Toplam Kurs"), unsafe_allow_html=True)
    with c2:
        st.markdown(render_stat_card("👥", student_count, "Toplam Öğrenci"), unsafe_allow_html=True)
    with c3:
        st.markdown(render_stat_card("✍️", sub_count, "Teslim Edilen"), unsafe_allow_html=True)
    with c4:
        st.markdown(render_stat_card("🧠", quiz_count, "Toplam Quiz"), unsafe_allow_html=True)

    st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)

    if my_course_ids:
        import plotly.express as px
        import plotly.graph_objects as go

        # Kurs başına öğrenci sayısı grafiği
        st.subheader("📈 Kurs Başına Öğrenci Sayısı")
        chart_data = []
        for course in my_courses:
            count = db.query(Enrollment).filter(Enrollment.course_id == course.id).count()
            chart_data.append({"Kurs": course.title, "Öğrenci Sayısı": count})

        if chart_data:
            fig = px.bar(chart_data, x="Kurs", y="Öğrenci Sayısı",
                        color="Öğrenci Sayısı",
                        color_continuous_scale=["#667eea", "#764ba2"],
                        template="plotly_dark")
            fig.update_layout(
                plot_bgcolor='rgba(0,0,0,0)',
                paper_bgcolor='rgba(0,0,0,0)',
                font_color='#fafafa',
                showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True)

        # Quiz skor dağılımı
        attempts = db.query(QuizAttempt).join(Quiz).filter(Quiz.course_id.in_(my_course_ids)).all()
        if attempts:
            st.subheader("📊 Quiz Skor Dağılımı")
            scores = [(a.score / a.total_questions * 100) for a in attempts if a.total_questions > 0]
            if scores:
                fig2 = px.histogram(x=scores, nbins=10, labels={"x": "Puan (%)", "y": "Öğrenci Sayısı"},
                                   color_discrete_sequence=["#667eea"], template="plotly_dark")
                fig2.update_layout(
                    plot_bgcolor='rgba(0,0,0,0)',
                    paper_bgcolor='rgba(0,0,0,0)',
                    font_color='#fafafa',
                    showlegend=False
                )
                st.plotly_chart(fig2, use_container_width=True)


def teacher_courses():
    st.markdown('<div class="gradient-header">📚 Kurs Yönetimi</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    tab1, tab2, tab3 = st.tabs(["➕ Yeni Kurs", "📄 İçerik Ekle", "📋 Kurslarım"])

    with tab1:
        st.subheader("Yeni Kurs Oluştur")
        with st.form("new_course_form"):
            title = st.text_input("Kurs Başlığı")
            desc = st.text_area("Kurs Açıklaması")
            submitted = st.form_submit_button("✅ Kursu Oluştur")
            if submitted:
                if title.strip() and desc.strip():
                    course = Course(title=title, description=desc, teacher_id=uid)
                    db.add(course)
                    db.commit()
                    # Tüm öğrencilere bildirim
                    students = db.query(User).filter(User.role == "student").all()
                    for s in students:
                        send_notification(s.id, f"Yeni kurs eklendi: '{title}' 🆕", "info")
                    st.success("Kurs başarıyla oluşturuldu! 🎉")
                    st.rerun()
                else:
                    st.warning("Lütfen tüm alanları doldurun.")

    with tab2:
        st.subheader("Mevcut Kursa İçerik Ekle")
        my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
        if my_courses:
            course_map = {c.title: c for c in my_courses}
            with st.form("add_content_form"):
                sel_title = st.selectbox("Kurs:", list(course_map.keys()))
                content_title = st.text_input("İçerik Başlığı")
                content_body = st.text_area("İçerik Metni", height=300)
                submitted = st.form_submit_button("📤 İçerik Ekle")
                if submitted:
                    if content_title.strip() and content_body.strip():
                        sel_course = course_map[sel_title]
                        new_content = CourseContent(course_id=sel_course.id, title=content_title, body=content_body)
                        db.add(new_content)
                        db.commit()
                        # Kayıtlı öğrencilere bildirim
                        enrollments = db.query(Enrollment).filter(Enrollment.course_id == sel_course.id).all()
                        for e in enrollments:
                            send_notification(e.student_id, f"'{sel_course.title}' kursuna yeni içerik eklendi: '{content_title}' 📄", "info")
                        st.success("İçerik başarıyla eklendi! 📄")
                    else:
                        st.warning("Lütfen tüm alanları doldurun.")
        else:
            st.info("Önce bir kurs oluşturun.")

    with tab3:
        st.subheader("Mevcut Kurslarım")
        my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
        if my_courses:
            for course in my_courses:
                content_count = db.query(CourseContent).filter(CourseContent.course_id == course.id).count()
                student_count = db.query(Enrollment).filter(Enrollment.course_id == course.id).count()
                with st.expander(f"📘 {course.title} — 📄 {content_count} içerik · 👥 {student_count} öğrenci"):
                    st.write(course.description)
                    contents = db.query(CourseContent).filter(CourseContent.course_id == course.id).all()
                    for c in contents:
                        st.markdown(f"- **{c.title}**: {c.body[:100]}...")
        else:
            st.info("Henüz kurs oluşturmadınız.")


def teacher_quizzes():
    st.markdown('<div class="gradient-header">🧠 Quiz Yönetimi</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
    if not my_courses:
        st.info("Önce bir kurs oluşturun.")
        return

    tab1, tab2, tab3 = st.tabs(["➕ Manuel Quiz", "🤖 AI ile Quiz", "📋 Mevcut Quizler"])

    with tab1:
        st.subheader("Manuel Quiz Oluştur")
        course_map = {c.title: c for c in my_courses}

        with st.form("manual_quiz_form"):
            sel_course_title = st.selectbox("Kurs:", list(course_map.keys()), key="manual_quiz_course")
            quiz_title = st.text_input("Quiz Başlığı")
            st.markdown("---")
            st.markdown("**Soru Ekle (en az 1 soru):**")

            questions_data = []
            for i in range(5):
                with st.expander(f"Soru {i+1}", expanded=(i == 0)):
                    q_text = st.text_input(f"Soru metni", key=f"mq_text_{i}")
                    c1, c2 = st.columns(2)
                    with c1:
                        opt_a = st.text_input("A şıkkı", key=f"mq_a_{i}")
                        opt_b = st.text_input("B şıkkı", key=f"mq_b_{i}")
                    with c2:
                        opt_c = st.text_input("C şıkkı", key=f"mq_c_{i}")
                        opt_d = st.text_input("D şıkkı", key=f"mq_d_{i}")
                    correct = st.selectbox("Doğru Cevap", ["A", "B", "C", "D"], key=f"mq_correct_{i}")
                    if q_text and opt_a and opt_b and opt_c and opt_d:
                        questions_data.append({
                            "question": q_text, "option_a": opt_a, "option_b": opt_b,
                            "option_c": opt_c, "option_d": opt_d, "correct": correct
                        })

            submitted = st.form_submit_button("✅ Quiz Oluştur")
            if submitted:
                if not quiz_title.strip():
                    st.warning("Quiz başlığı girin.")
                elif not questions_data:
                    st.warning("En az 1 soru ekleyin (tüm alanları doldurun).")
                else:
                    sel_course = course_map[sel_course_title]
                    new_quiz = Quiz(course_id=sel_course.id, title=quiz_title, created_by=uid)
                    db.add(new_quiz)
                    db.flush()
                    for qd in questions_data:
                        qq = QuizQuestion(
                            quiz_id=new_quiz.id,
                            question_text=qd["question"],
                            option_a=qd["option_a"], option_b=qd["option_b"],
                            option_c=qd["option_c"], option_d=qd["option_d"],
                            correct_option=qd["correct"]
                        )
                        db.add(qq)
                    db.commit()
                    # Kayıtlı öğrencilere bildirim
                    enrollments = db.query(Enrollment).filter(Enrollment.course_id == sel_course.id).all()
                    for e in enrollments:
                        send_notification(e.student_id, f"'{sel_course.title}' kursuna yeni quiz eklendi: '{quiz_title}' 🧠", "info")
                    st.success(f"Quiz oluşturuldu! ({len(questions_data)} soru) 🎉")
                    st.rerun()

    with tab2:
        st.subheader("🤖 AI ile Otomatik Quiz Oluştur")
        course_map2 = {c.title: c for c in my_courses}
        sel_course_title2 = st.selectbox("Kurs:", list(course_map2.keys()), key="ai_quiz_course")
        sel_course2 = course_map2[sel_course_title2]

        contents = db.query(CourseContent).filter(CourseContent.course_id == sel_course2.id).all()
        if not contents:
            st.warning("Bu kursta henüz içerik yok. Önce içerik ekleyin.")
        else:
            content_map = {c.title: c for c in contents}
            sel_content_title = st.selectbox("İçerik:", list(content_map.keys()))
            ai_model = st.selectbox("AI Modeli:", ["Gemini", "Groq"], key="ai_quiz_model")
            num_q = st.slider("Soru Sayısı:", 3, 10, 5)

            if st.button("🚀 Quiz Üret"):
                sel_content = content_map[sel_content_title]
                with st.spinner("AI soruları oluşturuyor..."):
                    try:
                        req = QuizGenerateRequest(
                            text=sel_content.body,
                            model=ai_model.lower(),
                            num_questions=num_q
                        )
                        resp = generate_quiz(req)
                        result_text = resp["result"]
                        # JSON parse — Markdown code block varsa temizle
                        clean = result_text.strip()
                        if clean.startswith("```"):
                            clean = clean.split("\n", 1)[1] if "\n" in clean else clean[3:]
                            if clean.endswith("```"):
                                clean = clean[:-3]
                            clean = clean.strip()
                        if clean.startswith("json"):
                            clean = clean[4:].strip()
                        parsed = json.loads(clean)
                        st.session_state.generated_quiz_data = parsed
                        st.success(f"{len(parsed)} soru üretildi! Aşağıda önizleyin ve kaydedin.")
                    except json.JSONDecodeError:
                        st.error("AI yanıtı geçerli JSON formatında değil. Tekrar deneyin.")
                    except Exception as e:
                        st.error(f"Bir hata oluştu: {e}")

            # Üretilen soruları göster
            if st.session_state.generated_quiz_data:
                st.markdown("### 📋 Üretilen Sorular (Önizleme)")
                gen_data = st.session_state.generated_quiz_data
                for i, q in enumerate(gen_data):
                    st.markdown(f"**Soru {i+1}:** {q.get('question', '—')}")
                    st.markdown(f"- A) {q.get('option_a', '—')}")
                    st.markdown(f"- B) {q.get('option_b', '—')}")
                    st.markdown(f"- C) {q.get('option_c', '—')}")
                    st.markdown(f"- D) {q.get('option_d', '—')}")
                    st.markdown(f"- ✅ Doğru: **{q.get('correct', '—')}**")
                    st.markdown("---")

                quiz_title_ai = st.text_input("Quiz Başlığı:", value=f"{sel_content_title} - AI Quiz", key="ai_quiz_title")
                if st.button("💾 Bu Quizi Kaydet"):
                    if quiz_title_ai.strip():
                        new_quiz = Quiz(course_id=sel_course2.id, title=quiz_title_ai, created_by=uid)
                        db.add(new_quiz)
                        db.flush()
                        for qd in gen_data:
                            qq = QuizQuestion(
                                quiz_id=new_quiz.id,
                                question_text=qd.get("question", ""),
                                option_a=qd.get("option_a", ""), option_b=qd.get("option_b", ""),
                                option_c=qd.get("option_c", ""), option_d=qd.get("option_d", ""),
                                correct_option=qd.get("correct", "A")
                            )
                            db.add(qq)
                        db.commit()
                        st.session_state.generated_quiz_data = None
                        enrollments = db.query(Enrollment).filter(Enrollment.course_id == sel_course2.id).all()
                        for e in enrollments:
                            send_notification(e.student_id, f"'{sel_course2.title}' kursuna yeni quiz eklendi: '{quiz_title_ai}' 🧠", "info")
                        st.success("Quiz kaydedildi! 🎉")
                        st.rerun()

    with tab3:
        st.subheader("Mevcut Quizlerim")
        for course in my_courses:
            quizzes = db.query(Quiz).filter(Quiz.course_id == course.id).all()
            if quizzes:
                for quiz in quizzes:
                    q_count = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).count()
                    attempt_count = db.query(QuizAttempt).filter(QuizAttempt.quiz_id == quiz.id).count()
                    with st.expander(f"🧠 {quiz.title} ({course.title}) — {q_count} soru · {attempt_count} deneme"):
                        questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz.id).all()
                        for i, q in enumerate(questions):
                            st.markdown(f"**{i+1}.** {q.question_text}")
                            st.caption(f"A) {q.option_a} | B) {q.option_b} | C) {q.option_c} | D) {q.option_d} | ✅ {q.correct_option}")
                        if st.button(f"🗑️ Quizi Sil", key=f"del_quiz_{quiz.id}"):
                            db.delete(quiz)
                            db.commit()
                            st.rerun()


def teacher_submissions_view():
    st.markdown('<div class="gradient-header">📋 Öğrenci Teslimleri</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    my_course_ids = [c.id for c in db.query(Course).filter(Course.teacher_id == uid).all()]
    if not my_course_ids:
        st.info("Önce bir kurs oluşturun.")
        return

    submissions = db.query(Submission).filter(
        Submission.course_id.in_(my_course_ids)
    ).order_by(Submission.submitted_at.desc()).all()

    if not submissions:
        st.info("Henüz öğrenci teslimi yok.")
        return

    # Filtre
    filter_option = st.selectbox("Filtre:", ["Tümü", "Notlanmamış", "Notlanmış"])

    for sub in submissions:
        if filter_option == "Notlanmamış" and sub.grade is not None:
            continue
        if filter_option == "Notlanmış" and sub.grade is None:
            continue

        student = db.query(User).filter(User.id == sub.student_id).first()
        course = db.query(Course).filter(Course.id == sub.course_id).first()
        grade_badge = f"📊 {sub.grade}/100" if sub.grade is not None else "⏳ Bekleniyor"

        with st.expander(f"👤 {student.username if student else '—'} | 📘 {course.title if course else '—'} | {sub.submitted_at.strftime('%d.%m.%Y %H:%M')} | {grade_badge}"):
            st.markdown("**📝 Gönderilen Metin:**")
            st.write(sub.text_content)

            if sub.ai_feedback:
                st.markdown("**🤖 AI Geri Bildirimi:**")
                st.write(sub.ai_feedback)

            st.markdown('<div class="gradient-divider"></div>', unsafe_allow_html=True)
            st.markdown("**✏️ Not Ver:**")

            with st.form(f"grade_form_{sub.id}"):
                grade = st.slider("Not (0-100):", 0, 100, value=sub.grade if sub.grade is not None else 50, key=f"grade_{sub.id}")
                comment = st.text_area("Yorum:", value=sub.teacher_comment or "", key=f"comment_{sub.id}")
                grade_submitted = st.form_submit_button("💾 Kaydet")
                if grade_submitted:
                    sub.grade = grade
                    sub.teacher_comment = comment
                    db.commit()
                    send_notification(sub.student_id,
                        f"'{course.title}' kursundaki tesliminiz notlandı: {grade}/100 📊", "success")
                    st.success("Not kaydedildi! ✅")
                    st.rerun()


def teacher_progress_view():
    st.markdown('<div class="gradient-header">👥 Öğrenci İlerlemesi</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
    if not my_courses:
        st.info("Önce bir kurs oluşturun.")
        return

    course_map = {c.title: c for c in my_courses}
    sel_title = st.selectbox("Kurs Seçin:", list(course_map.keys()))
    sel_course = course_map[sel_title]

    enrollments = db.query(Enrollment).filter(Enrollment.course_id == sel_course.id).all()
    if not enrollments:
        st.info("Bu kursa kayıtlı öğrenci yok.")
        return

    st.subheader(f"📊 {sel_course.title} — Kayıtlı Öğrenciler")

    for enrollment in enrollments:
        student = db.query(User).filter(User.id == enrollment.student_id).first()
        if not student:
            continue
        progress = get_course_progress(student.id, sel_course.id)
        completed = is_course_completed(student.id, sel_course.id)
        icon = "🏆" if completed else "📖"

        col1, col2 = st.columns([1, 3])
        with col1:
            st.markdown(f"{icon} **{student.username}**")
        with col2:
            st.progress(progress / 100, text=f"%{progress}")

        # Quiz sonuçları
        quizzes = db.query(Quiz).filter(Quiz.course_id == sel_course.id).all()
        if quizzes:
            for quiz in quizzes:
                best = db.query(QuizAttempt).filter(
                    QuizAttempt.quiz_id == quiz.id,
                    QuizAttempt.student_id == student.id
                ).order_by(QuizAttempt.score.desc()).first()
                if best:
                    pct = (best.score / best.total_questions * 100) if best.total_questions > 0 else 0
                    st.caption(f"  🧠 {quiz.title}: {best.score}/{best.total_questions} (%{pct:.0f})")
                else:
                    st.caption(f"  🧠 {quiz.title}: Henüz çözülmedi")
        st.markdown("---")


def teacher_notifications():
    st.markdown('<div class="gradient-header">🔔 Bildirimler</div>', unsafe_allow_html=True)
    uid = st.session_state.user_id

    tab1, tab2 = st.tabs(["📤 Bildirim Gönder", "📥 Bildirimlerim"])

    with tab1:
        st.subheader("Öğrencilere Bildirim Gönder")
        my_courses = db.query(Course).filter(Course.teacher_id == uid).all()
        if not my_courses:
            st.info("Önce bir kurs oluşturun.")
        else:
            with st.form("send_notif_form"):
                course_map = {c.title: c for c in my_courses}
                sel_title = st.selectbox("Kurs:", list(course_map.keys()))
                message = st.text_area("Bildirim Mesajı:")
                submitted = st.form_submit_button("📤 Gönder")
                if submitted:
                    if message.strip():
                        sel_course = course_map[sel_title]
                        enrollments = db.query(Enrollment).filter(Enrollment.course_id == sel_course.id).all()
                        count = 0
                        for e in enrollments:
                            send_notification(e.student_id, f"[{sel_course.title}] {message}", "info")
                            count += 1
                        st.success(f"Bildirim {count} öğrenciye gönderildi! ✅")
                    else:
                        st.warning("Lütfen mesaj girin.")

    with tab2:
        st.subheader("Gelen Bildirimlerim")
        notifs = db.query(Notification).filter(Notification.user_id == uid).order_by(Notification.created_at.desc()).all()
        if notifs:
            unread = [n for n in notifs if n.is_read == 0]
            if unread:
                if st.button("✅ Tümünü Okundu İşaretle", key="teacher_mark_read"):
                    for n in unread:
                        n.is_read = 1
                    db.commit()
                    st.rerun()
            for n in notifs:
                css_class = "notif-unread" if n.is_read == 0 else "notif-read"
                icon = "🔴" if n.is_read == 0 else "⚪"
                st.markdown(f'<div class="{css_class}">{icon} {n.message}<br><small style="color:#888">{n.created_at.strftime("%d.%m.%Y %H:%M")}</small></div>', unsafe_allow_html=True)
        else:
            st.info("Henüz bildiriminiz yok.")


# ============================================================
# ANA FONKSİYON
# ============================================================

def main():
    if st.session_state.user_id is None:
        login_register_page()
    elif st.session_state.role == "student":
        student_main()
    elif st.session_state.role == "teacher":
        teacher_main()

if __name__ == "__main__":
    try:
        main()
    finally:
        db.close()
