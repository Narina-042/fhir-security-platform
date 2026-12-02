import streamlit as st
import pandas as pd
import hashlib
import json
from fhir.resources.patient import Patient
from pydantic import ValidationError

st.set_page_config(page_title="HL7 FHIR 醫療資料去識別化與合規驗證平台", layout="wide")

st.title("🏥 AI 輔助 HL7 FHIR 醫療資料標準格式轉換與合規性驗證系統")
st.markdown("本平台支援將傳統病患 CSV 進行 **SHA-256 隱私去識別化**、轉換為 **HL7 FHIR R4 標準格式**，並執行 **自動化合規驗證**。")

# 側邊欄：提供預設模擬資料或讓使用者自行上傳 CSV
st.sidebar.header("1. 資料來源設定")
uploaded_file = st.sidebar.file_uploader("上傳病患 CSV 檔案（若未上傳將自動載入預設 Synthea 模擬資料）", type=["csv"])

if uploaded_file is not None:
    df = pd.read_csv(uploaded_file)
else:
    df = pd.read_csv("patients.csv")

# 去識別化函式
def hash_pii(value):
    return hashlib.sha256(str(value).encode("utf-8")).hexdigest()[:16]

gender_map = {"M": "male", "F": "female"}

# 畫面分兩欄呈現 Before / After
col1, col2 = st.columns(2)

with col1:
    st.subheader("📄 轉換前：原始 CSV 病患資料 (含明文個資)")
    st.dataframe(df[['Id', 'BIRTHDATE', 'SSN', 'FIRST', 'LAST', 'GENDER']].head(10), use_container_width=True)

# 執行轉換與驗證
fhir_patients = []
valid_count = 0

for _, row in df.head(10).iterrows():
    patient_resource = {
        "resourceType": "Patient",
        "id": str(row["Id"]),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Patient"]},
        "identifier": [{"system": "http://hospital.example.org/hashed-ssn", "value": hash_pii(row["SSN"])}],
        "active": True,
        "name": [{"use": "anonymous", "family": hash_pii(row["LAST"]), "given": [hash_pii(row["FIRST"])]}],
        "gender": gender_map.get(str(row["GENDER"]).upper(), "unknown"),
        "birthDate": str(row["BIRTHDATE"])[:4],
        "address": [{"city": str(row["CITY"]), "state": str(row["STATE"])}]
    }
    try:
        Patient.model_validate(patient_resource)
        valid_count += 1
    except ValidationError:
        pass
    fhir_patients.append(patient_resource)

with col2:
    st.subheader("🔒 轉換後：去識別化 HL7 FHIR R4 JSON")
    st.json(fhir_patients[0])  # 展示第一筆轉換結果
    st.download_button(
        label="⬇️ 下載完整標準 FHIR JSON 檔案",
        data=json.dumps(fhir_patients, indent=2, ensure_ascii=False),
        file_name="fhir_validated_patients.json",
        mime="application/json"
    )

st.divider()

# 下半部：合規性驗證與資安異常攔截測試
st.subheader("🛡️ 自動化合規性驗證與資安防禦測試")
st.success(f"✅ 正常資料驗證通過：共 {valid_count}/{len(fhir_patients)} 筆資料完全符合 HL7 FHIR R4 Schema 規範！")

if st.button("🚨 執行異常資料注入測試（模擬不合規格式攻擊）"):
    bad_patient = fhir_patients[0].copy()
    bad_patient["birthDate"] = "1990/13/45"  # 故意注入違反 ISO-8601 格式的日期
    try:
        Patient.model_validate(bad_patient)
    except ValidationError as e:
        st.error("🛡️ [BLOCKED] 系統成功攔截不合規之醫療資料！違規細節如下：")
        for err in e.errors():
            st.write(f"- **違規欄位**：`{err['loc']}` ｜ **錯誤原因**：{err['msg']}")