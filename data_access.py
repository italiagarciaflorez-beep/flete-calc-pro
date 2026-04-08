# data_access.py (CORREGIDO)

import pandas as pd
import io
from office365.runtime.auth.user_credential import UserCredential
from office365.sharepoint.client_context import ClientContext
import config

def download_file_from_site(site_url, file_relative_url, credentials):
    """Se conecta a un sitio específico y descarga un archivo."""
    try:
        ctx = ClientContext(site_url).with_credentials(credentials)
        
        # --- INICIO DE LA CORRECCIÓN ---
        # 1. Preparamos un objeto para guardar el contenido del archivo
        response = io.BytesIO()
        
        # 2. Obtenemos el objeto archivo y le decimos que se descargue EN el objeto 'response'
        file = ctx.web.get_file_by_server_relative_url(file_relative_url)
        file.download(response).execute_query() # La forma correcta de encadenar para una sola descarga
        
        # 3. Devolvemos el contenido que ya está en nuestro objeto BytesIO
        return response
        # --- FIN DE LA CORRECCIÓN ---

    except Exception as e:
        # Añadimos más detalles al error para facilitar la depuración
        raise ConnectionError(f"Fallo al descargar '{file_relative_url}' del sitio '{site_url}'. "
                              f"Verifica la URL del sitio, la ruta del archivo y las credenciales. Error original: {e}")

def get_data_sources():
    """
    Función principal para obtener todos los DataFrames necesarios.
    Se conecta a cada sitio de SharePoint por separado para descargar los archivos.
    """
    try:
        credentials = UserCredential(config.SHAREPOINT_USER, config.SHAREPOINT_PASSWORD)
        
        # --- Descargar Archivo de Seguimiento desde el sitio de Exportación ---
        print(f"Conectando a sitio de Exportación: {config.SITE_URL_EXPORTACION}")
        seguimiento_file_content = download_file_from_site(
            config.SITE_URL_EXPORTACION,
            config.SEGUIMIENTO_FILE_URL,
            credentials
        )
        print("Descargando archivo de seguimiento...")
        df_seguimiento = pd.read_excel(seguimiento_file_content, sheet_name="2025")
        print("Archivo de seguimiento cargado.")

        # --- Descargar Archivo de Cronograma desde el sitio de Comercio Internacional ---
        print(f"Conectando a sitio de Comercio: {config.SITE_URL_COMERCIO}")
        cronograma_file_content = download_file_from_site(
            config.SITE_URL_COMERCIO,
            config.CRONOGRAMA_FILE_URL,
            credentials
        )
        print("Descargando archivo de cronograma y tarifas...")
        xls_cronograma = pd.ExcelFile(cronograma_file_content)
        df_wk = pd.read_excel(xls_cronograma, sheet_name="WK")
        df_tarifas = pd.read_excel(xls_cronograma, sheet_name="Tarifa Aerolineas")
        print("Archivo de cronograma y tarifas cargado.")

        print("\nTodos los archivos han sido descargados y leídos correctamente.")
        return df_seguimiento, df_wk, df_tarifas
    
    except Exception as e:
        # Atrapamos cualquier error durante el proceso y lo relanzamos para que la UI lo muestre
        print(f"ERROR FATAL en get_data_sources: {e}")
        raise