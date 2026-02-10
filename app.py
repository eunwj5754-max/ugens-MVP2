import streamlit as st
import google.generativeai as genai
import tempfile
import time
import os

# --- 1. 페이지 설정 ---
st.set_page_config(
    page_title="유젠스(Eugenes) AI 유전자 상담",
    page_icon="🧬",
    layout="wide"
)

# 로고와 타이틀
col1, col2 = st.columns([1, 5])
with col1:
    try:
        st.image("logo.png", width=150)
    except:
        st.write("🧬")
with col2:
    st.title("AI 맞춤형 유전체 상담")

st.markdown("---")

# --- 2. 사이드바 설정 ---
with st.sidebar:
    st.header("1. 필수 설정")
    
    # API 키 입력
    api_key = st.text_input("Google API Key 입력", type="password")
    
    st.divider()
    
    st.header("2. 모델 선택 (중요)")
    # [핵심 해결책] 사용자가 직접 모델을 고르게 함
    # 404 에러가 나면 다른 모델을 선택하면 바로 해결됨
    selected_model = st.selectbox(
        "사용할 AI 모델을 선택하세요:",
        [
            "gemini-1.5-flash",       # 1순위: 빠르고 최신 (추천)
            "gemini-1.5-pro",         # 2순위: 성능 좋음
            "gemini-pro",             # 3순위: 구버전 (가장 안정적)
            "gemini-1.5-flash-latest",
            "gemini-1.5-pro-latest"
        ]
    )
    
    st.info(f"현재 선택된 모델: {selected_model}")

    st.divider()
    st.header("3. 데이터 업로드")
    uploaded_file = st.file_uploader("마크로젠 결과지(PDF)", type=["pdf"])
    health_check_text = st.text_area("건강검진 결과 요약", height=100)
    
    if st.button("🔄 대화 초기화"):
        st.session_state.messages = []
        st.session_state.gemini_file = None
        st.rerun()

# --- 3. Gemini 함수 ---
def upload_to_gemini(file_obj, key):
    try:
        genai.configure(api_key=key)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(file_obj.getvalue())
            tmp_path = tmp.name
        
        f = genai.upload_file(tmp_path, mime_type="application/pdf")
        
        with st.spinner("📄 PDF 문서를 분석 중입니다..."):
            while f.state.name == "PROCESSING":
                time.sleep(2)
                f = genai.get_file(f.name)
        return f
    except Exception as e:
        st.error(f"파일 업로드 중 오류: {e}")
        return None

# --- 4. 메인 채팅 로직 ---
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("질문을 입력하세요"):
    
    if not api_key:
        st.warning("⚠️ 사이드바에 API Key를 먼저 입력해주세요.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        
        try:
            # 설정
            genai.configure(api_key=api_key)
            
            # 파일 처리
            current_file = None
            if uploaded_file:
                if "gemini_file" not in st.session_state or st.session_state.gemini_file is None:
                    st.session_state.gemini_file = upload_to_gemini(uploaded_file, api_key)
                current_file = st.session_state.gemini_file
                
                # 파일 업로드 실패 시 중단
                if not current_file:
                    st.stop()

            # 선택한 모델로 설정
            model = genai.GenerativeModel(
                model_name=selected_model, # 사용자가 선택한 모델 사용
                system_instruction="당신은 유젠스의 AI 상담사입니다. 유전자 결과와 건강검진을 분석하여 조언하세요."
            )
            
            inputs = [prompt]
            if current_file: inputs.insert(0, current_file)
            if health_check_text: inputs.insert(0, f"건강검진: {health_check_text}")

            response = model.generate_content(inputs, stream=True)
            
            full_res = ""
            for chunk in response:
                if chunk.text:
                    full_res += chunk.text
                    message_placeholder.markdown(full_res + "▌")
            
            message_placeholder.markdown(full_res)
            st.session_state.messages.append({"role": "assistant", "content": full_res})

        except Exception as e:
            err_msg = str(e)
            if "404" in err_msg:
                st.error(f"🚨 '{selected_model}' 모델을 찾을 수 없습니다. 사이드바에서 'gemini-pro'를 선택해서 다시 시도해보세요!")
            else:
                st.error(f"오류가 발생했습니다: {err_msg}")