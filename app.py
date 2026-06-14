import streamlit as st
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
import plotly.express as px
from datetime import datetime
import os
import json

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Gym Tracker Pro", page_icon="💪", layout="wide")

# --- CONSTANTES ---
CREDENTIALS_FILE = "credentials.json"
SHEET_NAME = "MiGymTrackerApp" # El nombre exacto de tu Google Sheet
COLUMNAS = ['Fecha', 'Usuario', 'Grupo Muscular', 'Ejercicio', 'Series', 'Repeticiones', 'Peso (kg)', 'Notas']

# --- CONEXIÓN A GOOGLE SHEETS ---
@st.cache_resource
def conectar_sheets():
    """Conecta a Google Sheets usando st.secrets (Nube) o credentials.json (Local)."""
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    
    credentials = None
    
    # 1. Intentamos leer desde los Secretos de Streamlit (Entorno Nube)
    if "gcp_credentials" in st.secrets:
        try:
            cred_dict = json.loads(st.secrets["gcp_credentials"])
            credentials = Credentials.from_service_account_info(cred_dict, scopes=scopes)
        except Exception as e:
            st.error(f"Error leyendo secretos de la nube: {e}")
            return None
            
    # 2. Si no hay secretos, intentamos leer el archivo local (Entorno PC)
    elif os.path.exists(CREDENTIALS_FILE):
        credentials = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=scopes)
        
    else:
        st.error("❌ No se encontraron credenciales. Verifica la configuración.")
        return None

    try:
        cliente = gspread.authorize(credentials)
        sheet = cliente.open(SHEET_NAME).sheet1
        
        # Si la primera fila está vacía, creamos las cabeceras
        if not sheet.row_values(1):
            sheet.append_row(COLUMNAS)
            
        return sheet
    except gspread.exceptions.SpreadsheetNotFound:
        st.error(f"❌ No se encontró el Google Sheet llamado '{SHEET_NAME}'.")
        st.stop()
    except Exception as e:
        st.error(f"❌ Error al conectar: {e}")
        st.stop()

# --- FUNCIONES DE DATOS ---
def obtener_datos(sheet):
    """Obtiene todos los datos de la hoja y los convierte en un DataFrame de Pandas."""
    registros = sheet.get_all_records()
    if registros:
        df = pd.DataFrame(registros)
        df['Series'] = pd.to_numeric(df['Series'], errors='coerce')
        df['Repeticiones'] = pd.to_numeric(df['Repeticiones'], errors='coerce')
        df['Peso (kg)'] = pd.to_numeric(df['Peso (kg)'], errors='coerce')
        df['Fecha'] = pd.to_datetime(df['Fecha'], format='%Y-%m-%d', errors='coerce')
        return df
    else:
        return pd.DataFrame(columns=COLUMNAS)

# --- AUTENTICACIÓN SIMPLE ---
def login():
    st.title("💪 Gym Tracker Pro")
    st.markdown("Bienvenido. Por favor, identifícate para ver tus rutinas.")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.form("login_form"):
            usuario = st.text_input("Nombre de Usuario (ej. Carlos, Maria)")
            submit = st.form_submit_button("Entrar")
            
            if submit:
                if usuario.strip():
                    st.session_state['usuario'] = usuario.strip().capitalize()
                    st.rerun()
                else:
                    st.error("Por favor, introduce un nombre válido.")

# --- APP PRINCIPAL ---
def main():
    sheet = conectar_sheets()
    if sheet is None:
        st.stop()

    st.sidebar.title(f"Hola, {st.session_state['usuario']} 🏋️‍♂️")
    if st.sidebar.button("Cerrar Sesión"):
        st.session_state.pop('usuario')
        st.rerun()
        
    st.sidebar.markdown("---")
    
    tab1, tab2, tab3 = st.tabs(["📝 Registrar", "📅 Historial", "📈 Dashboard"])
    
    df_global = obtener_datos(sheet)
    df_user = df_global[df_global['Usuario'] == st.session_state['usuario']].copy()
    
    # --- PESTAÑA 1: REGISTRO ---
    with tab1:
        st.header("Añadir Ejercicio")
        
        with st.form("registro_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            
            with col1:
                fecha = st.date_input("Fecha", datetime.today())
                grupo_muscular = st.selectbox("Grupo Muscular", ["Pecho", "Espalda", "Piernas", "Hombros", "Brazos", "Core", "Cardio", "Otro"])
                ejercicio = st.text_input("Nombre del Ejercicio")
                
            with col2:
                series = st.number_input("Series", min_value=1, max_value=20, value=3, step=1)
                repeticiones = st.number_input("Repeticiones", min_value=1, max_value=100, value=10, step=1)
                peso = st.number_input("Peso (kg)", min_value=0.0, value=0.0, step=1.0)
                
            notas = st.text_input("Notas (opcional)")
            
            submit_registro = st.form_submit_button("💾 Guardar Entrenamiento")
            
            if submit_registro:
                if ejercicio.strip() == "":
                    st.error("⚠️ El nombre del ejercicio es obligatorio.")
                else:
                    nueva_fila = [
                        fecha.strftime('%Y-%m-%d'),
                        st.session_state['usuario'],
                        grupo_muscular,
                        ejercicio.strip().capitalize(),
                        int(series),
                        int(repeticiones),
                        float(peso),
                        notas
                    ]
                    sheet.append_row(nueva_fila)
                    st.success("✅ ¡Guardado!")
                    st.rerun()

    # --- PESTAÑA 2: HISTORIAL ---
    with tab2:
        st.header("Historial")
        if df_user.empty:
            st.info("Aún no tienes registros.")
        else:
            df_mostrar = df_user.sort_values(by='Fecha', ascending=False)
            st.dataframe(df_mostrar.drop(columns=['Usuario']), use_container_width=True, hide_index=True)

    # --- PESTAÑA 3: DASHBOARD ---
    with tab3:
        st.header("Dashboard")
        
        if df_user.empty:
            st.info("Registra datos para ver tus métricas.")
        else:
            col_kpi1, col_kpi2, col_kpi3 = st.columns(3)
            with col_kpi1:
                st.metric("Días Entrenados", df_user['Fecha'].dt.date.nunique())
            with col_kpi2:
                st.metric("Total Series", df_user['Series'].sum())
            with col_kpi3:
                volumen = (df_user['Series'] * df_user['Repeticiones'] * df_user['Peso (kg)']).sum()
                st.metric("Volumen Movido (kg)", f"{volumen:,.0f}")
                
            st.markdown("---")
            
            col_chart1, col_chart2 = st.columns(2)
            
            with col_chart1:
                st.subheader("Frecuencia Muscular")
                fig_pie = px.pie(df_user, names='Grupo Muscular', hole=0.4)
                st.plotly_chart(fig_pie, use_container_width=True)
                
            with col_chart2:
                st.subheader("Evolución de Peso")
                ejercicios_disp = df_user['Ejercicio'].unique()
                ej_sel = st.selectbox("Selecciona un ejercicio:", ejercicios_disp)
                
                df_progreso = df_user[df_user['Ejercicio'] == ej_sel]
                df_progreso_max = df_progreso.groupby('Fecha')['Peso (kg)'].max().reset_index()
                
                fig_line = px.line(df_progreso_max, x='Fecha', y='Peso (kg)', markers=True)
                st.plotly_chart(fig_line, use_container_width=True)

# --- INICIO ---
if 'usuario' not in st.session_state:
    login()
else:
    main()