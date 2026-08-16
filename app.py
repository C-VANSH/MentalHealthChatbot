import numpy as np
import streamlit as st
import pandas as pd
from openai import OpenAI
import requests
import time
import os

# ==============================
# CONFIG (SECURE)
# ==============================
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    st.error("API key not found. Please set OPENAI_API_KEY.")
    st.stop()

client = OpenAI(api_key=api_key)

SHEET_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vROcfxPEaVC4WUsMnzkFgusLRlfktuTrTZ8bW2UUc-SQ48lU6m0hZ7uAQJn1cpsC1yX9v0AwNWuMSnw/pub?output=csv"
POST_FORM_LINK = "https://docs.google.com/forms/d/e/1FAIpQLSdIJ_EjqgOotyDlonq_6GMvYXPcJkDlStny6Nht6OdMXjns-Q/viewform"

LOG_FORM_URL = "https://docs.google.com/forms/d/e/1FAIpQLSchdqxQBcCfc61VspU9paX7Df9U-LiZo7-rY5b-SiLHBLxK8g/formResponse"
EMAIL_ENTRY = "entry.1358962063"
COUNT_ENTRY = "entry.1293884832"

st.set_page_config(page_title="Counseling Chatbot", layout="centered")

st.title("💬 AI Counseling Chatbot")
st.caption("Personalized counseling based on your responses")

# ==============================
# SESSION STATE
# ==============================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "email_verified" not in st.session_state:
    st.session_state.email_verified = False

if "question_count" not in st.session_state:
    st.session_state.question_count = 0

if "email" not in st.session_state:
    st.session_state.email = ""

# ==============================
# SEVERITY FUNCTIONS
# ==============================
def get_depression_level(score):
    if score <= 9: return "Normal"
    elif score <= 13: return "Mild"
    elif score <= 20: return "Moderate"
    elif score <= 27: return "Severe"
    else: return "Extremely Severe"

def get_anxiety_level(score):
    if score <= 7: return "Normal"
    elif score <= 9: return "Mild"
    elif score <= 14: return "Moderate"
    elif score <= 19: return "Severe"
    else: return "Extremely Severe"

def get_stress_level(score):
    if score <= 14: return "Normal"
    elif score <= 18: return "Mild"
    elif score <= 25: return "Moderate"
    elif score <= 33: return "Severe"
    else: return "Extremely Severe"

# ==============================
# LOGGING FUNCTION
# ==============================
def log_user_data(email, count):
    try:
        requests.post(LOG_FORM_URL, data={
            EMAIL_ENTRY: email,
            COUNT_ENTRY: count
        })
    except:
        pass

# ==============================
# FETCH DATA
# ==============================
def fetch_user_scores(email):
    try:
        df = pd.read_csv(SHEET_URL, engine="python", on_bad_lines="skip")

        email_col = next((col for col in df.columns if "email" in col.lower()), None)

        if not email_col:
            return None, "Email column not found"

        df[email_col] = df[email_col].astype(str).str.strip().str.lower()
        email = email.strip().lower()

        user_data = df[df[email_col] == email]

        if user_data.empty:
            return None, "Email not found"

        user_data = user_data.iloc[-1:]
        numeric_data = user_data.select_dtypes(include=['number'])

        if numeric_data.shape[1] < 21:
            return None, "Not enough numeric responses"

        responses = np.array(numeric_data.iloc[0].values[-21:], dtype=float)

        if np.isnan(responses).any():
            return None, "Invalid numeric values"

        dep = int(np.sum(responses[0:7]) * 2)
        anx = int(np.sum(responses[7:14]) * 2)
        stress = int(np.sum(responses[14:21]) * 2)

        return (dep, anx, stress), None

    except Exception as e:
        return None, str(e)

# ==============================
# EMAIL INPUT
# ==============================
if not st.session_state.email_verified:

    st.subheader("Enter Your Email")
    email = st.text_input("Email ID")

    if st.button("Fetch My Data"):

        scores, error = fetch_user_scores(email)

        if error:
            st.error(error)
        else:
            dep, anx, stress = scores

            dep_level = get_depression_level(dep)
            anx_level = get_anxiety_level(anx)
            stress_level = get_stress_level(stress)

            st.session_state.email = email

            st.session_state.messages.append({
                "role": "system",
                "content": f"""
User condition:
Depression: {dep_level}
Anxiety: {anx_level}
Stress: {stress_level}
Keep responses short and supportive.
"""
            })

            st.session_state.messages.append({
                "role": "assistant",
                "content": f"""
**Your Results:**
- Depression: {dep} ({dep_level})  
- Anxiety: {anx} ({anx_level})  
- Stress: {stress} ({stress_level})  
"""
            })

            st.session_state.email_verified = True
            st.rerun()

# ==============================
# CHAT
# ==============================
if st.session_state.email_verified:

    for msg in st.session_state.messages[1:]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Type your message...")

    if user_input:
        st.session_state.question_count += 1
        st.session_state.messages.append({"role": "user", "content": user_input})

        with st.chat_message("user"):
            st.write(user_input)

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=st.session_state.messages,
            max_tokens=120
        )

        bot_reply = response.choices[0].message.content

        st.session_state.messages.append({"role": "assistant", "content": bot_reply})

        with st.chat_message("assistant"):
            st.markdown(bot_reply)

# ==============================
# FINISH + REDIRECT
# ==============================
if st.session_state.email_verified:

    st.markdown("---")
    st.write(f"💡 Questions asked: {st.session_state.question_count}")

    if st.session_state.question_count >= 2:

        if st.button("Finish & Proceed"):

            log_user_data(st.session_state.email, st.session_state.question_count)

            st.success("Redirecting...")
            time.sleep(2)

            st.markdown(
                f'<meta http-equiv="refresh" content="0; url={POST_FORM_LINK}">',
                unsafe_allow_html=True
            )

# ==============================
# FOOTER
# ==============================
st.markdown("---")
st.caption("⚠️ Not a substitute for professional care.")