import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from datetime import datetime, time

# --- CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(
    page_title="Reserva de Laboratorios",
    page_icon="🔬",
    layout="centered",
    initial_sidebar_state="auto"
)

# --- CONEXIÓN CON GOOGLE SHEETS ---
# Usamos los secretos de Streamlit para manejar las credenciales de forma segura.
# El contenido del archivo JSON de Google Cloud se copia en el archivo secrets.toml
try:
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_dict(st.secrets["google_credentials"], scope)
    client = gspread.authorize(creds)
    # Reemplaza "DB Reservas Laboratorio" con el nombre exacto de tu hoja de cálculo
    sheet = client.open("DB Reservas Laboratorio").sheet1
except Exception as e:
    st.error("Error al conectar con Google Sheets. Asegúrate de que el archivo de credenciales es correcto y la hoja de cálculo está compartida.")
    st.error(e)
    st.stop()

# --- INTERFAZ DE USUARIO ---
st.title("🔬 Sistema de Reserva de Laboratorios")
st.markdown("Por favor, llena el formulario para reservar un espacio en el laboratorio.")
st.markdown("Horarios disponibles: **Miércoles, Jueves y Sábados de 6:00 a 20:00**.")

# --- FORMULARIO DE RESERVA ---
with st.form("booking_form", clear_on_submit=True):
    # Campos del formulario
    student_name = st.text_input("Tu Nombre Completo", help="Ingresa tu nombre y apellido.")
    student_email = st.text_input("Tu Email", help="Usaremos este email para confirmar tu reserva.")
    booking_day = st.selectbox("Día de Reserva", options=["Miércoles", "Jueves", "Sábado"])
    
    start_time = st.time_input("Hora de Inicio", value=time(8, 0), step=3600) # step 1 hora
    end_time = st.time_input("Hora de Fin", value=time(9, 0), step=3600) # step 1 hora

    submitted = st.form_submit_button("✅ Realizar Reserva")

# --- LÓGICA DE VALIDACIÓN Y RESERVA ---
if submitted:
    # Validaciones básicas
    if not student_name or not student_email:
        st.warning("Por favor, completa tu nombre y email.")
    elif start_time >= end_time:
        st.error("La hora de fin debe ser posterior a la hora de inicio.")
    elif start_time < time(6, 0) or end_time > time(20, 0):
        st.error("El horario de reserva debe estar entre las 6:00 y las 20:00.")
    else:
        # Convertir horas a objetos datetime para comparación
        # Se usa una fecha genérica porque solo nos importa la hora
        dummy_date = datetime(2023, 1, 1)
        start_time_dt = datetime.combine(dummy_date, start_time)
        end_time_dt = datetime.combine(dummy_date, end_time)
        
        # Cargar las reservas existentes
        reservations = pd.DataFrame(sheet.get_all_records())
        
        is_conflict = False
        if not reservations.empty:
            # Filtrar por el día seleccionado
            day_reservations = reservations[reservations['Dia'] == booking_day]
            
            for index, row in day_reservations.iterrows():
                existing_start = datetime.strptime(row['HoraInicio'], '%H:%M:%S').time()
                existing_end = datetime.strptime(row['HoraFin'], '%H:%M:%S').time()
                
                # Convertir a datetime para una comparación robusta
                existing_start_dt = datetime.combine(dummy_date, existing_start)
                existing_end_dt = datetime.combine(dummy_date, existing_end)
                
                # Lógica para detectar solapamiento de horarios
                if max(start_time_dt, existing_start_dt) < min(end_time_dt, existing_end_dt):
                    is_conflict = True
                    break
        
        if is_conflict:
            st.error("❌ Conflicto de Horario. El espacio ya está reservado en ese rango. Por favor, revisa la tabla de reservas existentes.")
        else:
            # Si no hay conflicto, añadir la nueva reserva
            new_reservation = [
                student_name, 
                student_email, 
                booking_day, 
                start_time.strftime("%H:%M:%S"), 
                end_time.strftime("%H:%M:%S"), 
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ]
            sheet.append_row(new_reservation)
            st.success(f"¡Reserva confirmada para {student_name} el {booking_day} de {start_time} a {end_time}!")

# --- MOSTRAR RESERVAS EXISTENTES ---
st.header("🗓️ Reservas Actuales")
try:
    all_data = pd.DataFrame(sheet.get_all_records())
    if not all_data.empty:
        # Ordenar por día y hora de inicio para mejor visualización
        all_data['HoraInicioDT'] = pd.to_datetime(all_data['HoraInicio'], format='%H:%M:%S').dt.time
        # Mapear días para un orden lógico
        day_map = {"Miércoles": 3, "Jueves": 4, "Sábado": 6}
        all_data['DiaNum'] = all_data['Dia'].map(day_map)
        
        sorted_data = all_data.sort_values(by=['DiaNum', 'HoraInicioDT']).drop(columns=['HoraInicioDT', 'DiaNum'])
        st.dataframe(sorted_data, use_container_width=True)
    else:
        st.info("Aún no hay reservas. ¡Sé el primero!")
except Exception as e:
    st.error("No se pudieron cargar las reservas existentes.")
    st.error(e)
